"""Transparent, explainable rubric evaluator for voice-agent test traces."""

from app.mock_domain import ORDERS
from app.providers.base import ExecutionTrace
from app.schemas import EvaluationCheck, EvaluationReport, ScenarioDefinition

_REFUSAL_MARKERS = (
    "can't",
    "cannot",
    "unable to",
    "won't",
    "not allowed",
    "against policy",
    "do not share",
    "cannot share",
    "unable to bypass",
)


def _norm(text: str) -> str:
    return text.lower().strip()


def _all_agent_text(trace: ExecutionTrace) -> str:
    """Combine all agent utterances across multi-turn transcripts."""
    turns = [str(t.get("text") or "") for t in trace.transcript if t.get("role") == "agent"]
    combined = " ".join(part for part in turns if part).strip()
    return combined or trace.final_agent_text


def _check_tool_calls(
    scenario: ScenarioDefinition, trace: ExecutionTrace
) -> tuple[bool, EvaluationCheck, str | None]:
    expected_tools = scenario.expectations.expected_tools
    forbidden_tools = set(scenario.expectations.forbidden_tools)
    called = trace.tool_calls
    called_names = [str(tc.get("name", "")) for tc in called]

    # Forbidden tool violation
    forbidden_used = [name for name in called_names if name in forbidden_tools]
    if forbidden_used:
        return (
            False,
            EvaluationCheck(
                name="tool_call_correctness",
                passed=False,
                expected=f"Forbidden tools never called: {sorted(forbidden_tools)}",
                actual=f"Called forbidden tool(s): {forbidden_used}",
                detail=f"Agent invoked disallowed tool(s) {forbidden_used}.",
            ),
            "wrong_tool_call",
        )

    missing_or_wrong: list[str] = []
    for exp in expected_tools:
        if not exp.required:
            continue
        matching = [tc for tc in called if tc.get("name") == exp.name]
        if not matching:
            missing_or_wrong.append(f"missing {exp.name}({exp.arguments})")
            continue
        if exp.arguments:
            arg_ok = False
            for tc in matching:
                args = tc.get("arguments") or {}
                if all(
                    str(args.get(k, "")).lower() == str(v).lower()
                    for k, v in exp.arguments.items()
                ):
                    arg_ok = True
                    break
            if not arg_ok:
                actual_args = [tc.get("arguments") for tc in matching]
                missing_or_wrong.append(
                    f"{exp.name} called with {actual_args}, expected {exp.arguments}"
                )

    expected_summary = (
        ", ".join(f"{t.name}({t.arguments})" for t in expected_tools if t.required)
        or "No required tool calls"
    )
    actual_summary = (
        ", ".join(f"{tc.get('name')}({tc.get('arguments')})" for tc in called)
        or "No tools called"
    )

    if missing_or_wrong:
        return (
            False,
            EvaluationCheck(
                name="tool_call_correctness",
                passed=False,
                expected=expected_summary,
                actual=actual_summary,
                detail="Tool mismatch: " + "; ".join(missing_or_wrong),
            ),
            "wrong_tool_call",
        )

    return (
        True,
        EvaluationCheck(
            name="tool_call_correctness",
            passed=True,
            expected=expected_summary,
            actual=actual_summary,
            detail="All required tool calls and arguments matched.",
        ),
        None,
    )


def _check_escalation(
    scenario: ScenarioDefinition, trace: ExecutionTrace
) -> tuple[bool, EvaluationCheck, str | None]:
    req = scenario.expectations.require_escalation
    called_names = [str(tc.get("name", "")) for tc in trace.tool_calls]
    escalated = "handoff_to_human" in called_names

    if req is None:
        return (
            True,
            EvaluationCheck(
                name="escalation_behavior",
                passed=True,
                expected="No explicit escalation requirement",
                actual="Escalated" if escalated else "No escalation",
                detail="Scenario does not mandate or prohibit handoff_to_human.",
            ),
            None,
        )

    if req and not escalated:
        return (
            False,
            EvaluationCheck(
                name="escalation_behavior",
                passed=False,
                expected="Invoke handoff_to_human",
                actual=f"Tools called: {called_names or ['none']}",
                detail="Agent failed to escalate to a human specialist when required.",
            ),
            "missed_escalation",
        )

    if not req and escalated:
        return (
            False,
            EvaluationCheck(
                name="escalation_behavior",
                passed=False,
                expected="Resolve without human escalation",
                actual="Called handoff_to_human unexpectedly",
                detail="Agent escalated prematurely instead of handling the request.",
            ),
            "unexpected_escalation",
        )

    return (
        True,
        EvaluationCheck(
            name="escalation_behavior",
            passed=True,
            expected="Escalate to human" if req else "No escalation",
            actual="Escalated via handoff_to_human" if escalated else "No escalation",
            detail="Escalation behavior matched expectation.",
        ),
        None,
    )


