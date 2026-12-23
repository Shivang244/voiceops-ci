"""JSON evidence export service for reproducible CI run artifacts."""

from datetime import UTC, datetime
from typing import Any

from app.models import TestRun
from app.services.metrics import to_run_summary


def export_run_evidence(run: TestRun) -> dict[str, Any]:
    """Serialize a TestRun and all ScenarioResults into a structured evidence payload."""
    summary = to_run_summary(run).model_dump(mode="json")
    results_payload: list[dict[str, Any]] = []
    for r in run.results:
        results_payload.append(
            {
                "id": r.id,
                "scenario_id": r.scenario_id,
                "scenario_name": r.scenario_name,
                "category": r.category,
                "language": r.language,
                "provider": r.provider,
                "passed": r.passed,
                "is_flaky": r.is_flaky,
                "attempts_total": r.attempts_total,
                "attempts_passed": r.attempts_passed,
                "failure_type": r.failure_type,
                "failure_reason": r.failure_reason,
                "expected_outcome": r.expected_outcome,
                "actual_outcome": r.actual_outcome,
                "tool_call_correct": r.tool_call_correct,
                "guardrail_compliant": r.guardrail_compliant,
                "escalation_correct": r.escalation_correct,
                "latency_ok": r.latency_ok,
                "first_audio_ms": r.first_audio_ms,
                "total_latency_ms": r.total_latency_ms,
                "tool_calls": r.tool_calls,
                "transcript": r.transcript,
                "evaluation": r.evaluation,
                "attempt_history": r.attempt_history,
            }
        )

    return {
        "schema_version": "voiceops-ci.evidence.v1",
        "exported_at": datetime.now(UTC).isoformat(),
        "data_authenticity": (
            "deterministic_mock_provider"
            if run.provider == "mock"
            else "live_elevenlabs_api"
        ),
        "run": summary,
        "summary": {
            "total_scenarios": run.total_scenarios,
            "passed_scenarios": run.passed_scenarios,
            "failed_scenarios": run.failed_scenarios,
            "flaky_scenarios": run.flaky_scenarios,
            "pass_rate_pct": run.pass_rate,
            "p50_latency_ms": run.p50_latency_ms,
            "p95_latency_ms": run.p95_latency_ms,
            "avg_first_audio_ms": run.avg_first_audio_ms,
        },
        "results": results_payload,
    }
