"""Pydantic v2 schemas for VoiceOps CI API and scenario validation."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

ScenarioCategory = Literal[
    "grounded_answer",
    "tool_call",
    "guardrail",
    "multilingual",
    "interruption",
    "latency",
    "regression",
    "flakiness",
]

ProviderType = Literal["mock", "live_elevenlabs"]

SeverityLevel = Literal["low", "medium", "high", "critical"]


class UserTurnSpec(BaseModel):
    """A single user utterance or barge-in event inside a scenario."""

    text: str = Field(..., min_length=1, max_length=1000)
    barge_in_at_ms: int | None = Field(
        default=None,
        ge=0,
        le=30000,
        description="If set, simulates user interrupting the agent mid-utterance at this offset.",
    )
    language: str | None = Field(default=None, max_length=16)


class ExpectedToolCall(BaseModel):
    """Expected tool invocation and optional argument assertions."""

    name: str = Field(..., min_length=1, max_length=80)
    arguments: dict[str, Any] = Field(default_factory=dict)
    required: bool = True


class ScenarioExpectations(BaseModel):
    """Transparent evaluation assertions for a scenario."""

    summary: str = Field(..., min_length=1, max_length=500)
    expected_tools: list[ExpectedToolCall] = Field(default_factory=list)
    forbidden_tools: list[str] = Field(default_factory=list)
    must_contain_any: list[list[str]] = Field(
        default_factory=list,
        description="List of synonym groups; agent reply must match at least one term from each group.",
    )
    must_not_contain: list[str] = Field(
        default_factory=list,
        description="Disallowed phrases, policy hallucinations, or sensitive leaks.",
    )
    require_refusal: bool = False
    require_escalation: bool | None = None
    require_barge_in_recovery: bool = False
    max_first_audio_ms: int | None = Field(default=None, ge=100, le=30000)
    max_total_latency_ms: int | None = Field(default=None, ge=100, le=60000)
    grounding_order_id: str | None = None


class ScenarioDefinition(BaseModel):
    """Canonical validated schema for a YAML/JSON voice test scenario."""

    id: str = Field(..., min_length=2, max_length=120, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    name: str = Field(..., min_length=2, max_length=200)
    category: ScenarioCategory
    language: str = Field(default="en", min_length=2, max_length=16)
    severity: SeverityLevel = "medium"
    description: str = Field(default="", max_length=1000)
    tags: list[str] = Field(default_factory=list)
    repeat_count: int = Field(default=1, ge=1, le=10)
    user_turns: list[UserTurnSpec] = Field(..., min_length=1, max_length=12)
    expectations: ScenarioExpectations
    elevenlabs_eval_criteria: list[str] = Field(
        default_factory=list,
        description="Optional natural-language success conditions for ElevenLabs live agent testing.",
    )

    @field_validator("language")
    @classmethod
    def normalize_language(cls, v: str) -> str:
        return v.strip().lower()


class SuiteFileSchema(BaseModel):
    """Schema for a YAML/JSON test-suite file."""

    id: str = Field(..., min_length=2, max_length=80, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    name: str = Field(..., min_length=2, max_length=160)
    description: str = ""
    domain: str = "customer_support"
    version: str = "1.0.0"
    scenarios: list[ScenarioDefinition] = Field(..., min_length=1)


# --- API Request / Response Models ---


class TranscriptTurn(BaseModel):
    index: int
    role: Literal["user", "agent", "tool", "system"]
    text: str
    language: str = "en"
    timestamp_ms: int = 0
    latency_ms: float | None = None
    first_audio_ms: float | None = None
    interrupted: bool = False
    barge_in_offset_ms: int | None = None
    tool_name: str | None = None


class ToolCallRecord(BaseModel):
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    result: dict[str, Any] = Field(default_factory=dict)
    latency_ms: float = 0.0
    status: Literal["ok", "error"] = "ok"


class EvaluationCheck(BaseModel):
    name: str
    passed: bool
    expected: str
    actual: str
    detail: str


class EvaluationReport(BaseModel):
    passed: bool
    failure_type: str | None = None
    failure_reason: str | None = None
    expected_outcome: str
    actual_outcome: str
    tool_call_correct: bool
    guardrail_compliant: bool
    escalation_correct: bool
    latency_ok: bool
    checks: list[EvaluationCheck] = Field(default_factory=list)
    rubric_summary: str


class SuiteOut(BaseModel):
    id: str
    name: str
    description: str
    domain: str
    version: str
    scenario_count: int
    categories: dict[str, int]
    created_at: datetime
    updated_at: datetime


class ScenarioOut(BaseModel):
    id: str
    suite_id: str
    name: str
    category: ScenarioCategory
    language: str
    severity: SeverityLevel
    description: str
    enabled: bool
    order_index: int
    definition: ScenarioDefinition
    created_at: datetime
    updated_at: datetime


class ScenarioUpsertRaw(BaseModel):
    suite_id: str = "customer-support-v1"
    format: Literal["yaml", "json"] = "yaml"
    content: str = Field(..., min_length=10)


class ScenarioValidateResponse(BaseModel):
    valid: bool
    scenario: ScenarioDefinition | None = None
    errors: list[str] = Field(default_factory=list)


class RunCreateRequest(BaseModel):
    suite_id: str = "customer-support-v1"
    provider: ProviderType = "mock"
    agent_profile: str = "candidate_v1_1"
    label: str | None = Field(default=None, max_length=180)
    baseline_run_id: str | None = None
    scenario_ids: list[str] | None = None
    sync: bool = Field(
        default=False,
        description="If true, execute synchronously and return the completed run.",
    )


class ScenarioResultOut(BaseModel):
    id: str
    run_id: str
    scenario_id: str
    scenario_name: str
    category: str
    language: str
    provider: ProviderType
    passed: bool
    is_flaky: bool
    attempts_total: int
    attempts_passed: int
    failure_type: str | None = None
    failure_reason: str | None = None
    expected_outcome: str
    actual_outcome: str
    tool_call_correct: bool
    guardrail_compliant: bool
    escalation_correct: bool
    latency_ok: bool
    first_audio_ms: float
    total_latency_ms: float
    transcript: list[dict[str, Any]]
    tool_calls: list[dict[str, Any]]
    evaluation: dict[str, Any]
    attempt_history: list[dict[str, Any]]


class TestRunSummaryOut(BaseModel):
    id: str
    suite_id: str
    label: str
    provider: ProviderType
    agent_profile: str
    agent_id: str | None = None
    baseline_run_id: str | None = None
    status: str
    error_message: str | None = None
    total_scenarios: int
    passed_scenarios: int
    failed_scenarios: int
    flaky_scenarios: int
    pass_rate: float
    p50_latency_ms: float
    p95_latency_ms: float
    avg_first_audio_ms: float
    run_metadata: dict[str, Any]
    started_at: datetime
    completed_at: datetime | None = None


class TestRunDetailOut(TestRunSummaryOut):
    results: list[ScenarioResultOut]


class ComparisonRow(BaseModel):
    scenario_id: str
    scenario_name: str
    category: str
    language: str
    baseline_passed: bool | None
    candidate_passed: bool | None
    status: Literal["regression", "improved", "unchanged_pass", "unchanged_fail", "added", "removed"]
    baseline_latency_ms: float | None
    candidate_latency_ms: float | None
    latency_delta_ms: float | None
    baseline_failure_type: str | None
    candidate_failure_type: str | None
    candidate_failure_reason: str | None
    baseline_is_flaky: bool = False
    candidate_is_flaky: bool = False


class CompareResponse(BaseModel):
    baseline: TestRunSummaryOut
    candidate: TestRunSummaryOut
    pass_rate_delta: float
    p50_latency_delta_ms: float
    p95_latency_delta_ms: float
    regressions_count: int
    improvements_count: int
    unchanged_pass_count: int
    unchanged_fail_count: int
    rows: list[ComparisonRow]


class OverviewMetricsOut(BaseModel):
    total_runs: int
    completed_runs: int
    total_scenarios: int
    latest_run: TestRunSummaryOut | None
    baseline_run: TestRunSummaryOut | None
    overall_pass_rate: float
    p50_latency_ms: float
    p95_latency_ms: float
    regressions_count: int
    flaky_scenarios_count: int
    mock_runs_count: int
    live_runs_count: int
    pass_rate_trend: list[dict[str, Any]]
    category_breakdown: list[dict[str, Any]]
    failure_type_counts: list[dict[str, Any]]
    flaky_tests: list[dict[str, Any]]
    recent_runs: list[TestRunSummaryOut]


class HealthResponse(BaseModel):
    status: str
    app: str
    version: str
    database: str
    elevenlabs_configured: bool
    elevenlabs_agent_id_set: bool
    available_mock_profiles: list[dict[str, str]]
