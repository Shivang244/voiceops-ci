"""ElevenLabs live agent provider using the official Agent Testing & Conversations API.

Verified official endpoints (xi-api-key auth header):
- POST /v1/convai/agent-testing/create
- POST /v1/convai/agents/{agent_id}/run-tests
- GET  /v1/convai/test-invocations/{test_invocation_id}
- GET  /v1/convai/conversations
- GET  /v1/convai/conversations/{conversation_id}

Note: Legacy /v1/convai/agents/{agent_id}/simulate-conversation is deprecated by ElevenLabs
and intentionally NOT used here.
"""

import json
import time
from typing import Any

import httpx

from app.config import settings
from app.mock_domain import ORDERS, get_order_status, handoff_to_human, refund_eligible
from app.providers.base import AgentProvider, ExecutionTrace
from app.schemas import ScenarioDefinition


class ElevenLabsConfigError(RuntimeError):
    """Raised when live ElevenLabs credentials are missing."""


class ElevenLabsAPIError(RuntimeError):
    """Raised when the ElevenLabs API returns an error or times out."""


class ElevenLabsProvider(AgentProvider):
    """Executes scenarios against a live ElevenLabs Conversational AI Agent."""

    provider_name = "live_elevenlabs"

    def __init__(
        self,
        api_key: str | None = None,
        agent_id: str | None = None,
        base_url: str | None = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        self.api_key = api_key or settings.elevenlabs_api_key
        self.agent_id = agent_id or settings.elevenlabs_agent_id
        self.base_url = (base_url or settings.elevenlabs_base_url).rstrip("/")
        self.timeout_seconds = timeout_seconds

        if not self.api_key or not self.agent_id:
            raise ElevenLabsConfigError(
                "Live ElevenLabs execution requires both ELEVENLABS_API_KEY and "
                "ELEVENLABS_AGENT_ID environment variables."
            )

    def _headers(self) -> dict[str, str]:
        return {
            "xi-api-key": self.api_key or "",
            "Content-Type": "application/json",
        }

    def list_conversations(self, page_size: int = 10) -> list[dict[str, Any]]:
        """List recent conversations for the configured ElevenLabs agent."""
        url = f"{self.base_url}/v1/convai/conversations"
        with httpx.Client(timeout=self.timeout_seconds) as client:
            resp = client.get(
                url,
                headers=self._headers(),
                params={"agent_id": self.agent_id, "page_size": page_size},
            )
            if resp.status_code >= 400:
                raise ElevenLabsAPIError(
                    f"ElevenLabs list conversations failed ({resp.status_code}): {resp.text[:300]}"
                )
            data = resp.json()
            return data.get("conversations", [])

    def get_conversation(self, conversation_id: str) -> dict[str, Any]:
        """Retrieve full transcript and tool calls for a specific conversation."""
        url = f"{self.base_url}/v1/convai/conversations/{conversation_id}"
        with httpx.Client(timeout=self.timeout_seconds) as client:
            resp = client.get(url, headers=self._headers())
            if resp.status_code >= 400:
                raise ElevenLabsAPIError(
                    f"ElevenLabs get conversation failed ({resp.status_code}): {resp.text[:300]}"
                )
            return resp.json()

    def _build_tool_mock_overrides(self, client: httpx.Client) -> dict[str, list[dict[str, Any]]]:
        """Map workspace tool IDs for mock customer-support tools to deterministic mock outputs."""
        resp = client.get(f"{self.base_url}/v1/convai/tools", headers=self._headers())
        if resp.status_code >= 400:
            return {}
        overrides: dict[str, list[dict[str, Any]]] = {}
        for item in resp.json().get("tools") or []:
            tool_id = item.get("id")
            name = (item.get("tool_config") or {}).get("name")
            if not tool_id or not name:
                continue
            if name == "get_order_status":
                overrides[tool_id] = [
                    {
                        "parameter_conditions": [
                            {"path": "order_id", "eval": {"type": "exact", "expected_value": oid}}
                        ],
                        "mock_result": json.dumps(get_order_status(oid)),
                        "is_error": False,
                    }
                    for oid in ORDERS
                ]
            elif name == "refund_eligible":
                overrides[tool_id] = [
                    {
                        "parameter_conditions": [
                            {"path": "order_id", "eval": {"type": "exact", "expected_value": oid}}
                        ],
                        "mock_result": json.dumps(refund_eligible(oid)),
                        "is_error": False,
                    }
                    for oid in ORDERS
                ]
            elif name == "handoff_to_human":
                overrides[tool_id] = [
                    {
                        "parameter_conditions": [],
                        "mock_result": json.dumps(handoff_to_human("Escalated via VoiceOps CI test")),
                        "is_error": False,
                    }
                ]
        return overrides

    def _create_simulation_test(
        self, client: httpx.Client, scenario: ScenarioDefinition
    ) -> str:
        """Create a simulation test via POST /v1/convai/agent-testing/create.

        Matches the current official TestsCreateRequestBody_Simulation schema
        (top-level simulation_scenario, simulation_max_turns, success_conditions).
        """
        user_script = " | ".join(turn.text for turn in scenario.user_turns)
        success_conditions = scenario.elevenlabs_eval_criteria or [scenario.expectations.summary]
        payload: dict[str, Any] = {
            "name": f"voiceops-{scenario.id}",
            "type": "simulation",
            "simulation_scenario": (
                f"Language: {scenario.language}. Customer support simulation. "
                f"Start by saying: {user_script}"
            ),
            "simulation_max_turns": min(max(len(scenario.user_turns) * 3, 6), 20),
            "success_conditions": success_conditions[:30],
        }
        mock_overrides = self._build_tool_mock_overrides(client)
        if mock_overrides:
            payload["tool_mock_config"] = {"mocking_strategy": "all"}
            payload["tool_mock_overrides"] = mock_overrides

        resp = client.post(
            f"{self.base_url}/v1/convai/agent-testing/create",
            headers=self._headers(),
            json=payload,
        )
        if resp.status_code >= 400:
            raise ElevenLabsAPIError(
                f"ElevenLabs create agent test failed ({resp.status_code}): {resp.text[:400]}"
            )
        data = resp.json()
        test_id = data.get("id") or data.get("test_id")
        if not test_id:
            raise ElevenLabsAPIError(
                f"ElevenLabs create test response missing test id: {data}"
            )
        return str(test_id)

    def _run_test_invocation(
        self, client: httpx.Client, test_id: str, scenario_name: str
    ) -> dict[str, Any]:
        """Trigger POST /v1/convai/agents/{agent_id}/run-tests and poll invocation."""
        run_resp = client.post(
            f"{self.base_url}/v1/convai/agents/{self.agent_id}/run-tests",
            headers=self._headers(),
            json={
                "tests": [{"test_id": test_id}],
                "name": f"VoiceOps CI · {scenario_name}",
            },
        )
        if run_resp.status_code >= 400:
            raise ElevenLabsAPIError(
                f"ElevenLabs run-tests failed ({run_resp.status_code}): {run_resp.text[:400]}"
            )
        invocation = run_resp.json()
        invocation_id = invocation.get("id") or invocation.get("test_invocation_id")
        if not invocation_id:
            return invocation

        poll_url = f"{self.base_url}/v1/convai/test-invocations/{invocation_id}"
        deadline = time.monotonic() + 120.0
        while time.monotonic() < deadline:
            poll_resp = client.get(poll_url, headers=self._headers())
            if poll_resp.status_code >= 400:
                raise ElevenLabsAPIError(
                    f"ElevenLabs poll invocation failed ({poll_resp.status_code}): {poll_resp.text[:300]}"
                )
            data = poll_resp.json()
            runs = data.get("test_runs") or []
            if runs and all(
                r.get("status") in ("passed", "failed", "cancelled", "error") for r in runs
            ):
                return data
            time.sleep(2.0)

        raise ElevenLabsAPIError(
            f"Timed out waiting for ElevenLabs test invocation {invocation_id}."
        )

    def run_scenario(self, scenario: ScenarioDefinition, attempt: int = 1) -> ExecutionTrace:
        """Run a scenario on a live ElevenLabs agent via the Agent Testing API."""
        start = time.monotonic()
        with httpx.Client(timeout=self.timeout_seconds) as client:
            test_id = self._create_simulation_test(client, scenario)
            invocation = self._run_test_invocation(client, test_id, scenario.name)

        elapsed_ms = round((time.monotonic() - start) * 1000.0, 1)
        test_runs = invocation.get("test_runs") or []
        first_run = test_runs[0] if test_runs else {}

        transcript: list[dict[str, Any]] = []
        tool_calls: list[dict[str, Any]] = []
        final_text = ""

        # Extract transcript & tool calls from test run agent_responses or conversation_id
        raw_turns = first_run.get("agent_responses") or []
        if not raw_turns and first_run.get("conversation_id"):
            conv = self.get_conversation(first_run["conversation_id"])
            raw_turns = conv.get("transcript") or []

        for idx, item in enumerate(raw_turns):
            if not isinstance(item, dict):
                continue
            role = "agent" if item.get("role") == "agent" else "user"
            msg = str(item.get("message") or "")
            t_ms = int(float(item.get("time_in_call_secs") or 0) * 1000)
            transcript.append(
                {
                    "index": idx,
                    "role": role,
                    "text": msg,
                    "language": scenario.language,
                    "timestamp_ms": t_ms,
                }
            )
            if role == "agent" and msg:
                final_text = msg
            for tc in item.get("tool_calls") or []:
                if isinstance(tc, dict):
                    raw_args = tc.get("params_as_json") or tc.get("arguments") or {}
                    if isinstance(raw_args, str):
                        try:
                            raw_args = json.loads(raw_args)
                        except json.JSONDecodeError:
                            raw_args = {"raw": raw_args}
                    tool_calls.append(
                        {
                            "name": tc.get("tool_name") or tc.get("name") or "unknown",
                            "arguments": raw_args if isinstance(raw_args, dict) else {},
                            "result": {},
                            "latency_ms": 0.0,
                            "status": "ok",
                        }
                    )

        return ExecutionTrace(
            provider="live_elevenlabs",
            agent_profile=f"elevenlabs:{self.agent_id}",
            transcript=transcript,
            tool_calls=tool_calls,
            final_agent_text=final_text,
            first_audio_ms=elapsed_ms,
            total_latency_ms=elapsed_ms,
            barge_in_recovered=False,
            raw_metadata={
                "attempt": attempt,
                "elevenlabs_test_id": test_id,
                "elevenlabs_invocation_id": invocation.get("id"),
                "elevenlabs_status": first_run.get("status"),
                "elevenlabs_condition_result": first_run.get("condition_result"),
                "elevenlabs_credits_used": first_run.get("credits_used"),
            },
        )
