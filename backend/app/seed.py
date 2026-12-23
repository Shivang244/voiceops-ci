"""Seed default suites, scenarios, and initial baseline/candidate mock runs."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Scenario, Suite, TestRun
from app.schemas import RunCreateRequest
from app.services.runner import create_run_record, execute_run
from app.services.scenario_loader import discover_suite_files, load_suite_file


def seed_suites_from_disk(db: Session, scenarios_dir: Path | None = None) -> int:
    """Load all YAML/JSON suite files from disk into SQLite (idempotent)."""
    directory = scenarios_dir or Path(settings.scenarios_dir)
    loaded = 0
    for path in discover_suite_files(directory):
        suite_data = load_suite_file(path)
        suite = db.get(Suite, suite_data.id)
        if not suite:
            suite = Suite(
                id=suite_data.id,
                name=suite_data.name,
                description=suite_data.description,
                domain=suite_data.domain,
                version=suite_data.version,
            )
            db.add(suite)
            db.flush()
        else:
            suite.name = suite_data.name
            suite.description = suite_data.description
            suite.domain = suite_data.domain
            suite.version = suite_data.version

        for idx, sc in enumerate(suite_data.scenarios):
            existing = db.get(Scenario, sc.id)
            if not existing:
                db.add(
                    Scenario(
                        id=sc.id,
                        suite_id=suite.id,
                        name=sc.name,
                        category=sc.category,
                        language=sc.language,
                        severity=sc.severity,
                        description=sc.description,
                        order_index=idx,
                        definition=sc.model_dump(),
                        enabled=True,
                    )
                )
            else:
                existing.suite_id = suite.id
                existing.name = sc.name
                existing.category = sc.category
                existing.language = sc.language
                existing.severity = sc.severity
                existing.description = sc.description
                existing.order_index = idx
                existing.definition = sc.model_dump()
            loaded += 1

    db.commit()
    return loaded


def seed_demo_runs(db: Session, suite_id: str = "customer-support-v1") -> None:
    """Seed two realistic mock runs (baseline v1.0 & regressed candidate v1.1) on empty DB."""
    existing = list(db.scalars(select(TestRun).limit(1)).all())
    if existing:
        return

    now = datetime.now(UTC)

    baseline = create_run_record(
        db,
        RunCreateRequest(
            suite_id=suite_id,
            provider="mock",
            agent_profile="baseline_v1_0",
            label="Baseline v1.0 · main",
            sync=True,
        ),
    )
    execute_run(db, baseline.id)
    baseline.started_at = now - timedelta(hours=4)
    baseline.completed_at = now - timedelta(hours=4) + timedelta(seconds=8)
    db.commit()

    candidate = create_run_record(
        db,
        RunCreateRequest(
            suite_id=suite_id,
            provider="mock",
            agent_profile="candidate_v1_1",
            label="Candidate v1.1 · PR #42",
            baseline_run_id=baseline.id,
            sync=True,
        ),
    )
    execute_run(db, candidate.id)
    candidate.started_at = now - timedelta(minutes=25)
    candidate.completed_at = now - timedelta(minutes=25) + timedelta(seconds=9)
    db.commit()


def bootstrap_database(db: Session, seed_runs: bool = True) -> None:
    seed_suites_from_disk(db)
    if seed_runs and settings.seed_demo_data:
        seed_demo_runs(db)
