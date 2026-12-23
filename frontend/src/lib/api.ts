import type {
  CompareResponse,
  HealthResponse,
  OverviewMetrics,
  ProviderType,
  Scenario,
  Suite,
  TestRunDetail,
  TestRunSummary,
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") {
        message = data.detail;
      } else if (Array.isArray(data?.detail?.errors)) {
        message = data.detail.errors.join(" · ");
      }
    } catch {
      // Keep default message
    }
    throw new Error(message);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export const api = {
  health: () => apiFetch<HealthResponse>("/api/health"),
  overview: () => apiFetch<OverviewMetrics>("/api/metrics/overview"),
  suites: () => apiFetch<Suite[]>("/api/suites"),
  scenarios: (params?: { suite_id?: string; category?: string; language?: string }) => {
    const sp = new URLSearchParams();
    if (params?.suite_id) sp.set("suite_id", params.suite_id);
    if (params?.category) sp.set("category", params.category);
    if (params?.language) sp.set("language", params.language);
    const qs = sp.toString();
    return apiFetch<Scenario[]>(`/api/scenarios${qs ? `?${qs}` : ""}`);
  },
  validateScenario: (payload: { suite_id: string; format: "yaml" | "json"; content: string }) =>
    apiFetch<{ valid: boolean; scenario: Scenario["definition"] | null; errors: string[] }>(
      "/api/scenarios/validate",
      { method: "POST", body: JSON.stringify(payload) }
    ),
  upsertScenario: (payload: { suite_id: string; format: "yaml" | "json"; content: string }) =>
    apiFetch<Scenario>("/api/scenarios", { method: "POST", body: JSON.stringify(payload) }),
  deleteScenario: (id: string) => apiFetch<void>(`/api/scenarios/${id}`, { method: "DELETE" }),
  runs: () => apiFetch<TestRunSummary[]>("/api/runs"),
  runDetail: (id: string) => apiFetch<TestRunDetail>(`/api/runs/${id}`),
  startRun: (payload: {
    suite_id: string;
    provider: ProviderType;
    agent_profile: string;
    label?: string;
    baseline_run_id?: string | null;
    sync?: boolean;
  }) => apiFetch<TestRunSummary>("/api/runs", { method: "POST", body: JSON.stringify(payload) }),
  compare: (baselineId: string, candidateId: string) =>
    apiFetch<CompareResponse>(
      `/api/compare?baseline_id=${encodeURIComponent(baselineId)}&candidate_id=${encodeURIComponent(candidateId)}`
    ),
  exportRunUrl: (runId: string) => `${API_BASE}/api/runs/${runId}/export`,
};
