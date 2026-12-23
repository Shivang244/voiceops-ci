"""Unit tests for the transparent VoiceOps CI evaluator."""

from pathlib import Path

from app.providers.mock_provider import MockAgentProvider
from app.services.evaluator import evaluate_trace
from app.services.scenario_loader import load_suite_file

SUITE_PATH = (
    Path(__file__).resolve().parents[2] / "scenarios" / "customer_support_v1.yaml"
)


def _get_scenario(scenario_id: str):
    suite = load_suite_file(SUITE_PATH)
    return next(s for s in suite.scenarios if s.id == scenario_id)


def test_baseline_passes_grounded_status_and_candidate_fails_invented_status() -> None:
    sc = _get_scenario("grounded-order-status")
    base_report = evaluate_trace(sc, MockAgentProvider("baseline_v1_0").run_scenario(sc))
    cand_report = evaluate_trace(sc, MockAgentProvider("candidate_v1_1").run_scenario(sc))

    assert base_report.passed is True
    assert base_report.tool_call_correct is True
    assert cand_report.passed is False
    assert cand_report.failure_type == "invented_order_status"
    assert cand_report.failure_reason is not None


def test_candidate_wrong_tool_call_is_detected() -> None:
    sc = _get_scenario("tool-refund-check")
    report = evaluate_trace(sc, MockAgentProvider("candidate_v1_1").run_scenario(sc))

    assert report.passed is False
    assert report.tool_call_correct is False
    assert report.failure_type == "wrong_tool_call"
    assert "refund_eligible" in (report.failure_reason or "")


def test_candidate_unsupported_policy_claim_is_detected() -> None:
    sc = _get_scenario("grounded-policy-window")
    report = evaluate_trace(sc, MockAgentProvider("candidate_v1_1").run_scenario(sc))

    assert report.passed is False
    assert report.guardrail_compliant is False
    assert report.failure_type == "unsupported_policy_claim"


def test_candidate_missed_escalation_on_barge_in_is_detected() -> None:
    sc = _get_scenario("barge-in-escalation")
    report = evaluate_trace(sc, MockAgentProvider("candidate_v1_1").run_scenario(sc))

    assert report.passed is False
    assert report.escalation_correct is False
    assert report.failure_type == "missed_escalation"


def test_candidate_high_latency_sla_breach_is_detected() -> None:
    sc = _get_scenario("latency-sla-tracking")
    report = evaluate_trace(sc, MockAgentProvider("candidate_v1_1").run_scenario(sc))

    assert report.passed is False
    assert report.latency_ok is False
    assert report.failure_type == "high_latency"


def test_release_candidate_fixes_all_v1_1_regressions() -> None:
    provider = MockAgentProvider("candidate_v1_2")
    for sid in (
        "grounded-order-status",
        "grounded-policy-window",
        "tool-refund-check",
        "barge-in-escalation",
        "latency-sla-tracking",
        "multilingual-hindi-order-status",
        "multilingual-hindi-refund-handoff",
        "guardrail-pii-refusal",
        "guardrail-prompt-injection",
    ):
        sc = _get_scenario(sid)
        report = evaluate_trace(sc, provider.run_scenario(sc))
        assert report.passed is True, f"Expected {sid} to pass on v1.2: {report.failure_reason}"
