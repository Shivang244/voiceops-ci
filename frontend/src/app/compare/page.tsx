"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { ArrowRight, GitCompareArrows } from "lucide-react";
import {
  CategoryBadge,
  ComparisonBadge,
  PassFailBadge,
  ProviderBadge,
} from "@/components/status-badge";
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
import type { CompareResponse, TestRunSummary } from "@/lib/types";
import { formatMs, formatPct, humanizeLabel } from "@/lib/utils";

function CompareContent() {
  const searchParams = useSearchParams();
  const [runs, setRuns] = useState<TestRunSummary[]>([]);
  const [baselineId, setBaselineId] = useState("");
  const [candidateId, setCandidateId] = useState("");
  const [comparison, setComparison] = useState<CompareResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .runs()
      .then((list) => {
        const completed = list.filter((r) => r.status === "completed");
        setRuns(completed);
        const qb = searchParams.get("baseline");
        const qc = searchParams.get("candidate");
        const defaultBase =
          qb ||
          completed.find((r) => r.agent_profile === "baseline_v1_0")?.id ||
          completed[completed.length - 1]?.id ||
          "";
        const defaultCand =
          qc ||
          completed.find((r) => r.id !== defaultBase)?.id ||
          completed[0]?.id ||
          "";
        setBaselineId(defaultBase);
        setCandidateId(defaultCand);
      })
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  }, [searchParams]);

  useEffect(() => {
    if (!baselineId || !candidateId) return;
    setError(null);
    api
      .compare(baselineId, candidateId)
      .then(setComparison)
      .catch((err: Error) => setError(err.message));
  }, [baselineId, candidateId]);

  if (loading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-56" />
        <Skeleton className="h-32 rounded-xl" />
        <Skeleton className="h-80 rounded-xl" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight">
          <GitCompareArrows className="h-6 w-6" />
          Compare Runs
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Diff a baseline run against a candidate build to catch regressions, improvements, and
          latency drift before shipping.
        </p>
      </div>

      {/* Selector Card */}
      <Card>
        <CardContent className="grid gap-4 pt-5 md:grid-cols-[1fr_auto_1fr] md:items-end">
          <div className="space-y-1.5">
            <label htmlFor="baseline-select" className="text-xs font-medium text-muted-foreground">
              Baseline Run
            </label>
            <select
              id="baseline-select"
              value={baselineId}
              onChange={(e) => setBaselineId(e.target.value)}
              className="h-9 w-full rounded-lg border border-input bg-card px-3 text-xs"
            >
              {runs.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.label} ({formatPct(r.pass_rate)} · {r.provider})
                </option>
              ))}
            </select>
          </div>
          <div className="hidden pb-2 text-muted-foreground md:block">
            <ArrowRight className="h-4 w-4" />
          </div>
          <div className="space-y-1.5">
            <label htmlFor="candidate-select" className="text-xs font-medium text-muted-foreground">
              Candidate Run
            </label>
            <select
              id="candidate-select"
              value={candidateId}
              onChange={(e) => setCandidateId(e.target.value)}
              className="h-9 w-full rounded-lg border border-input bg-card px-3 text-xs"
            >
              {runs.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.label} ({formatPct(r.pass_rate)} · {r.provider})
                </option>
              ))}
            </select>
          </div>
        </CardContent>
      </Card>

      {error && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      {comparison && (
        <>
          {/* Delta KPIs */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card className="p-4">
              <p className="text-xs text-muted-foreground">Pass Rate Delta</p>
              <p
                className={`mt-1 text-2xl font-semibold tabular-nums ${
                  comparison.pass_rate_delta < 0
                    ? "text-rose-600 dark:text-rose-400"
                    : comparison.pass_rate_delta > 0
                      ? "text-emerald-600 dark:text-emerald-400"
                      : ""
                }`}
              >
                {comparison.pass_rate_delta > 0 ? "+" : ""}
                {comparison.pass_rate_delta.toFixed(1)}%
              </p>
              <p className="mt-1 text-[11px] text-muted-foreground">
                {formatPct(comparison.baseline.pass_rate)} →{" "}
                {formatPct(comparison.candidate.pass_rate)}
              </p>
            </Card>
            <Card className="p-4">
              <p className="text-xs text-muted-foreground">Regressions</p>
              <p className="mt-1 text-2xl font-semibold tabular-nums text-rose-600 dark:text-rose-400">
                {comparison.regressions_count}
              </p>
              <p className="mt-1 text-[11px] text-muted-foreground">Passed baseline, failed candidate</p>
            </Card>
            <Card className="p-4">
              <p className="text-xs text-muted-foreground">Improvements</p>
              <p className="mt-1 text-2xl font-semibold tabular-nums text-emerald-600 dark:text-emerald-400">
                {comparison.improvements_count}
              </p>
              <p className="mt-1 text-[11px] text-muted-foreground">Failed baseline, passed candidate</p>
            </Card>
            <Card className="p-4">
              <p className="text-xs text-muted-foreground">P95 Latency Delta</p>
              <p
                className={`mt-1 text-2xl font-semibold tabular-nums ${
                  comparison.p95_latency_delta_ms > 100
                    ? "text-rose-600 dark:text-rose-400"
                    : comparison.p95_latency_delta_ms < -50
                      ? "text-emerald-600 dark:text-emerald-400"
                      : ""
                }`}
              >
                {comparison.p95_latency_delta_ms > 0 ? "+" : ""}
                {Math.round(comparison.p95_latency_delta_ms)} ms
              </p>
              <p className="mt-1 text-[11px] text-muted-foreground">
                {formatMs(comparison.baseline.p95_latency_ms)} →{" "}
                {formatMs(comparison.candidate.p95_latency_ms)}
              </p>
            </Card>
          </div>

          {/* Diff Table */}
          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle>Scenario-by-Scenario Diff</CardTitle>
                  <CardDescription>
                    {comparison.unchanged_pass_count} stable passes ·{" "}
                    {comparison.unchanged_fail_count} unchanged{" "}
                    {comparison.unchanged_fail_count === 1 ? "fail" : "fails"}
                  </CardDescription>
                </div>
                <div className="flex items-center gap-2">
                  <ProviderBadge provider={comparison.baseline.provider} />
                  <ArrowRight className="h-3.5 w-3.5 text-muted-foreground" />
                  <ProviderBadge provider={comparison.candidate.provider} />
                </div>
              </div>
            </CardHeader>
            <CardContent>
              <div
                tabIndex={0}
                role="region"
                aria-label="Baseline versus candidate comparison table"
                className="table-wrapper"
              >
                <table className="w-full min-w-[760px] border-collapse text-sm">
                  <thead>
                    <tr className="border-b border-border text-left text-xs font-medium text-muted-foreground">
                      <th className="py-2.5 pr-4">Scenario</th>
                      <th className="py-2.5 px-3">Status</th>
                      <th className="py-2.5 px-3">Baseline</th>
                      <th className="py-2.5 px-3">Candidate</th>
                      <th className="py-2.5 px-3">Latency Δ</th>
                      <th className="py-2.5 px-3">Candidate Rationale</th>
                      <th className="py-2.5 pl-3 text-right">Inspect</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border/70">
                    {comparison.rows.map((row) => (
                      <tr
                        key={row.scenario_id}
                        className={`transition-colors hover:bg-secondary/40 ${
                          row.status === "regression" ? "bg-rose-500/[0.03]" : ""
                        }`}
                      >
                        <td className="py-3 pr-4">
                          <div className="font-medium text-foreground">{row.scenario_name}</div>
                          <div className="mt-1 flex items-center gap-1.5">
                            <CategoryBadge category={row.category} />
                            <Badge variant="outline" className="font-mono text-[10px] uppercase">
                              {row.language}
                            </Badge>
                          </div>
                        </td>
                        <td className="py-3 px-3">
                          <ComparisonBadge status={row.status} />
                        </td>
                        <td className="py-3 px-3">
                          {row.baseline_passed !== null ? (
                            <PassFailBadge
                              passed={row.baseline_passed}
                              isFlaky={row.baseline_is_flaky}
                            />
                          ) : (
                            "—"
                          )}
                        </td>
                        <td className="py-3 px-3">
                          {row.candidate_passed !== null ? (
                            <PassFailBadge
                              passed={row.candidate_passed}
                              isFlaky={row.candidate_is_flaky}
                            />
                          ) : (
                            "—"
                          )}
                        </td>
                        <td className="py-3 px-3 font-mono text-xs tabular-nums">
                          {row.latency_delta_ms !== null ? (
                            <span
                              className={
                                row.latency_delta_ms > 200
                                  ? "font-semibold text-rose-600 dark:text-rose-400"
                                  : row.latency_delta_ms < -100
                                    ? "text-emerald-600 dark:text-emerald-400"
                                    : "text-muted-foreground"
                              }
                            >
                              {row.latency_delta_ms > 0 ? "+" : ""}
                              {Math.round(row.latency_delta_ms)} ms
                            </span>
                          ) : (
                            "—"
                          )}
                        </td>
                        <td className="max-w-xs py-3 px-3 text-xs text-muted-foreground">
                          {row.candidate_failure_type ? (
                            <div>
                              <span className="font-mono text-[11px] font-medium text-rose-600 dark:text-rose-400">
                                {humanizeLabel(row.candidate_failure_type)}
                              </span>
                            </div>
                          ) : (
                            "Passed all checks"
                          )}
                        </td>
                        <td className="py-3 pl-3 text-right">
                          <Link
                            href={`/runs/${comparison.candidate.id}?scenario=${row.scenario_id}`}
                          >
                            <Button variant="outline" size="sm">
                              Trace
                            </Button>
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}

export default function ComparePage() {
  return (
    <Suspense fallback={<Skeleton className="h-96 rounded-xl" />}>
      <CompareContent />
    </Suspense>
  );
}
