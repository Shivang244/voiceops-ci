"""Tests for percentile calculation and baseline-vs-candidate comparisons."""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import TestRun
from app.services.metrics import compare_runs, percentile


def test_percentile_interpolation() -> None:
    assert percentile([], 50) == 0.0
    assert percentile([100.0], 95) == 100.0
    assert percentile([100.0, 200.0, 300.0, 400.0], 50) == 250.0
    assert percentile([100.0, 200.0, 300.0, 400.0], 95) == 385.0


def test_compare_seeded_baseline_and_candidate(db_session: Session) -> None:
    runs = list(
        db_session.scalars(
            select(TestRun).options(selectinload(TestRun.results))
        ).all()
    )
    baseline = next(r for r in runs if r.agent_profile == "baseline_v1_0")
    candidate = next(r for r in runs if r.agent_profile == "candidate_v1_1")

    comp = compare_runs(baseline, candidate)
    assert comp.regressions_count == 5
    assert comp.pass_rate_delta < 0
    reg_ids = {row.scenario_id for row in comp.rows if row.status == "regression"}
    assert {
        "grounded-order-status",
        "grounded-policy-window",
        "tool-refund-check",
        "barge-in-escalation",
        "latency-sla-tracking",
    } == reg_ids
