"""Metrics aggregation and baseline-vs-candidate comparison service."""

import math

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models import Scenario, ScenarioResult, TestRun
from app.schemas import (
    CompareResponse,
    ComparisonRow,
    OverviewMetricsOut,
    TestRunSummaryOut,
)


def percentile(values: list[float], pct: float) -> float:
    """Compute linear-interpolated percentile (0-100)."""
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(ordered[0], 1)
    rank = (pct / 100.0) * (len(ordered) - 1)
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return round(ordered[low], 1)
    weight = rank - low
    return round(ordered[low] * (1.0 - weight) + ordered[high] * weight, 1)


def to_run_summary(run: TestRun) -> TestRunSummaryOut:
    return TestRunSummaryOut(
        id=run.id,
        suite_id=run.suite_id,
        label=run.label,
        provider=run.provider,  # type: ignore[arg-type]
        agent_profile=run.agent_profile,
        agent_id=run.agent_id,
        baseline_run_id=run.baseline_run_id,
        status=run.status,
        error_message=run.error_message,
        total_scenarios=run.total_scenarios,
        passed_scenarios=run.passed_scenarios,
        failed_scenarios=run.failed_scenarios,
        flaky_scenarios=run.flaky_scenarios,
        pass_rate=run.pass_rate,
        p50_latency_ms=run.p50_latency_ms,
        p95_latency_ms=run.p95_latency_ms,
        avg_first_audio_ms=run.avg_first_audio_ms,
        run_metadata=run.run_metadata or {},
        started_at=run.started_at,
        completed_at=run.completed_at,
    )


def compare_runs(baseline: TestRun, candidate: TestRun) -> CompareResponse:
    """Compare a baseline TestRun against a candidate TestRun scenario by scenario."""
    base_map = {r.scenario_id: r for r in baseline.results}
    cand_map = {r.scenario_id: r for r in candidate.results}
    ordered_ids = list(dict.fromkeys([*base_map.keys(), *cand_map.keys()]))

    rows: list[ComparisonRow] = []
    regressions = 0
    improvements = 0
    unchanged_pass = 0
    unchanged_fail = 0

    for sid in ordered_ids:
        b = base_map.get(sid)
        c = cand_map.get(sid)

        if b and c:
            if b.passed and not c.passed:
                status = "regression"
                regressions += 1
            elif not b.passed and c.passed:
                status = "improved"
                improvements += 1
            elif b.passed and c.passed:
                status = "unchanged_pass"
                unchanged_pass += 1
            else:
                status = "unchanged_fail"
                unchanged_fail += 1
            lat_delta = round(c.total_latency_ms - b.total_latency_ms, 1)
        elif c and not b:
            status = "added"
            lat_delta = None
        else:
            status = "removed"
            lat_delta = None

        ref = c or b
        assert ref is not None
        rows.append(
            ComparisonRow(
                scenario_id=sid,
                scenario_name=ref.scenario_name,
                category=ref.category,
                language=ref.language,
                baseline_passed=b.passed if b else None,
                candidate_passed=c.passed if c else None,
                status=status,
                baseline_latency_ms=b.total_latency_ms if b else None,
                candidate_latency_ms=c.total_latency_ms if c else None,
                latency_delta_ms=lat_delta,
                baseline_failure_type=b.failure_type if b else None,
                candidate_failure_type=c.failure_type if c else None,
                candidate_failure_reason=c.failure_reason if c else None,
                baseline_is_flaky=b.is_flaky if b else False,
                candidate_is_flaky=c.is_flaky if c else False,
            )
        )

    return CompareResponse(
        baseline=to_run_summary(baseline),
        candidate=to_run_summary(candidate),
        pass_rate_delta=round(candidate.pass_rate - baseline.pass_rate, 1),
        p50_latency_delta_ms=round(candidate.p50_latency_ms - baseline.p50_latency_ms, 1),
        p95_latency_delta_ms=round(candidate.p95_latency_ms - baseline.p95_latency_ms, 1),
        regressions_count=regressions,
        improvements_count=improvements,
        unchanged_pass_count=unchanged_pass,
        unchanged_fail_count=unchanged_fail,
        rows=rows,
    )


