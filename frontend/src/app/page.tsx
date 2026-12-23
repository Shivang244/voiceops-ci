"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Clock,
  GitCompareArrows,
  Play,
  RefreshCw,
  TrendingDown,
} from "lucide-react";
import {
  CategoryBreakdownChart,
  LatencyTrendChart,
  PassRateTrendChart,
} from "@/components/charts/overview-charts";
import { ProviderBadge } from "@/components/status-badge";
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
import type { OverviewMetrics } from "@/lib/types";
import { formatMs, formatPct, formatRelativeTime, humanizeLabel } from "@/lib/utils";

export default function OverviewPage() {
  const [data, setData] = useState<OverviewMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    setLoading(true);
    setError(null);
    api
      .overview()
      .then(setData)
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <Skeleton className="h-8 w-56" />
          <Skeleton className="h-9 w-36" />
        </div>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-28 rounded-xl" />
          ))}
        </div>
        <div className="grid gap-4 lg:grid-cols-2">
          <Skeleton className="h-72 rounded-xl" />
          <Skeleton className="h-72 rounded-xl" />
        </div>
      </div>
    );
  }

  if (error || !data) {
    return (
      <Card className="border-rose-500/30">
        <CardContent className="flex flex-col items-start gap-3 py-8">
          <div className="flex items-center gap-2 text-rose-600 dark:text-rose-400">
            <AlertTriangle className="h-5 w-5" />
            <h2 className="text-base font-semibold">Could not load VoiceOps CI metrics</h2>
          </div>
          <p className="text-sm text-muted-foreground">
            {error || "Backend API did not return overview metrics."}
          </p>
          <Button variant="outline" size="sm" onClick={load}>
            <RefreshCw className="h-3.5 w-3.5" />
            Retry
          </Button>
        </CardContent>
      </Card>
    );
  }

  const latest = data.latest_run;
  const baseline = data.baseline_run;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-semibold tracking-tight">Voice Agent Evaluation Overview</h1>
            {latest && <ProviderBadge provider={latest.provider} />}
          </div>
          <p className="mt-1 text-sm text-muted-foreground">
            Pre-deployment reliability gates for order support, tool calls, guardrails, Hindi/EN,
            barge-ins, and latency SLAs.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {baseline && latest && baseline.id !== latest.id && (
            <Link href={`/compare?baseline=${baseline.id}&candidate=${latest.id}`}>
              <Button variant="outline" size="sm">
                <GitCompareArrows className="h-3.5 w-3.5" />
                Compare latest
              </Button>
            </Link>
          )}
          <Link href="/suites">
            <Button size="sm">
              <Play className="h-3.5 w-3.5" />
              Run suite
            </Button>
          </Link>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center justify-between">
              Latest Pass Rate
              <CheckCircle2 className="h-4 w-4 text-emerald-500" />
            </CardDescription>
            <CardTitle className="text-3xl font-semibold tabular-nums">
              {formatPct(data.overall_pass_rate)}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            {latest
              ? `${latest.passed_scenarios}/${latest.total_scenarios} scenarios passed · ${latest.label}`
              : "No runs executed yet"}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center justify-between">
              Active Regressions
              <TrendingDown className="h-4 w-4 text-rose-500" />
            </CardDescription>
            <CardTitle className="text-3xl font-semibold tabular-nums text-rose-600 dark:text-rose-400">
              {data.regressions_count}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            {baseline && latest && baseline.id !== latest.id
              ? `vs ${baseline.label}`
              : "Run two builds to detect regressions"}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center justify-between">
              Latency (P50 / P95)
              <Clock className="h-4 w-4 text-sky-500" />
            </CardDescription>
            <CardTitle className="text-2xl font-semibold tabular-nums">
              {Math.round(data.p50_latency_ms)} / {Math.round(data.p95_latency_ms)} ms
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            {latest
              ? `Avg first audio: ${formatMs(latest.avg_first_audio_ms)}`
              : "Measured per completed turn"}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center justify-between">
              Flaky Tests
              <AlertTriangle className="h-4 w-4 text-amber-500" />
            </CardDescription>
            <CardTitle className="text-3xl font-semibold tabular-nums text-amber-600 dark:text-amber-400">
              {data.flaky_scenarios_count}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            {data.total_runs} runs ({data.mock_runs_count} mock · {data.live_runs_count} live)
          </CardContent>
        </Card>
      </div>

      {/* Primary Charts */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Pass Rate Across Runs</CardTitle>
            <CardDescription>
              Historical reliability percentage computed from persisted SQLite test runs.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <PassRateTrendChart data={data.pass_rate_trend} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Latest Run by Category</CardTitle>
            <CardDescription>
              {latest
                ? `${latest.label} — pass vs fail counts across test categories`
                : "Execute a test suite to populate category metrics"}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <CategoryBreakdownChart data={data.category_breakdown} />
          </CardContent>
        </Card>
      </div>

      {/* Secondary Row: Latency + Failures + Flaky */}
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>P50 / P95 End-to-End Latency Trend</CardTitle>
            <CardDescription>
              Total response latency percentiles across completed runs.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <LatencyTrendChart data={data.pass_rate_trend} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Failure Breakdown</CardTitle>
            <CardDescription>Root causes detected in the latest run.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {data.failure_type_counts.length === 0 ? (
              <div className="rounded-lg border border-dashed border-border p-4 text-center text-xs text-muted-foreground">
                No failures in latest run.
              </div>
            ) : (
              data.failure_type_counts.map((item) => (
                <div key={item.failure_type} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-medium text-foreground">
                      {humanizeLabel(item.failure_type)}
                    </span>
                    <Badge variant="fail">{item.count}</Badge>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-secondary">
                    <div
                      className="h-full rounded-full bg-rose-500"
                      style={{
                        width: `${Math.min(
                          100,
                          (item.count /
                            Math.max(...data.failure_type_counts.map((x) => x.count), 1)) *
                            100
                        )}%`,
                      }}
                    />
                  </div>
                </div>
              ))
            )}

            {data.flaky_tests.length > 0 && (
              <div className="border-t border-border pt-3">
                <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                  Flaky Test Radar
                </p>
                {data.flaky_tests.map((ft) => (
                  <Link
                    key={ft.scenario_id}
                    href={`/runs/${ft.run_id}?scenario=${ft.scenario_id}`}
                    className="block rounded-lg border border-amber-500/25 bg-amber-500/5 p-2.5 text-xs transition-colors hover:bg-amber-500/10"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium">{ft.scenario_name}</span>
                      <Badge variant="warn">
                        {ft.attempts_passed}/{ft.attempts_total}
                      </Badge>
                    </div>
                    <p className="mt-1 text-[11px] text-muted-foreground">
                      {ft.flake_rate.toFixed(0)}% failure rate across repeats
                    </p>
                  </Link>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Recent Runs Table */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0">
          <div>
            <CardTitle>Recent Test Runs</CardTitle>
            <CardDescription>Click any run to inspect transcripts, tool calls, and rationale.</CardDescription>
          </div>
          <Link href="/suites">
            <Button variant="ghost" size="sm">
              New run
              <ArrowRight className="h-3.5 w-3.5" />
            </Button>
          </Link>
        </CardHeader>
        <CardContent>
          {data.recent_runs.length === 0 ? (
            <div className="rounded-lg border border-dashed border-border p-8 text-center text-sm text-muted-foreground">
              No runs recorded yet. Open Test Suites to trigger your first evaluation.
            </div>
          ) : (
            <div
              tabIndex={0}
              role="region"
              aria-label="Recent test runs table"
              className="table-wrapper"
            >
              <table className="w-full min-w-[680px] border-collapse text-sm">
                <thead>
                  <tr className="border-b border-border text-left text-xs font-medium text-muted-foreground">
                    <th className="py-2.5 pr-4">Run</th>
                    <th className="py-2.5 px-3">Provider</th>
                    <th className="py-2.5 px-3">Pass Rate</th>
                    <th className="py-2.5 px-3">Results</th>
                    <th className="py-2.5 px-3">P50 / P95</th>
                    <th className="py-2.5 px-3">When</th>
                    <th className="py-2.5 pl-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/70">
                  {data.recent_runs.map((run) => (
                    <tr key={run.id} className="transition-colors hover:bg-secondary/40">
                      <td className="py-3 pr-4">
                        <Link
                          href={`/runs/${run.id}`}
                          className="font-medium text-foreground hover:underline"
                        >
                          {run.label}
                        </Link>
                        <div className="font-mono text-[11px] text-muted-foreground">
                          {run.id} · {run.agent_profile}
                        </div>
                      </td>
                      <td className="py-3 px-3">
                        <ProviderBadge provider={run.provider} />
                      </td>
                      <td className="py-3 px-3 tabular-nums font-medium">
                        {formatPct(run.pass_rate)}
                      </td>
                      <td className="py-3 px-3">
                        <div className="flex items-center gap-1.5 text-xs tabular-nums">
                          <span className="text-emerald-600 dark:text-emerald-400">
                            {run.passed_scenarios} pass
                          </span>
                          <span className="text-muted-foreground">·</span>
                          <span className="text-rose-600 dark:text-rose-400">
                            {run.failed_scenarios} fail
                          </span>
                          {run.flaky_scenarios > 0 && (
                            <>
                              <span className="text-muted-foreground">·</span>
                              <span className="text-amber-600 dark:text-amber-400">
                                {run.flaky_scenarios} flaky
                              </span>
                            </>
                          )}
                        </div>
                      </td>
                      <td className="py-3 px-3 font-mono text-xs tabular-nums text-muted-foreground">
                        {Math.round(run.p50_latency_ms)} / {Math.round(run.p95_latency_ms)} ms
                      </td>
                      <td className="py-3 px-3 text-xs text-muted-foreground">
                        {formatRelativeTime(run.started_at)}
                      </td>
                      <td className="py-3 pl-3 text-right">
                        <Link href={`/runs/${run.id}`}>
                          <Button variant="outline" size="sm">
                            Inspect
                          </Button>
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
