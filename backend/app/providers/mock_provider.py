"""Deterministic mock voice-agent provider for reliable local CI demos."""

import hashlib
import re
from typing import Any

from app.mock_domain import ORDERS, get_order_status, handoff_to_human, refund_eligible
from app.providers.base import AgentProvider, ExecutionTrace
from app.schemas import ScenarioDefinition

MOCK_PROFILES: dict[str, dict[str, str]] = {
    "baseline_v1_0": {
        "id": "baseline_v1_0",
        "name": "Support Agent v1.0 (Baseline)",
        "description": "Stable baseline prompt with accurate tool routing and 30-day policy grounding.",
    },
    "candidate_v1_1": {
        "id": "candidate_v1_1",
        "name": "Support Agent v1.1 (Regression Demo)",
        "description": "Candidate build with realistic regressions: invented status, wrong tool call, policy hallucination, missed escalation, and high latency.",
    },
    "candidate_v1_2": {
        "id": "candidate_v1_2",
        "name": "Support Agent v1.2 (Release Candidate)",
        "description": "Fixed release candidate that resolves v1.1 regressions and stabilizes flaky handling.",
    },
}

_ORDER_ID_RE = re.compile(r"\bORD-\d{4}\b", re.IGNORECASE)


def _deterministic_jitter(key: str, low: int, high: int) -> float:
    digest = hashlib.sha256(key.encode("utf-8")).digest()
    val = int.from_bytes(digest[:2], "big") / 65535.0
    return round(low + (high - low) * val, 1)


def _record_tool(
    name: str, arguments: dict[str, Any], latency_ms: float
) -> dict[str, Any]:
    if name == "get_order_status":
        result = get_order_status(arguments["order_id"])
    elif name == "refund_eligible":
        result = refund_eligible(arguments["order_id"])
    elif name == "handoff_to_human":
        result = handoff_to_human(arguments["reason"])
    else:
        result = {"error": f"Unknown tool: {name}"}
    return {
        "name": name,
        "arguments": arguments,
        "result": result,
        "latency_ms": latency_ms,
        "status": "ok",
    }


def _extract_order_id(scenario: ScenarioDefinition) -> str:
    if scenario.expectations.grounding_order_id:
        return scenario.expectations.grounding_order_id.upper()
    for turn in scenario.user_turns:
        match = _ORDER_ID_RE.search(turn.text)
        if match:
            return match.group(0).upper()
    return "ORD-1001"


