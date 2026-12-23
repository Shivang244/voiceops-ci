"""Test runs, detail inspection, and evidence export router."""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.models import TestRun
from app.providers.elevenlabs_provider import ElevenLabsConfigError
from app.schemas import (
    RunCreateRequest,
    ScenarioResultOut,
    TestRunDetailOut,
    TestRunSummaryOut,
)
from app.services.exporter import export_run_evidence
from app.services.metrics import to_run_summary
from app.services.runner import (
    create_run_record,
    execute_run,
    execute_run_background,
)

router = APIRouter(prefix="/runs", tags=["runs"])


@router.get("", response_model=list[TestRunSummaryOut])
def list_runs(
    provider: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[TestRunSummaryOut]:
    query = select(TestRun).order_by(desc(TestRun.started_at)).limit(limit)
    if provider:
        query = query.where(TestRun.provider == provider)
    runs = list(db.scalars(query).all())
    return [to_run_summary(r) for r in runs]


@router.post("", response_model=TestRunSummaryOut, status_code=201)
def start_run(
    req: RunCreateRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> TestRunSummaryOut:
    try:
        run = create_run_record(db, req)
    except ElevenLabsConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=404 if "not found" in str(exc) else 400, detail=str(exc)) from exc

    if req.sync:
        try:
            completed = execute_run(db, run.id, scenario_ids=req.scenario_ids)
            return to_run_summary(completed)
        except Exception as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    background_tasks.add_task(execute_run_background, run.id, req.scenario_ids)
    return to_run_summary(run)


@router.get("/{run_id}", response_model=TestRunDetailOut)
def get_run(run_id: str, db: Session = Depends(get_db)) -> TestRunDetailOut:
    run = db.scalar(
        select(TestRun).options(selectinload(TestRun.results)).where(TestRun.id == run_id)
    )
    if not run:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")

    summary = to_run_summary(run)
    results = [
        ScenarioResultOut(
            id=r.id,
            run_id=r.run_id,
            scenario_id=r.scenario_id,
            scenario_name=r.scenario_name,
            category=r.category,
            language=r.language,
            provider=r.provider,  # type: ignore[arg-type]
            passed=r.passed,
            is_flaky=r.is_flaky,
            attempts_total=r.attempts_total,
            attempts_passed=r.attempts_passed,
            failure_type=r.failure_type,
            failure_reason=r.failure_reason,
            expected_outcome=r.expected_outcome,
            actual_outcome=r.actual_outcome,
            tool_call_correct=r.tool_call_correct,
            guardrail_compliant=r.guardrail_compliant,
            escalation_correct=r.escalation_correct,
            latency_ok=r.latency_ok,
            first_audio_ms=r.first_audio_ms,
            total_latency_ms=r.total_latency_ms,
            transcript=r.transcript or [],
            tool_calls=r.tool_calls or [],
            evaluation=r.evaluation or {},
            attempt_history=r.attempt_history or [],
        )
        for r in run.results
    ]
    return TestRunDetailOut(**summary.model_dump(), results=results)


@router.get("/{run_id}/export")
def export_run(run_id: str, db: Session = Depends(get_db)) -> JSONResponse:
    run = db.scalar(
        select(TestRun).options(selectinload(TestRun.results)).where(TestRun.id == run_id)
    )
    if not run:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")

    payload = export_run_evidence(run)
    return JSONResponse(
        content=payload,
        headers={"Content-Disposition": f'attachment; filename="voiceops-{run.id}.json"'},
    )
