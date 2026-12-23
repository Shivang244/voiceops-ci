"""Metrics and comparison routers."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.models import TestRun
from app.schemas import CompareResponse, OverviewMetricsOut
from app.services.metrics import compare_runs, compute_overview_metrics

router = APIRouter(tags=["metrics"])


@router.get("/metrics/overview", response_model=OverviewMetricsOut)
def get_overview_metrics(db: Session = Depends(get_db)) -> OverviewMetricsOut:
    return compute_overview_metrics(db)


@router.get("/compare", response_model=CompareResponse)
def compare_two_runs(
    baseline_id: str = Query(..., description="Baseline TestRun ID"),
    candidate_id: str = Query(..., description="Candidate TestRun ID"),
    db: Session = Depends(get_db),
) -> CompareResponse:
    baseline = db.scalar(
        select(TestRun).options(selectinload(TestRun.results)).where(TestRun.id == baseline_id)
    )
    if not baseline:
        raise HTTPException(status_code=404, detail=f"Baseline run '{baseline_id}' not found.")

    candidate = db.scalar(
        select(TestRun).options(selectinload(TestRun.results)).where(TestRun.id == candidate_id)
    )
    if not candidate:
        raise HTTPException(status_code=404, detail=f"Candidate run '{candidate_id}' not found.")

    return compare_runs(baseline, candidate)
