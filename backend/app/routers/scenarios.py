"""Scenarios CRUD & YAML/JSON validation router."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Scenario, Suite
from app.schemas import (
    ScenarioDefinition,
    ScenarioOut,
    ScenarioUpsertRaw,
    ScenarioValidateResponse,
)
from app.services.scenario_loader import ScenarioValidationError, parse_scenario_text

router = APIRouter(prefix="/scenarios", tags=["scenarios"])


def _to_scenario_out(row: Scenario) -> ScenarioOut:
    return ScenarioOut(
        id=row.id,
        suite_id=row.suite_id,
        name=row.name,
        category=row.category,  # type: ignore[arg-type]
        language=row.language,
        severity=row.severity,  # type: ignore[arg-type]
        description=row.description,
        enabled=row.enabled,
        order_index=row.order_index,
        definition=ScenarioDefinition.model_validate(row.definition),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@router.get("", response_model=list[ScenarioOut])
def list_scenarios(
    suite_id: str | None = Query(default=None),
    category: str | None = Query(default=None),
    language: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[ScenarioOut]:
    query = select(Scenario).order_by(Scenario.order_index, Scenario.created_at)
    if suite_id:
        query = query.where(Scenario.suite_id == suite_id)
    if category:
        query = query.where(Scenario.category == category)
    if language:
        query = query.where(Scenario.language == language)
    rows = list(db.scalars(query).all())
    return [_to_scenario_out(r) for r in rows]


@router.get("/{scenario_id}", response_model=ScenarioOut)
def get_scenario(scenario_id: str, db: Session = Depends(get_db)) -> ScenarioOut:
    row = db.get(Scenario, scenario_id)
    if not row:
        raise HTTPException(status_code=404, detail=f"Scenario '{scenario_id}' not found.")
    return _to_scenario_out(row)


@router.post("/validate", response_model=ScenarioValidateResponse)
def validate_scenario(payload: ScenarioUpsertRaw) -> ScenarioValidateResponse:
    try:
        scenario = parse_scenario_text(payload.content, fmt=payload.format)
        return ScenarioValidateResponse(valid=True, scenario=scenario, errors=[])
    except ScenarioValidationError as exc:
        return ScenarioValidateResponse(valid=False, scenario=None, errors=exc.errors)


@router.post("", response_model=ScenarioOut, status_code=201)
def upsert_scenario(
    payload: ScenarioUpsertRaw, db: Session = Depends(get_db)
) -> ScenarioOut:
    suite = db.get(Suite, payload.suite_id)
    if not suite:
        raise HTTPException(status_code=404, detail=f"Suite '{payload.suite_id}' not found.")

    try:
        scenario = parse_scenario_text(payload.content, fmt=payload.format)
    except ScenarioValidationError as exc:
        raise HTTPException(status_code=422, detail={"errors": exc.errors}) from exc

    existing = db.get(Scenario, scenario.id)
    if existing:
        existing.suite_id = payload.suite_id
        existing.name = scenario.name
        existing.category = scenario.category
        existing.language = scenario.language
        existing.severity = scenario.severity
        existing.description = scenario.description
        existing.definition = scenario.model_dump()
        existing.enabled = True
        row = existing
    else:
        max_order = max((s.order_index for s in suite.scenarios), default=-1)
        row = Scenario(
            id=scenario.id,
            suite_id=payload.suite_id,
            name=scenario.name,
            category=scenario.category,
            language=scenario.language,
            severity=scenario.severity,
            description=scenario.description,
            order_index=max_order + 1,
            definition=scenario.model_dump(),
            enabled=True,
        )
        db.add(row)

    db.commit()
    db.refresh(row)
    return _to_scenario_out(row)


@router.delete("/{scenario_id}", status_code=204)
def delete_scenario(scenario_id: str, db: Session = Depends(get_db)) -> None:
    row = db.get(Scenario, scenario_id)
    if not row:
        raise HTTPException(status_code=404, detail=f"Scenario '{scenario_id}' not found.")
    db.delete(row)
    db.commit()
