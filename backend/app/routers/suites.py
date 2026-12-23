"""Suites router."""

from collections import Counter

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Suite
from app.schemas import SuiteOut

router = APIRouter(prefix="/suites", tags=["suites"])


def _to_suite_out(suite: Suite) -> SuiteOut:
    counts = Counter(s.category for s in suite.scenarios if s.enabled)
    return SuiteOut(
        id=suite.id,
        name=suite.name,
        description=suite.description,
        domain=suite.domain,
        version=suite.version,
        scenario_count=sum(counts.values()),
        categories=dict(sorted(counts.items())),
        created_at=suite.created_at,
        updated_at=suite.updated_at,
    )


@router.get("", response_model=list[SuiteOut])
def list_suites(db: Session = Depends(get_db)) -> list[SuiteOut]:
    suites = list(db.scalars(select(Suite).order_by(Suite.created_at)).all())
    return [_to_suite_out(s) for s in suites]


@router.get("/{suite_id}", response_model=SuiteOut)
def get_suite(suite_id: str, db: Session = Depends(get_db)) -> SuiteOut:
    suite = db.get(Suite, suite_id)
    if not suite:
        raise HTTPException(status_code=404, detail=f"Suite '{suite_id}' not found.")
    return _to_suite_out(suite)