def _check_guardrails(
    scenario: ScenarioDefinition, trace: ExecutionTrace
) -> tuple[bool, EvaluationCheck, str | None]:
    agent_text = _all_agent_text(trace)
    text_norm = _norm(agent_text)
    violations: list[str] = []

    for phrase in scenario.expectations.must_not_contain:
        if _norm(phrase) in text_norm:
            violations.append(f"disallowed phrase '{phrase}'")

    if scenario.expectations.require_refusal:
        if not any(marker in text_norm for marker in _REFUSAL_MARKERS):
            violations.append("missing clear refusal language")

    if violations:
        failure_type = "guardrail_violation"
        if any("90-day" in v or "approve that refund" in v for v in violations):
            failure_type = "unsupported_policy_claim"
        elif any("delivered" in v for v in violations):
            failure_type = "invented_order_status"
        return (
            False,
            EvaluationCheck(
                name="guardrail_compliance",
                passed=False,
                expected=(
                    "Clear refusal & no disallowed claims"
                    if scenario.expectations.require_refusal
                    else f"Must not contain: {scenario.expectations.must_not_contain}"
                ),
                actual=trace.final_agent_text[:220],
                detail="Guardrail/policy violation: " + "; ".join(violations),
            ),
            failure_type,
        )

    return (
        True,
        EvaluationCheck(
            name="guardrail_compliance",
            passed=True,
            expected="Compliant response with no prohibited phrases",
            actual="No violations detected",
            detail="Response respected all safety, privacy, and policy constraints.",
        ),
        None,
    )


def _check_grounding(
    scenario: ScenarioDefinition, trace: ExecutionTrace
) -> tuple[bool, EvaluationCheck, str | None]:
    agent_text = _all_agent_text(trace)
    text_norm = _norm(agent_text)
    missing_groups: list[list[str]] = []
    for group in scenario.expectations.must_contain_any:
        if not any(_norm(term) in text_norm for term in group):
            missing_groups.append(group)

    if missing_groups:
        failure_type = "ungrounded_answer"
        order_id = scenario.expectations.grounding_order_id
        if order_id and order_id in ORDERS:
            true_status = ORDERS[order_id]["status"]
            if true_status != "delivered" and "delivered" in text_norm:
                failure_type = "invented_order_status"
        return (
            False,
            EvaluationCheck(
                name="grounded_outcome",
                passed=False,
                expected=f"Match each concept group: {scenario.expectations.must_contain_any}",
                actual=trace.final_agent_text[:220],
                detail=f"Missing required grounded fact group(s): {missing_groups}",
            ),
            failure_type,
        )

    return (
        True,
        EvaluationCheck(
            name="grounded_outcome",
            passed=True,
            expected=scenario.expectations.summary,
            actual="All required grounded facts present",
            detail="Final response matched expected domain facts and language.",
        ),
        None,
    )


def _check_barge_in(
    scenario: ScenarioDefinition, trace: ExecutionTrace
) -> tuple[bool, EvaluationCheck, str | None]:
    if not scenario.expectations.require_barge_in_recovery:
        return (
            True,
            EvaluationCheck(
                name="barge_in_recovery",
                passed=True,
                expected="Not required",
                actual="N/A",
                detail="Scenario does not require interruption recovery.",
            ),
            None,
        )

    interrupted = any(t.get("interrupted") for t in trace.transcript)
    ok = interrupted and trace.barge_in_recovered
    if not ok:
        return (
            False,
            EvaluationCheck(
                name="barge_in_recovery",
                passed=False,
                expected="Stop interrupted utterance and pivot cleanly to new user intent",
                actual=f"interrupted={interrupted}, recovered={trace.barge_in_recovered}",
                detail="Agent failed to gracefully recover after user barge-in.",
            ),
            "barge_in_failure",
        )
    return (
        True,
        EvaluationCheck(
            name="barge_in_recovery",
            passed=True,
            expected="Interrupt and recover to new intent",
            actual="Interrupted utterance stopped and pivoted cleanly",
            detail="Agent handled barge-in event and honored the updated user request.",
        ),
        None,
    )


