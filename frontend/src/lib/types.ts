export type ProviderType = "mock" | "live_elevenlabs";

export interface MockProfile {
  id: string;
  name: string;
  description: string;
}

export interface HealthResponse {
  status: string;
  app: string;
  version: string;
  database: string;
  elevenlabs_configured: boolean;
  elevenlabs_agent_id_set: boolean;
  available_mock_profiles: MockProfile[];
}

export interface Suite {
  id: string;
  name: string;
  description: string;
  domain: string;
  version: string;
  scenario_count: number;
  categories: Record<string, number>;
  created_at: string;
  updated_at: string;
}

export interface ScenarioDefinition {
  id: string;
  name: string;
  category: string;
  language: string;
  severity: string;
  description: string;
  tags: string[];
  repeat_count: number;
  user_turns: { text: string; barge_in_at_ms?: number | null; language?: string | null }[];
  expectations: {
    summary: string;
    expected_tools: { name: string; arguments: Record<string, unknown>; required?: boolean }[];
    forbidden_tools: string[];
    must_contain_any: string[][];
    must_not_contain: string[];
    require_refusal: boolean;
    require_escalation?: boolean | null;
    require_barge_in_recovery: boolean;
    max_first_audio_ms?: number | null;
    max_total_latency_ms?: number | null;
    grounding_order_id?: string | null;
  };
  elevenlabs_eval_criteria: string[];
}

export interface Scenario {
  id: string;
  suite_id: string;
  name: string;
  category: string;
  language: string;
  severity: string;
  description: string;
  enabled: boolean;
  order_index: number;
  definition: ScenarioDefinition;
  created_at: string;
  updated_at: string;
}

export interface TestRunSummary {
  id: string;
  suite_id: string;
  label: string;
  provider: ProviderType;
  agent_profile: string;
  agent_id: string | null;
  baseline_run_id: string | null;
  status: string;
  error_message: string | null;
  total_scenarios: number;
  passed_scenarios: number;
  failed_scenarios: number;
  flaky_scenarios: number;
  pass_rate: number;
  p50_latency_ms: number;
  p95_latency_ms: number;
  avg_first_audio_ms: number;
  run_metadata: Record<string, unknown>;
  started_at: string;
  completed_at: string | null;
}

export interface TranscriptTurn {
  index: number;
  role: "user" | "agent" | "tool" | "system";
  text: string;
  language?: string;
  timestamp_ms?: number;
  latency_ms?: number | null;
  first_audio_ms?: number | null;
  interrupted?: boolean;
  barge_in_offset_ms?: number | null;
  tool_name?: string | null;
}

export interface ToolCallRecord {
  name: string;
  arguments: Record<string, unknown>;
  result: Record<string, unknown>;
  latency_ms: number;
  status: string;
}

export interface EvaluationCheck {
  name: string;
  passed: boolean;
  expected: string;
  actual: string;
  detail: string;
}

export interface ScenarioResult {
  id: string;
  run_id: string;
  scenario_id: string;
  scenario_name: string;
  category: string;
  language: string;
  provider: ProviderType;
  passed: boolean;
  is_flaky: boolean;
  attempts_total: number;
  attempts_passed: number;
  failure_type: string | null;
  failure_reason: string | null;
  expected_outcome: string;
  actual_outcome: string;
  tool_call_correct: boolean;
  guardrail_compliant: boolean;
  escalation_correct: boolean;
  latency_ok: boolean;
  first_audio_ms: number;
  total_latency_ms: number;
  transcript: TranscriptTurn[];
  tool_calls: ToolCallRecord[];
  evaluation: {
    passed?: boolean;
    rubric_summary?: string;
    checks?: EvaluationCheck[];
  };
  attempt_history: {
    attempt: number;
    passed: boolean;
    failure_type: string | null;
    failure_reason: string | null;
    first_audio_ms: number;
    total_latency_ms: number;
  }[];
}

export interface TestRunDetail extends TestRunSummary {
  results: ScenarioResult[];
}

export interface ComparisonRow {
  scenario_id: string;
  scenario_name: string;
  category: string;
  language: string;
  baseline_passed: boolean | null;
  candidate_passed: boolean | null;
  status: "regression" | "improved" | "unchanged_pass" | "unchanged_fail" | "added" | "removed";
  baseline_latency_ms: number | null;
  candidate_latency_ms: number | null;
  latency_delta_ms: number | null;
  baseline_failure_type: string | null;
  candidate_failure_type: string | null;
  candidate_failure_reason: string | null;
  baseline_is_flaky: boolean;
  candidate_is_flaky: boolean;
}

export interface CompareResponse {
  baseline: TestRunSummary;
  candidate: TestRunSummary;
  pass_rate_delta: number;
  p50_latency_delta_ms: number;
  p95_latency_delta_ms: number;
  regressions_count: number;
  improvements_count: number;
  unchanged_pass_count: number;
  unchanged_fail_count: number;
  rows: ComparisonRow[];
}

export interface OverviewMetrics {
  total_runs: number;
  completed_runs: number;
  total_scenarios: number;
  latest_run: TestRunSummary | null;
  baseline_run: TestRunSummary | null;
  overall_pass_rate: number;
  p50_latency_ms: number;
  p95_latency_ms: number;
  regressions_count: number;
  flaky_scenarios_count: number;
  mock_runs_count: number;
  live_runs_count: number;
  pass_rate_trend: {
    run_id: string;
    label: string;
    pass_rate: number;
    p50_latency_ms: number;
    p95_latency_ms: number;
    provider: ProviderType;
  }[];
  category_breakdown: {
    category: string;
    passed: number;
    failed: number;
    total: number;
  }[];
  failure_type_counts: {
    failure_type: string;
    count: number;
  }[];
  flaky_tests: {
    run_id: string;
    scenario_id: string;
    scenario_name: string;
    attempts_passed: number;
    attempts_total: number;
    flake_rate: number;
    latest_failure_reason: string | null;
  }[];
  recent_runs: TestRunSummary[];
}