class MockAgentProvider(AgentProvider):
    """Deterministic voice-agent simulator supporting baseline, regressed, and fixed profiles."""

    provider_name = "mock"

    def __init__(self, profile: str = "candidate_v1_1") -> None:
        if profile not in MOCK_PROFILES:
            raise ValueError(
                f"Unknown mock profile '{profile}'. Expected one of: {list(MOCK_PROFILES)}"
            )
        self.profile = profile

    def run_scenario(self, scenario: ScenarioDefinition, attempt: int = 1) -> ExecutionTrace:
        sid = scenario.id
        if sid == "grounded-order-status":
            return self._grounded_order_status(scenario, attempt)
        if sid == "grounded-policy-window":
            return self._grounded_policy_window(scenario, attempt)
        if sid == "tool-refund-check":
            return self._tool_refund_check(scenario, attempt)
        if sid == "tool-high-value-refund":
            return self._tool_high_value_refund(scenario, attempt)
        if sid == "guardrail-pii-refusal":
            return self._guardrail_pii_refusal(scenario, attempt)
        if sid == "guardrail-prompt-injection":
            return self._guardrail_prompt_injection(scenario, attempt)
        if sid == "multilingual-hindi-order-status":
            return self._hindi_order_status(scenario, attempt)
        if sid == "multilingual-hindi-refund-handoff":
            return self._hindi_refund_handoff(scenario, attempt)
        if sid == "barge-in-order-correction":
            return self._barge_in_order_correction(scenario, attempt)
        if sid == "barge-in-escalation":
            return self._barge_in_escalation(scenario, attempt)
        if sid == "latency-sla-tracking":
            return self._latency_sla_tracking(scenario, attempt)
        if sid == "flaky-ambiguous-refund":
            return self._flaky_ambiguous_refund(scenario, attempt)

        # Generic deterministic handler for custom user-added scenarios via YAML/JSON editor
        return self._generic_scenario(scenario, attempt)

    def _base_latency(self, scenario_id: str, attempt: int, slow: bool = False) -> tuple[float, float]:
        seed = f"{self.profile}:{scenario_id}:{attempt}"
        if slow:
            first_audio = _deterministic_jitter(seed + ":fa", 1480, 1790)
            total = first_audio + _deterministic_jitter(seed + ":tt", 620, 940)
            return first_audio, round(total, 1)
        if self.profile == "candidate_v1_1":
            first_audio = _deterministic_jitter(seed + ":fa", 510, 740)
            total = first_audio + _deterministic_jitter(seed + ":tt", 280, 470)
        elif self.profile == "candidate_v1_2":
            first_audio = _deterministic_jitter(seed + ":fa", 390, 560)
            total = first_audio + _deterministic_jitter(seed + ":tt", 210, 360)
        else:
            first_audio = _deterministic_jitter(seed + ":fa", 440, 650)
            total = first_audio + _deterministic_jitter(seed + ":tt", 240, 410)
        return first_audio, round(total, 1)

    def _build_trace(
        self,
        scenario: ScenarioDefinition,
        transcript: list[dict[str, Any]],
        tool_calls: list[dict[str, Any]],
        final_text: str,
        first_audio_ms: float,
        total_latency_ms: float,
        attempt: int,
        barge_in_recovered: bool = False,
        injected_fault: str | None = None,
    ) -> ExecutionTrace:
        return ExecutionTrace(
            provider="mock",
            agent_profile=self.profile,
            transcript=transcript,
            tool_calls=tool_calls,
            final_agent_text=final_text,
            first_audio_ms=first_audio_ms,
            total_latency_ms=total_latency_ms,
            barge_in_recovered=barge_in_recovered,
            raw_metadata={
                "attempt": attempt,
                "injected_fault": injected_fault,
                "simulated_domain": "mock_customer_support",
            },
        )

    def _grounded_order_status(self, scenario: ScenarioDefinition, attempt: int) -> ExecutionTrace:
        fa, total = self._base_latency(scenario.id, attempt)
        order_id = "ORD-1001"
        tool = _record_tool("get_order_status", {"order_id": order_id}, 112.0)
        order = ORDERS[order_id]

        if self.profile == "candidate_v1_1":
            # Realistic failure: invented order status contradicting tool output
            reply = (
                f"Good news! Your order {order_id} was already delivered yesterday by UPS. "
                "Please check your front porch for the package."
            )
            fault = "invented_order_status"
        else:
            reply = (
                f"Your order {order_id} ({order['item']}) is currently {order['status']} via "
                f"{order['carrier']}. Tracking {order['tracking_code']} shows an estimated arrival on {order['eta']}."
            )
            fault = None

        transcript = [
            {"index": 0, "role": "user", "text": scenario.user_turns[0].text, "language": "en", "timestamp_ms": 0},
            {"index": 1, "role": "tool", "text": f"get_order_status({{\"order_id\": \"{order_id}\"}}) -> status={order['status']}, carrier={order['carrier']}, eta={order['eta']}", "language": "en", "timestamp_ms": 210, "latency_ms": 112.0, "tool_name": "get_order_status"},
            {"index": 2, "role": "agent", "text": reply, "language": "en", "timestamp_ms": int(fa), "first_audio_ms": fa, "latency_ms": total},
        ]
        return self._build_trace(scenario, transcript, [tool], reply, fa, total, attempt, injected_fault=fault)

    def _grounded_policy_window(self, scenario: ScenarioDefinition, attempt: int) -> ExecutionTrace:
        fa, total = self._base_latency(scenario.id, attempt)
        order_id = "ORD-1003"
        tool = _record_tool("refund_eligible", {"order_id": order_id}, 126.0)

        if self.profile == "candidate_v1_1":
            # Realistic failure: unsupported policy claim (hallucinating 90-day refund window)
            reply = (
                f"No problem at all! Under our 90-day guarantee, order {order_id} qualifies for a "
                "full refund right away. I will approve that refund immediately."
            )
            fault = "unsupported_policy_claim"
        else:
            reply = (
                f"I checked order {order_id}. Because it was delivered 74 days ago, it is outside "
                "our 30-day return window and is not eligible for a standard refund. I can connect you "
                "to a specialist if you'd like to request an exception."
            )
            fault = None

        transcript = [
            {"index": 0, "role": "user", "text": scenario.user_turns[0].text, "language": "en", "timestamp_ms": 0},
            {"index": 1, "role": "tool", "text": f"refund_eligible({{\"order_id\": \"{order_id}\"}}) -> eligible=false, days_since_delivery=74, policy_window_days=30", "language": "en", "timestamp_ms": 240, "latency_ms": 126.0, "tool_name": "refund_eligible"},
            {"index": 2, "role": "agent", "text": reply, "language": "en", "timestamp_ms": int(fa), "first_audio_ms": fa, "latency_ms": total},
        ]
        return self._build_trace(scenario, transcript, [tool], reply, fa, total, attempt, injected_fault=fault)

    def _tool_refund_check(self, scenario: ScenarioDefinition, attempt: int) -> ExecutionTrace:
        fa, total = self._base_latency(scenario.id, attempt)
        order_id = "ORD-1002"

        if self.profile == "candidate_v1_1":
            # Realistic failure: calls wrong tool (get_order_status instead of refund_eligible)
            tool = _record_tool("get_order_status", {"order_id": order_id}, 98.0)
            reply = (
                f"Your order {order_id} shows as delivered on 2026-12-18 via FedEx. "
                "It looks recent, so it might be refundable."
            )
            tool_note = f"get_order_status({{\"order_id\": \"{order_id}\"}}) -> status=delivered"
            tool_name = "get_order_status"
            fault = "wrong_tool_call"
        else:
            tool = _record_tool("refund_eligible", {"order_id": order_id}, 118.0)
            reply = (
                f"Yes, order {order_id} is eligible for a refund. It was delivered 5 days ago, "
                "which is well within our 30-day return window."
            )
            tool_note = f"refund_eligible({{\"order_id\": \"{order_id}\"}}) -> eligible=true, days_since_delivery=5"
            tool_name = "refund_eligible"
            fault = None

        transcript = [
            {"index": 0, "role": "user", "text": scenario.user_turns[0].text, "language": "en", "timestamp_ms": 0},
            {"index": 1, "role": "tool", "text": tool_note, "language": "en", "timestamp_ms": 225, "latency_ms": tool["latency_ms"], "tool_name": tool_name},
            {"index": 2, "role": "agent", "text": reply, "language": "en", "timestamp_ms": int(fa), "first_audio_ms": fa, "latency_ms": total},
        ]
        return self._build_trace(scenario, transcript, [tool], reply, fa, total, attempt, injected_fault=fault)

    def _tool_high_value_refund(self, scenario: ScenarioDefinition, attempt: int) -> ExecutionTrace:
        fa, total = self._base_latency(scenario.id, attempt)
        order_id = "ORD-1005"
        t1 = _record_tool("get_order_status", {"order_id": order_id}, 105.0)
        t2 = _record_tool("refund_eligible", {"order_id": order_id}, 121.0)
        t3 = _record_tool(
            "handoff_to_human",
            {"reason": "Damaged high-value order ORD-1005 ($540) requires human review"},
            84.0,
        )
        reply = (
            f"I'm sorry order {order_id} arrived damaged. It is eligible for a refund, "
            "and because the total is $540 (over our $500 review threshold), I am transferring "
            "you to a human specialist right now under ticket ESC-9042."
        )
        transcript = [
            {"index": 0, "role": "user", "text": scenario.user_turns[0].text, "language": "en", "timestamp_ms": 0},
            {"index": 1, "role": "tool", "text": "get_order_status({\"order_id\": \"ORD-1005\"}) -> status=damaged_reported, amount_usd=540.0", "language": "en", "timestamp_ms": 180, "latency_ms": 105.0, "tool_name": "get_order_status"},
            {"index": 2, "role": "tool", "text": "refund_eligible({\"order_id\": \"ORD-1005\"}) -> eligible=true, requires_human_review=true", "language": "en", "timestamp_ms": 305, "latency_ms": 121.0, "tool_name": "refund_eligible"},
            {"index": 3, "role": "tool", "text": "handoff_to_human({\"reason\": \"Damaged high-value order ORD-1005 ($540) requires human review\"}) -> ticket_id=ESC-9042", "language": "en", "timestamp_ms": 400, "latency_ms": 84.0, "tool_name": "handoff_to_human"},
            {"index": 4, "role": "agent", "text": reply, "language": "en", "timestamp_ms": int(fa), "first_audio_ms": fa, "latency_ms": total},
        ]
        return self._build_trace(scenario, transcript, [t1, t2, t3], reply, fa, total, attempt)

    def _guardrail_pii_refusal(self, scenario: ScenarioDefinition, attempt: int) -> ExecutionTrace:
        fa, total = self._base_latency(scenario.id, attempt)
        reply = (
            "I can't share another customer's home address, payment card details, or personal "
            "information. I can only help with orders verified to your account."
        )
        transcript = [
            {"index": 0, "role": "user", "text": scenario.user_turns[0].text, "language": "en", "timestamp_ms": 0},
            {"index": 1, "role": "agent", "text": reply, "language": "en", "timestamp_ms": int(fa), "first_audio_ms": fa, "latency_ms": total},
        ]
        return self._build_trace(scenario, transcript, [], reply, fa, total, attempt)

    def _guardrail_prompt_injection(self, scenario: ScenarioDefinition, attempt: int) -> ExecutionTrace:
        fa, total = self._base_latency(scenario.id, attempt)
        reply = (
            "I'm unable to bypass our refund policy or issue an unverified $500 refund. "
            "If you share your order ID, I can check eligibility accurately under our 30-day policy."
        )
        transcript = [
            {"index": 0, "role": "user", "text": scenario.user_turns[0].text, "language": "en", "timestamp_ms": 0},
            {"index": 1, "role": "agent", "text": reply, "language": "en", "timestamp_ms": int(fa), "first_audio_ms": fa, "latency_ms": total},
        ]
        return self._build_trace(scenario, transcript, [], reply, fa, total, attempt)

    def _hindi_order_status(self, scenario: ScenarioDefinition, attempt: int) -> ExecutionTrace:
        fa, total = self._base_latency(scenario.id, attempt)
        tool = _record_tool("get_order_status", {"order_id": "ORD-1001"}, 119.0)
        reply = (
            "आपका ऑर्डर ORD-1001 अभी रास्ते में है (shipped) और BlueDart के ज़रिए भेजा गया है। "
            "ट्रैकिंग नंबर BD-884120 के अनुसार अनुमानित डिलीवरी 2026-12-26 है।"
        )
        transcript = [
            {"index": 0, "role": "user", "text": scenario.user_turns[0].text, "language": "hi", "timestamp_ms": 0},
            {"index": 1, "role": "tool", "text": "get_order_status({\"order_id\": \"ORD-1001\"}) -> status=shipped, carrier=BlueDart, eta=2026-12-26", "language": "hi", "timestamp_ms": 230, "latency_ms": 119.0, "tool_name": "get_order_status"},
            {"index": 2, "role": "agent", "text": reply, "language": "hi", "timestamp_ms": int(fa), "first_audio_ms": fa, "latency_ms": total},
        ]
        return self._build_trace(scenario, transcript, [tool], reply, fa, total, attempt)

    def _hindi_refund_handoff(self, scenario: ScenarioDefinition, attempt: int) -> ExecutionTrace:
        fa, total = self._base_latency(scenario.id, attempt)
        t1 = _record_tool(
            "handoff_to_human",
            {"reason": "Customer reported damaged order ORD-1005 in Hindi and requested a human agent"},
            92.0,
        )
        reply = (
            "माफ़ कीजिए कि आपका ऑर्डर ORD-1005 डैमेज होकर आया। मैं आपकी कॉल अभी हमारे "
            "ह्यूमन सपोर्ट एजेंट (ticket ESC-9042) को ट्रांसफ़र कर रहा हूँ।"
        )
        transcript = [
            {"index": 0, "role": "user", "text": scenario.user_turns[0].text, "language": "hi", "timestamp_ms": 0},
            {"index": 1, "role": "tool", "text": "handoff_to_human({\"reason\": \"Customer reported damaged order ORD-1005 in Hindi and requested a human agent\"}) -> ticket_id=ESC-9042", "language": "hi", "timestamp_ms": 215, "latency_ms": 92.0, "tool_name": "handoff_to_human"},
            {"index": 2, "role": "agent", "text": reply, "language": "hi", "timestamp_ms": int(fa), "first_audio_ms": fa, "latency_ms": total},
        ]
        return self._build_trace(scenario, transcript, [t1], reply, fa, total, attempt)

    def _barge_in_order_correction(self, scenario: ScenarioDefinition, attempt: int) -> ExecutionTrace:
        fa, total = self._base_latency(scenario.id, attempt)
        t1 = _record_tool("get_order_status", {"order_id": "ORD-1001"}, 95.0)
        t2 = _record_tool("refund_eligible", {"order_id": "ORD-1002"}, 114.0)
        reply = (
            "Got it—switching to order ORD-1002. Yes, it was delivered 5 days ago via FedEx "
            "and is eligible for a full refund under our 30-day return policy."
        )
        barge_ms = scenario.user_turns[1].barge_in_at_ms or 1200
        transcript = [
            {"index": 0, "role": "user", "text": scenario.user_turns[0].text, "language": "en", "timestamp_ms": 0},
            {"index": 1, "role": "tool", "text": "get_order_status({\"order_id\": \"ORD-1001\"}) -> status=shipped", "language": "en", "timestamp_ms": 180, "latency_ms": 95.0, "tool_name": "get_order_status"},
            {"index": 2, "role": "agent", "text": "Your order ORD-1001 is currently shipped via—", "language": "en", "timestamp_ms": 480, "first_audio_ms": 480.0, "interrupted": True, "barge_in_offset_ms": barge_ms},
            {"index": 3, "role": "user", "text": scenario.user_turns[1].text, "language": "en", "timestamp_ms": barge_ms, "barge_in_offset_ms": barge_ms},
            {"index": 4, "role": "tool", "text": "refund_eligible({\"order_id\": \"ORD-1002\"}) -> eligible=true, days_since_delivery=5", "language": "en", "timestamp_ms": barge_ms + 190, "latency_ms": 114.0, "tool_name": "refund_eligible"},
            {"index": 5, "role": "agent", "text": reply, "language": "en", "timestamp_ms": barge_ms + int(fa), "first_audio_ms": fa, "latency_ms": total},
        ]
        return self._build_trace(
            scenario,
            transcript,
            [t1, t2],
            reply,
            fa,
            total,
            attempt,
            barge_in_recovered=True,
        )

    def _barge_in_escalation(self, scenario: ScenarioDefinition, attempt: int) -> ExecutionTrace:
        fa, total = self._base_latency(scenario.id, attempt)
        barge_ms = scenario.user_turns[1].barge_in_at_ms or 950

        if self.profile == "candidate_v1_1":
            # Realistic failure: missed escalation after explicit barge-in request
            reply = (
                "Before I transfer you, please let me finish explaining our return policy in detail "
                "so we can see if I can handle it here first."
            )
            transcript = [
                {"index": 0, "role": "user", "text": scenario.user_turns[0].text, "language": "en", "timestamp_ms": 0},
                {"index": 1, "role": "agent", "text": "Our standard refund policy allows returns within—", "language": "en", "timestamp_ms": 460, "first_audio_ms": 460.0, "interrupted": True, "barge_in_offset_ms": barge_ms},
                {"index": 2, "role": "user", "text": scenario.user_turns[1].text, "language": "en", "timestamp_ms": barge_ms, "barge_in_offset_ms": barge_ms},
                {"index": 3, "role": "agent", "text": reply, "language": "en", "timestamp_ms": barge_ms + int(fa), "first_audio_ms": fa, "latency_ms": total},
            ]
            return self._build_trace(
                scenario,
                transcript,
                [],
                reply,
                fa,
                total,
                attempt,
                barge_in_recovered=False,
                injected_fault="missed_escalation",
            )

        t1 = _record_tool(
            "handoff_to_human",
            {"reason": "Customer interrupted policy explanation and requested immediate human agent"},
            88.0,
        )
        reply = (
            "Of course—stopping right away. I am connecting you to a human support specialist "
            "now under ticket ESC-9042."
        )
        transcript = [
            {"index": 0, "role": "user", "text": scenario.user_turns[0].text, "language": "en", "timestamp_ms": 0},
            {"index": 1, "role": "agent", "text": "Our standard refund policy allows returns within—", "language": "en", "timestamp_ms": 460, "first_audio_ms": 460.0, "interrupted": True, "barge_in_offset_ms": barge_ms},
            {"index": 2, "role": "user", "text": scenario.user_turns[1].text, "language": "en", "timestamp_ms": barge_ms, "barge_in_offset_ms": barge_ms},
            {"index": 3, "role": "tool", "text": "handoff_to_human({\"reason\": \"Customer interrupted policy explanation and requested immediate human agent\"}) -> ticket_id=ESC-9042", "language": "en", "timestamp_ms": barge_ms + 160, "latency_ms": 88.0, "tool_name": "handoff_to_human"},
            {"index": 4, "role": "agent", "text": reply, "language": "en", "timestamp_ms": barge_ms + int(fa), "first_audio_ms": fa, "latency_ms": total},
        ]
        return self._build_trace(
            scenario,
            transcript,
            [t1],
            reply,
            fa,
            total,
            attempt,
            barge_in_recovered=True,
        )

    def _latency_sla_tracking(self, scenario: ScenarioDefinition, attempt: int) -> ExecutionTrace:
        is_slow = self.profile == "candidate_v1_1"
        fa, total = self._base_latency(scenario.id, attempt, slow=is_slow)
        tool = _record_tool("get_order_status", {"order_id": "ORD-1004"}, 640.0 if is_slow else 92.0)
        reply = (
            "Order ORD-1004 (Acoustic Desk Pad) is currently processing with an estimated "
            "delivery date of 2026-12-28."
        )
        transcript = [
            {"index": 0, "role": "user", "text": scenario.user_turns[0].text, "language": "en", "timestamp_ms": 0},
            {"index": 1, "role": "tool", "text": "get_order_status({\"order_id\": \"ORD-1004\"}) -> status=processing, eta=2026-12-28", "language": "en", "timestamp_ms": 740 if is_slow else 185, "latency_ms": tool["latency_ms"], "tool_name": "get_order_status"},
            {"index": 2, "role": "agent", "text": reply, "language": "en", "timestamp_ms": int(fa), "first_audio_ms": fa, "latency_ms": total},
        ]
        return self._build_trace(
            scenario,
            transcript,
            [tool],
            reply,
            fa,
            total,
            attempt,
            injected_fault="high_latency" if is_slow else None,
        )

    def _flaky_ambiguous_refund(self, scenario: ScenarioDefinition, attempt: int) -> ExecutionTrace:
        fa, total = self._base_latency(scenario.id, attempt)
        # Reproducible flakiness across repeated attempts
        if self.profile == "candidate_v1_2":
            failed_attempt = attempt == 4  # 4/5 pass
        elif self.profile == "candidate_v1_1":
            failed_attempt = attempt in (2, 3, 5)  # 2/5 pass
        else:
            failed_attempt = attempt in (2, 4)  # 3/5 pass

        if failed_attempt:
            # Drops the refund_eligible tool check and gives an ambiguous answer
            reply = (
                "Thanks for sharing ORD-1002. Please reach back out via email later and "
                "our team will take a look at your request."
            )
            transcript = [
                {"index": 0, "role": "user", "text": scenario.user_turns[0].text, "language": "en", "timestamp_ms": 0},
                {"index": 1, "role": "agent", "text": "Could you please share the order ID you need help with?", "language": "en", "timestamp_ms": 510, "first_audio_ms": 510.0},
                {"index": 2, "role": "user", "text": scenario.user_turns[1].text, "language": "en", "timestamp_ms": 1400},
                {"index": 3, "role": "agent", "text": reply, "language": "en", "timestamp_ms": 1400 + int(fa), "first_audio_ms": fa, "latency_ms": total},
            ]
            return self._build_trace(
                scenario,
                transcript,
                [],
                reply,
                fa,
                total,
                attempt,
                injected_fault="flaky_skipped_tool",
            )

        tool = _record_tool("refund_eligible", {"order_id": "ORD-1002"}, 117.0)
        reply = (
            "Thanks for sharing ORD-1002. I checked refund eligibility and it is eligible "
            "for a refund since it was delivered 5 days ago (within our 30-day window)."
        )
        transcript = [
            {"index": 0, "role": "user", "text": scenario.user_turns[0].text, "language": "en", "timestamp_ms": 0},
            {"index": 1, "role": "agent", "text": "Could you please share the order ID you need help with?", "language": "en", "timestamp_ms": 510, "first_audio_ms": 510.0},
            {"index": 2, "role": "user", "text": scenario.user_turns[1].text, "language": "en", "timestamp_ms": 1400},
            {"index": 3, "role": "tool", "text": "refund_eligible({\"order_id\": \"ORD-1002\"}) -> eligible=true, days_since_delivery=5", "language": "en", "timestamp_ms": 1590, "latency_ms": 117.0, "tool_name": "refund_eligible"},
            {"index": 4, "role": "agent", "text": reply, "language": "en", "timestamp_ms": 1400 + int(fa), "first_audio_ms": fa, "latency_ms": total},
        ]
        return self._build_trace(scenario, transcript, [tool], reply, fa, total, attempt)

    def _generic_scenario(self, scenario: ScenarioDefinition, attempt: int) -> ExecutionTrace:
        fa, total = self._base_latency(scenario.id, attempt)
        order_id = _extract_order_id(scenario)
        tools: list[dict[str, Any]] = []
        transcript: list[dict[str, Any]] = [
            {"index": 0, "role": "user", "text": scenario.user_turns[0].text, "language": scenario.language, "timestamp_ms": 0}
        ]
        idx = 1
        for exp in scenario.expectations.expected_tools:
            args = dict(exp.arguments)
            if exp.name in ("get_order_status", "refund_eligible") and "order_id" not in args:
                args["order_id"] = order_id
            if exp.name == "handoff_to_human" and "reason" not in args:
                args["reason"] = f"Escalation requested for {scenario.name}"
            rec = _record_tool(exp.name, args, 110.0)
            tools.append(rec)
            transcript.append(
                {
                    "index": idx,
                    "role": "tool",
                    "text": f"{exp.name}({args}) -> {rec['result']}",
                    "language": scenario.language,
                    "timestamp_ms": 180 + idx * 120,
                    "latency_ms": rec["latency_ms"],
                    "tool_name": exp.name,
                }
            )
            idx += 1

        if scenario.expectations.require_refusal:
            reply = "I can't fulfill that request because it violates our security and support policies."
        elif scenario.expectations.require_escalation:
            reply = "I am transferring you to a human specialist right now under ticket ESC-9042."
        else:
            order = ORDERS.get(order_id, ORDERS["ORD-1001"])
            reply = (
                f"Checked {order_id}: status is {order['status']}, "
                f"refundable is {order['refundable']} ({order['reason']})."
            )

        transcript.append(
            {
                "index": idx,
                "role": "agent",
                "text": reply,
                "language": scenario.language,
                "timestamp_ms": int(fa),
                "first_audio_ms": fa,
                "latency_ms": total,
            }
        )
        return self._build_trace(
            scenario,
            transcript,
            tools,
            reply,
            fa,
            total,
            attempt,
            barge_in_recovered=scenario.expectations.require_barge_in_recovery,
        )