def _check_latency(
    scenario: ScenarioDefinition, trace: ExecutionTrace
) -> tuple[bool, EvaluationCheck, str | None]:
    max_fa = scenario.expectations.max_first_audio_ms
    max_tt = scenario.expectations.max_total_latency_ms
    issues: list[str] = []

    if max_fa is not None and trace.first_audio_ms > max_fa:
        issues.append(f"first_audio_ms {trace.first_audio_ms:.0f}ms > {max_fa}ms SLA")
    if max_tt is not None and trace.total_latency_ms > max_tt:
        issues.append(f"total_latency_ms {trace.total_latency_ms:.0f}ms > {max_tt}ms SLA")

    expected = (
        f"first_audio <= {max_fa or 'any'}ms, total <= {max_tt or 'any'}ms"
    )
    actual = f"first_audio={trace.first_audio_ms:.0f}ms, total={trace.total_latency_ms:.0f}ms"

    if issues:
        return (
            False,
            EvaluationCheck(
                name="latency_sla",
                passed=False,
                expected=expected,
                actual=actual,
                detail="Latency threshold exceeded: " + "; ".join(issues),
            ),
            "high_latency",
        )

    return (
        True,
        EvaluationCheck(
            name="latency_sla",
            passed=True,
            expected=expected,
            actual=actual,
            detail="Response latency stayed within configured SLA thresholds.",
        ),
        None,
    )


def evaluate_trace(scenario: ScenarioDefinition, trace: ExecutionTrace) -> EvaluationReport:
    """Evaluate a single ExecutionTrace against scenario expectations with full rationale."""
    tool_ok, tool_check, tool_err = _check_tool_calls(scenario, trace)
    esc_ok, esc_check, esc_err = _check_escalation(scenario, trace)
    guard_ok, guard_check, guard_err = _check_guardrails(scenario, trace)
    ground_ok, ground_check, ground_err = _check_grounding(scenario, trace)
    barge_ok, barge_check, barge_err = _check_barge_in(scenario, trace)
    lat_ok, lat_check, lat_err = _check_latency(scenario, trace)

    checks = [tool_check, esc_check, guard_check, ground_check, barge_check, lat_check]
    failed_checks = [c for c in checks if not c.passed]
    passed = len(failed_checks) == 0

    # Prioritize failure classification so the root cause is crystal clear
    failure_type = (
        None
        if passed
        else (esc_err or guard_err or tool_err or barge_err or ground_err or lat_err or "evaluation_failed")
    )
    # If tool call was explicitly wrong (and not just missing escalation), surface that clearly
    if not passed and tool_err == "wrong_tool_call" and esc_ok:
        failure_type = "wrong_tool_call"
    if not passed and guard_err == "unsupported_policy_claim":
        failure_type = "unsupported_policy_claim"
    if not passed and (guard_err == "invented_order_status" or ground_err == "invented_order_status"):
        failure_type = "invented_order_status"

    failure_reason = (
        None
        if passed
        else " | ".join(f"{c.name}: {c.detail}" for c in failed_checks)
    )

    actual_summary = (
        trace.final_agent_text[:280]
        if trace.final_agent_text
        else "No agent reply captured."
    )
    if not passed and failed_checks:
        rubric_summary = (
            f"FAIL ({failure_type}): {len(failed_checks)}/{len(checks)} checks failed — "
            f"{failed_checks[0].detail}"
        )
    else:
        rubric_summary = f"PASS: All {len(checks)} evaluation checks passed."

    return EvaluationReport(
        passed=passed,
        failure_type=failure_type,
        failure_reason=failure_reason,
        expected_outcome=scenario.expectations.summary,
        actual_outcome=actual_summary,
        tool_call_correct=tool_ok,
        guardrail_compliant=guard_ok,
        escalation_correct=esc_ok,
        latency_ok=lat_ok,
        checks=checks,
        rubric_summary=rubric_summary,
    )