def compute_overview_metrics(db: Session) -> OverviewMetricsOut:
    """Compute real overview metrics strictly from persisted SQLite runs and results."""
    all_runs = list(db.scalars(select(TestRun).order_by(desc(TestRun.started_at))).all())
    completed_runs = [r for r in all_runs if r.status == "completed"]
    total_scenarios = len(list(db.scalars(select(Scenario).where(Scenario.enabled.is_(True))).all()))

    mock_runs = sum(1 for r in all_runs if r.provider == "mock")
    live_runs = sum(1 for r in all_runs if r.provider == "live_elevenlabs")

    latest_run = completed_runs[0] if completed_runs else None
    baseline_run: TestRun | None = None
    if latest_run and latest_run.baseline_run_id:
        baseline_run = next((r for r in completed_runs if r.id == latest_run.baseline_run_id), None)
    if baseline_run is None and len(completed_runs) >= 2:
        baseline_run = next(
            (r for r in completed_runs if r.agent_profile == "baseline_v1_0" and r.id != (latest_run.id if latest_run else None)),
            completed_runs[1],
        )

    regressions_count = 0
    if latest_run and baseline_run and latest_run.id != baseline_run.id:
        comp = compare_runs(baseline_run, latest_run)
        regressions_count = comp.regressions_count

    # Trend across chronological completed runs (up to last 10)
    chrono = list(reversed(completed_runs[:10]))
    pass_rate_trend = [
        {
            "run_id": r.id,
            "label": r.label,
            "pass_rate": r.pass_rate,
            "p50_latency_ms": r.p50_latency_ms,
            "p95_latency_ms": r.p95_latency_ms,
            "provider": r.provider,
        }
        for r in chrono
    ]

    # Category breakdown & failure counts from latest completed run
    category_map: dict[str, dict[str, int]] = {}
    failure_map: dict[str, int] = {}
    flaky_tests: list[dict] = []

    if latest_run:
        results = list(
            db.scalars(
                select(ScenarioResult).where(ScenarioResult.run_id == latest_run.id)
            ).all()
        )
        for res in results:
            bucket = category_map.setdefault(res.category, {"passed": 0, "failed": 0})
            if res.passed:
                bucket["passed"] += 1
            else:
                bucket["failed"] += 1
                ftype = res.failure_type or "unknown"
                failure_map[ftype] = failure_map.get(ftype, 0) + 1
            if res.is_flaky:
                flaky_tests.append(
                    {
                        "run_id": latest_run.id,
                        "scenario_id": res.scenario_id,
                        "scenario_name": res.scenario_name,
                        "attempts_passed": res.attempts_passed,
                        "attempts_total": res.attempts_total,
                        "flake_rate": round(
                            (1.0 - res.attempts_passed / max(res.attempts_total, 1)) * 100.0,
                            1,
                        ),
                        "latest_failure_reason": res.failure_reason,
                    }
                )

    category_breakdown = [
        {
            "category": cat,
            "passed": counts["passed"],
            "failed": counts["failed"],
            "total": counts["passed"] + counts["failed"],
        }
        for cat, counts in sorted(category_map.items())
    ]
    failure_type_counts = [
        {"failure_type": k, "count": v}
        for k, v in sorted(failure_map.items(), key=lambda x: -x[1])
    ]

    return OverviewMetricsOut(
        total_runs=len(all_runs),
        completed_runs=len(completed_runs),
        total_scenarios=total_scenarios,
        latest_run=to_run_summary(latest_run) if latest_run else None,
        baseline_run=to_run_summary(baseline_run) if baseline_run else None,
        overall_pass_rate=latest_run.pass_rate if latest_run else 0.0,
        p50_latency_ms=latest_run.p50_latency_ms if latest_run else 0.0,
        p95_latency_ms=latest_run.p95_latency_ms if latest_run else 0.0,
        regressions_count=regressions_count,
        flaky_scenarios_count=len(flaky_tests),
        mock_runs_count=mock_runs,
        live_runs_count=live_runs,
        pass_rate_trend=pass_rate_trend,
        category_breakdown=category_breakdown,
        failure_type_counts=failure_type_counts,
        flaky_tests=flaky_tests,
        recent_runs=[to_run_summary(r) for r in all_runs[:8]],
    )
