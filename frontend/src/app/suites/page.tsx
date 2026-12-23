"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  FlaskConical,
  Loader2,
  Play,
  Radio,
  Wrench,
} from "lucide-react";
import { CategoryBadge, ProviderBadge } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import type { HealthResponse, ProviderType, Scenario, Suite, TestRunSummary } from "@/lib/types";

export default function SuitesPage() {
  const router = useRouter();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [suites, setSuites] = useState<Suite[]>([]);
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [runs, setRuns] = useState<TestRunSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [provider, setProvider] = useState<ProviderType>("mock");
  const [profile, setProfile] = useState("candidate_v1_1");
  const [label, setLabel] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [languageFilter, setLanguageFilter] = useState("all");
  const [running, setRunning] = useState(false);

  useEffect(() => {
    Promise.all([api.health(), api.suites(), api.scenarios(), api.runs()])
      .then(([h, s, sc, r]) => {
        setHealth(h);
        setSuites(s);
        setScenarios(sc);
        setRuns(r);
      })
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  const filteredScenarios = useMemo(() => {
    return scenarios.filter((sc) => {
      if (categoryFilter !== "all" && sc.category !== categoryFilter) return false;
      if (languageFilter !== "all" && sc.language !== languageFilter) return false;
      return true;
    });
  }, [scenarios, categoryFilter, languageFilter]);

  const categories = useMemo(
    () => ["all", ...Array.from(new Set(scenarios.map((s) => s.category))).sort()],
    [scenarios]
  );

  const handleRunSuite = async () => {
    if (!suites[0]) return;
    setRunning(true);
    setError(null);
    try {
      const baseline = runs.find((r) => r.agent_profile === "baseline_v1_0") || runs[0] || null;
      const run = await api.startRun({
        suite_id: suites[0].id,
        provider,
        agent_profile: profile,
        label: label.trim() || undefined,
        baseline_run_id: baseline?.id ?? null,
        sync: true,
      });
      router.push(`/runs/${run.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start test run.");
      setRunning(false);
    }
  };

  if (loading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-44 rounded-xl" />
        <Skeleton className="h-96 rounded-xl" />
      </div>
    );
  }

  const suite = suites[0];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Test Suites & Runner</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {suite?.description || "Execute automated voice-agent reliability scenarios."}
          </p>
        </div>
        <Link href="/scenarios">
          <Button variant="outline" size="sm">
            Edit YAML / JSON
          </Button>
        </Link>
      </div>

      {error && (
        <div className="flex items-start gap-2 rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-sm text-rose-700 dark:text-rose-300">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Runner Control Card */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-base">{suite?.name || "Default Suite"}</CardTitle>
              <CardDescription className="mt-1">
                {suite?.scenario_count ?? scenarios.length} active scenarios · domain:{" "}
                <span className="font-mono">{suite?.domain}</span> · v{suite?.version}
              </CardDescription>
            </div>
            <ProviderBadge provider={provider} />
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-4 md:grid-cols-3">
            {/* Provider Selector */}
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">Provider</label>
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => setProvider("mock")}
                  className={`flex items-center justify-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-medium transition-colors ${
                    provider === "mock"
                      ? "border-foreground bg-secondary text-foreground"
                      : "border-border text-muted-foreground hover:bg-secondary/50"
                  }`}
                >
                  <FlaskConical className="h-3.5 w-3.5" />
                  Mock
                </button>
                <button
                  type="button"
                  disabled={!health?.elevenlabs_configured}
                  onClick={() => setProvider("live_elevenlabs")}
                  title={
                    health?.elevenlabs_configured
                      ? "Run against live ElevenLabs Agent Testing API"
                      : "Set ELEVENLABS_API_KEY and ELEVENLABS_AGENT_ID to enable"
                  }
                  className={`flex items-center justify-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${
                    provider === "live_elevenlabs"
                      ? "border-violet-500 bg-violet-500/10 text-violet-700 dark:text-violet-300"
                      : "border-border text-muted-foreground hover:bg-secondary/50"
                  }`}
                >
                  <Radio className="h-3.5 w-3.5" />
                  Live 11Labs
                </button>
              </div>
              {!health?.elevenlabs_configured && (
                <p className="text-[11px] text-muted-foreground">
                  Set <code>ELEVENLABS_API_KEY</code> & <code>ELEVENLABS_AGENT_ID</code> for live runs.
                </p>
              )}
            </div>

            {/* Mock Profile Selector */}
            <div className="space-y-1.5">
              <label htmlFor="agent-profile" className="text-xs font-medium text-muted-foreground">
                Agent Build Profile
              </label>
              <select
                id="agent-profile"
                value={profile}
                disabled={provider !== "mock"}
                onChange={(e) => setProfile(e.target.value)}
                className="h-9 w-full rounded-lg border border-input bg-card px-3 text-xs text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
              >
                {(health?.available_mock_profiles ?? []).map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
              <p className="text-[11px] text-muted-foreground">
                {health?.available_mock_profiles.find((p) => p.id === profile)?.description}
              </p>
            </div>

            {/* Run Label */}
            <div className="space-y-1.5">
              <label htmlFor="run-label" className="text-xs font-medium text-muted-foreground">
                Run Label (optional)
              </label>
              <input
                id="run-label"
                type="text"
                value={label}
                onChange={(e) => setLabel(e.target.value)}
                placeholder="e.g. PR #43 · Prompt fix"
                className="h-9 w-full rounded-lg border border-input bg-card px-3 text-xs text-foreground placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              />
              <Button
                onClick={handleRunSuite}
                disabled={running}
                className="w-full"
                data-testid="run-suite-button"
              >
                {running ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Running {suite?.scenario_count} scenarios…
                  </>
                ) : (
                  <>
                    <Play className="h-4 w-4" />
                    Run suite
                  </>
                )}
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Scenario Catalog */}
      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle>Scenarios ({filteredScenarios.length})</CardTitle>
            <CardDescription>
              Filter by test category or language (English &amp; Hindi).
            </CardDescription>
          </div>
          <div className="flex flex-wrap gap-2">
            <select
              aria-label="Filter by category"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="h-8 rounded-md border border-input bg-card px-2.5 text-xs"
            >
              {categories.map((cat) => (
                <option key={cat} value={cat}>
                  {cat === "all" ? "All categories" : cat.replaceAll("_", " ")}
                </option>
              ))}
            </select>
            <select
              aria-label="Filter by language"
              value={languageFilter}
              onChange={(e) => setLanguageFilter(e.target.value)}
              className="h-8 rounded-md border border-input bg-card px-2.5 text-xs"
            >
              <option value="all">All languages</option>
              <option value="en">English (en)</option>
              <option value="hi">Hindi (hi)</option>
            </select>
          </div>
        </CardHeader>
        <CardContent>
          <div
            tabIndex={0}
            role="region"
            aria-label="Scenario catalog table"
            className="table-wrapper"
          >
            <table className="w-full min-w-[720px] border-collapse text-sm">
              <thead>
                <tr className="border-b border-border text-left text-xs font-medium text-muted-foreground">
                  <th className="py-2.5 pr-4">Scenario</th>
                  <th className="py-2.5 px-3">Category</th>
                  <th className="py-2.5 px-3">Lang</th>
                  <th className="py-2.5 px-3">Expected Tools</th>
                  <th className="py-2.5 px-3">Repeats</th>
                  <th className="py-2.5 pl-3">Severity</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/70">
                {filteredScenarios.map((sc) => (
                  <tr key={sc.id} className="align-top transition-colors hover:bg-secondary/35">
                    <td className="py-3 pr-4">
                      <div className="font-medium text-foreground">{sc.name}</div>
                      <div className="mt-0.5 text-xs text-muted-foreground">{sc.description}</div>
                      <div className="mt-1 font-mono text-[11px] text-muted-foreground">
                        {sc.id}
                      </div>
                    </td>
                    <td className="py-3 px-3">
                      <CategoryBadge category={sc.category} />
                    </td>
                    <td className="py-3 px-3">
                      <Badge variant="outline" className="font-mono uppercase">
                        {sc.language}
                      </Badge>
                    </td>
                    <td className="py-3 px-3">
                      {sc.definition.expectations.expected_tools.length === 0 ? (
                        <span className="text-xs text-muted-foreground">None</span>
                      ) : (
                        <div className="flex flex-col gap-1">
                          {sc.definition.expectations.expected_tools.map((t) => (
                            <span
                              key={t.name}
                              className="inline-flex items-center gap-1 font-mono text-[11px] text-foreground"
                            >
                              <Wrench className="h-3 w-3 text-muted-foreground" />
                              {t.name}
                            </span>
                          ))}
                        </div>
                      )}
                    </td>
                    <td className="py-3 px-3 font-mono text-xs tabular-nums">
                      {sc.definition.repeat_count}×
                    </td>
                    <td className="py-3 pl-3">
                      <Badge
                        variant={
                          sc.severity === "critical"
                            ? "fail"
                            : sc.severity === "high"
                              ? "warn"
                              : "secondary"
                        }
                      >
                        {sc.severity}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
