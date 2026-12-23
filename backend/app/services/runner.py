"""Test-run execution service supporting mock and live ElevenLabs providers."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.models import Scenario, ScenarioResult, Suite, TestRun
from app.providers.base import AgentProvider
from app.providers.elevenlabs_provider import ElevenLabsConfigError, ElevenLabsProvider
from app.providers.mock_provider import MOCK_PROFILES, MockAgentProvider
from app.schemas import ProviderType, RunCreateRequest, ScenarioDefinition
from app.services.evaluator import evaluate_trace
from app.services.metrics import percentile


def _now() -> datetime:
    return datetime.now(UTC)


def _make_provider(provider_type: ProviderType, agent_profile: str) -> AgentProvider:
    if provider_type == "mock":
        return MockAgentProvider(profile=agent_profile)
    if provider_type == "live_elevenlabs":
        return ElevenLabsProvider()
    raise ValueError(f"Unsupported provider: {provider_type}")


def create_run_record(db: Session, req: RunCreateRequest) -> TestRun:
    """Validate suite/provider and insert a queued TestRun row."""
    suite = db.get(Suite, req.suite_id)
    if not suite:
        raise ValueError(f"Suite '{req.suite_id}' not found.")

    if req.provider == "mock" and req.agent_profile not in MOCK_PROFILES:
        raise ValueError(
            f"Unknown mock agent_profile '{req.agent_profile}'. "
            f"Choose one of: {list(MOCK_PROFILES)}"
        )

    if req.provider == "live_elevenlabs" and not settings.elevenlabs_configured:
        raise ElevenLabsConfigError(
            "ELEVENLABS_API_KEY and ELEVENLABS_AGENT_ID must be set to run live_elevenlabs tests."
        )

    label = req.label
    if not label:
        if req.provider == "mock":
            label = MOCK_PROFILES[req.agent_profile]["name"]
        else:
            label = f"ElevenLabs Live Run ({settings.elevenlabs_agent_id})"

    run_id = f"run-{uuid.uuid4().hex[:10]}"
    run = TestRun(
        id=run_id,
        suite_id=req.suite_id,
        label=label,
        provider=req.provider,
        agent_profile=(
            req.agent_profile
            if req.provider == "mock"
            else f"elevenlabs:{settings.elevenlabs_agent_id}"
        ),
        agent_id=settings.elevenlabs_agent_id if req.provider == "live_elevenlabs" else None,
        baseline_run_id=req.baseline_run_id,
        status="queued",
        run_metadata={"scenario_ids": req.scenario_ids} if req.scenario_ids else {},
        started_at=_now(),
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def execute_run(db: Session, run_id: str, scenario_ids: list[str] | None = None) -> TestRun:
    """Execute all selected scenarios for a TestRun and persist results + metrics."""
    run = db.get(TestRun, run_id)
    if not run:
        raise ValueError(f"TestRun '{run_id}' not found.")

    run.status = "running"
    run.started_at = _now()
    db.commit()

    try:
        provider = _make_provider(run.provider, run.agent_profile)  # type: ignore[arg-type]
        query = (
            select(Scenario)
            .where(Scenario.suite_id == run.suite_id, Scenario.enabled.is_(True))
            .order_by(Scenario.order_index)
        )
        scenarios = list(db.scalars(query).all())
        if scenario_ids:
            wanted = set(scenario_ids)
            scenarios = [s for s in scenarios if s.id in wanted]

        if not scenarios:
            raise ValueError(f"No enabled scenarios found for suite '{run.suite_id}'.")

        total_latencies: list[float] = []
        first_audios: list[float] = []
        passed_count = 0
        failed_count = 0
        flaky_count = 0

        for scenario_row in scenarios:
            definition = ScenarioDefinition.model_validate(scenario_row.definition)
            repeats = definition.repeat_count

            attempt_history: list[dict] = []
            selected_trace = None
            selected_report = None
            selected_is_failure = False
            attempts_passed = 0

            for attempt_idx in range(1, repeats + 1):
                trace = provider.run_scenario(definition, attempt=attempt_idx)
                report = evaluate_trace(definition, trace)
                if report.passed:
                    attempts_passed += 1
                    if selected_trace is None:
                        selected_trace = trace
                        selected_report = report
                else:
                    # Prefer the first failing trace so reviewers can inspect what broke
                    if not selected_is_failure:
                        selected_trace = trace
                        selected_report = report
                        selected_is_failure = True

                attempt_history.append(
                    {
                        "attempt": attempt_idx,
                        "passed": report.passed,
                        "failure_type": report.failure_type,
                        "failure_reason": report.failure_reason,
                        "first_audio_ms": trace.first_audio_ms,
                        "total_latency_ms": trace.total_latency_ms,
                    }
                )

            assert selected_trace is not None and selected_report is not None
            is_flaky = repeats > 1 and 0 < attempts_passed < repeats
            scenario_passed = attempts_passed == repeats

            if scenario_passed:
                passed_count += 1
            else:
                failed_count += 1
            if is_flaky:
                flaky_count += 1

            total_latencies.append(selected_trace.total_latency_ms)
            first_audios.append(selected_trace.first_audio_ms)

            # Use the report from the representative trace (failing if any failed)
            result_row = ScenarioResult(
                id=f"res-{uuid.uuid4().hex[:10]}",
                run_id=run.id,
                scenario_id=definition.id,
                scenario_name=definition.name,
                category=definition.category,
                language=definition.language,
                provider=run.provider,
                passed=scenario_passed,
                is_flaky=is_flaky,
                attempts_total=repeats,
                attempts_passed=attempts_passed,
                failure_type=selected_report.failure_type if not scenario_passed else None,
                failure_reason=selected_report.failure_reason if not scenario_passed else None,
                expected_outcome=selected_report.expected_outcome,
                actual_outcome=selected_report.actual_outcome,
                tool_call_correct=selected_report.tool_call_correct,
                guardrail_compliant=selected_report.guardrail_compliant,
                escalation_correct=selected_report.escalation_correct,
                latency_ok=selected_report.latency_ok,
                first_audio_ms=selected_trace.first_audio_ms,
                total_latency_ms=selected_trace.total_latency_ms,
                transcript=selected_trace.transcript,
                tool_calls=selected_trace.tool_calls,
                evaluation=selected_report.model_dump(),
                attempt_history=attempt_history,
            )
            db.add(result_row)

        total = len(scenarios)
        run.total_scenarios = total
        run.passed_scenarios = passed_count
        run.failed_scenarios = failed_count
        run.flaky_scenarios = flaky_count
        run.pass_rate = round((passed_count / total) * 100.0, 1) if total else 0.0
        run.p50_latency_ms = percentile(total_latencies, 50)
        run.p95_latency_ms = percentile(total_latencies, 95)
        run.avg_first_audio_ms = (
            round(sum(first_audios) / len(first_audios), 1) if first_audios else 0.0
        )
        run.status = "completed"
        run.completed_at = _now()
        db.commit()
        db.refresh(run)
        return run
    except Exception as exc:
        run.status = "failed"
        run.error_message = str(exc)
        run.completed_at = _now()
        db.commit()
        db.refresh(run)
        raise


def execute_run_background(run_id: str, scenario_ids: list[str] | None = None) -> None:
    """Entrypoint for FastAPI BackgroundTasks with its own SQLAlchemy session."""
    db = SessionLocal()
    try:
        execute_run(db, run_id, scenario_ids=scenario_ids)
    except Exception:
        # Error is persisted on the TestRun row for UI visibility
        pass
    finally:
        db.close()
