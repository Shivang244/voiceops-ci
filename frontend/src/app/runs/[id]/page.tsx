"use client";

import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  Bot,
  CheckCircle2,
  Clock,
  Download,
  GitCompareArrows,
  ShieldCheck,
  User,
  Wrench,
  XCircle,
  Zap,
} from "lucide-react";
import { CategoryBadge, PassFailBadge, ProviderBadge } from "@/components/status-badge";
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
import type { ScenarioResult, TestRunDetail } from "@/lib/types";
import { formatMs, formatPct, humanizeLabel } from "@/lib/utils";

export default function RunDetailPage() {
  const params = useParams<{ id: string }>();
  const searchParams = useSearchParams();
  const [run, setRun] = useState<TestRunDetail | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [filter, setFilter] = useState<"all" | "failed" | "passed">("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!params?.id) return;
    setLoading(true);
    api
      .runDetail(params.id)
      .then((detail) => {
        setRun(detail);
        const queryScenario = searchParams.get("scenario");
        const fromQuery = detail.results.find((r) => r.scenario_id === queryScenario);
        const firstFail = detail.results.find((r) => !r.passed);
        setSelectedId((fromQuery || firstFail || detail.results[0])?.scenario_id ?? null);
      })
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  }, [params?.id, searchParams]);

  if (loading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-64" />
        <div className="grid gap-4 lg:grid-cols-3">
          <Skeleton className="h-[520px] rounded-xl" />
          <Skeleton className="h-[520px] rounded-xl lg:col-span-2" />
        </div>
      </div>
    );
  }

  if (error || !run) {
    return (
      <Card className="border-rose-500/30">
        <CardContent className="space-y-3 py-8">
          <h2 className="text-base font-semibold text-rose-600">Run not found</h2>
          <p className="text-sm text-muted-foreground">{error || "Unable to load test run."}</p>
          <Link href="/">
            <Button variant="outline" size="sm">
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to overview
            </Button>
          </Link>
        </CardContent>
      </Card>
    );
  }

  const visibleResults = run.results.filter((r) => {
    if (filter === "failed") return !r.passed;
    if (filter === "passed") return r.passed;
    return true;
  });

  const selected: ScenarioResult | undefined =
    run.results.find((r) => r.scenario_id === selectedId) || visibleResults[0] || run.results[0];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <Link
            href="/"
            className="mb-2 inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
          >
            <ArrowLeft className="h-3 w-3" />
            Back to overview
          </Link>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-semibold tracking-tight">{run.label}</h1>
            <ProviderBadge provider={run.provider} />
          </div>
          <p className="mt-1 font-mono text-xs text-muted-foreground">
            {run.id} · profile: {run.agent_profile} · status: {run.status}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {run.baseline_run_id && (
            <Link href={`/compare?baseline=${run.baseline_run_id}&candidate=${run.id}`}>
              <Button variant="outline" size="sm">
                <GitCompareArrows className="h-3.5 w-3.5" />
                Compare vs baseline
              </Button>
            </Link>
          )}
          <a href={api.exportRunUrl(run.id)} download>
            <Button size="sm">
              <Download className="h-3.5 w-3.5" />
              Export JSON
            </Button>
          </a>
        </div>
      </div>

      {/* Run Summary Strip */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <Card className="p-4">
          <p className="text-xs text-muted-foreground">Pass Rate</p>
          <p className="mt-1 text-2xl font-semibold tabular-nums">{formatPct(run.pass_rate)}</p>
        </Card>
        <Card className="p-4">
          <p className="text-xs text-muted-foreground">Passed / Failed</p>
          <p className="mt-1 text-2xl font-semibold tabular-nums">
            <span className="text-emerald-600 dark:text-emerald-400">{run.passed_scenarios}</span>
            <span className="mx-1 text-muted-foreground">/</span>
            <span className="text-rose-600 dark:text-rose-400">{run.failed_scenarios}</span>
          </p>
        </Card>
        <Card className="p-4">
          <p className="text-xs text-muted-foreground">Flaky</p>
          <p className="mt-1 text-2xl font-semibold tabular-nums text-amber-600 dark:text-amber-400">
            {run.flaky_scenarios}
          </p>
        </Card>
        <Card className="p-4">
          <p className="text-xs text-muted-foreground">P50 Latency</p>
          <p className="mt-1 text-2xl font-semibold tabular-nums">{formatMs(run.p50_latency_ms)}</p>
        </Card>
        <Card className="p-4">
          <p className="text-xs text-muted-foreground">P95 Latency</p>
          <p className="mt-1 text-2xl font-semibold tabular-nums">{formatMs(run.p95_latency_ms)}</p>
        </Card>
      </div>

      {/* Split Inspector */}
      <div className="grid gap-4 lg:grid-cols-12">
        {/* Scenario List */}
        <Card className="lg:col-span-4">
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between">
              <CardTitle>Scenarios ({run.results.length})</CardTitle>
              <div className="flex gap-1">
                {(["all", "failed", "passed"] as const).map((f) => (
                  <button
                    key={f}
                    type="button"
                    onClick={() => setFilter(f)}
                    className={`rounded-md px-2 py-1 text-[11px] font-medium capitalize transition-colors ${
                      filter === f
                        ? "bg-secondary text-foreground"
                        : "text-muted-foreground hover:bg-secondary/50"
                    }`}
                  >
                    {f}
                  </button>
                ))}
              </div>
            </div>
          </CardHeader>
          <CardContent className="space-y-1.5 max-h-[680px] overflow-y-auto">
            {visibleResults.map((res) => {
              const active = selected?.scenario_id === res.scenario_id;
              return (
                <button
                  key={res.id}
                  type="button"
                  onClick={() => setSelectedId(res.scenario_id)}
                  className={`w-full rounded-lg border p-3 text-left transition-colors ${
                    active
                      ? "border-foreground/30 bg-secondary shadow-sm"
                      : "border-transparent hover:bg-secondary/50"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-xs font-medium leading-snug text-foreground">
                      {res.scenario_name}
                    </span>
                    <PassFailBadge passed={res.passed} isFlaky={res.is_flaky} />
                  </div>
                  <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[11px] text-muted-foreground">
                    <CategoryBadge category={res.category} />
                    <span className="font-mono">{formatMs(res.total_latency_ms)}</span>
                    {res.attempts_total > 1 && (
                      <Badge variant="outline" className="text-[10px]">
                        {res.attempts_passed}/{res.attempts_total} passed
                      </Badge>
                    )}
                  </div>
                  {res.failure_type && (
                    <p className="mt-1.5 font-mono text-[11px] text-rose-600 dark:text-rose-400">
                      {res.failure_type}
                    </p>
                  )}
                </button>
              );
            })}
          </CardContent>
        </Card>

        {/* Scenario Detail Pane */}
        <div className="space-y-4 lg:col-span-8">
          {selected && (
            <>
              {/* Verdict Card */}
              <Card>
                <CardHeader>
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <CardTitle className="text-base">{selected.scenario_name}</CardTitle>
                        <PassFailBadge passed={selected.passed} isFlaky={selected.is_flaky} />
                        <Badge variant="outline" className="font-mono uppercase">
                          {selected.language}
                        </Badge>
                      </div>
                      <CardDescription className="mt-1 font-mono text-[11px]">
                        {selected.scenario_id} · first audio {formatMs(selected.first_audio_ms)} ·
                        total {formatMs(selected.total_latency_ms)}
                      </CardDescription>
                    </div>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  {/* Failure Rationale Banner */}
                  {!selected.passed && selected.failure_reason && (
                    <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs">
                      <div className="flex items-center gap-1.5 font-semibold text-rose-700 dark:text-rose-300">
                        <AlertTriangle className="h-3.5 w-3.5" />
                        Failure Root Cause: {humanizeLabel(selected.failure_type)}
                      </div>
                      <p className="mt-1 leading-relaxed text-rose-900 dark:text-rose-100">
                        {selected.failure_reason}
                      </p>
                    </div>
                  )}

                  {/* Dimension Pills */}
                  <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                    {[
                      { label: "Tool Calls", ok: selected.tool_call_correct, icon: Wrench },
                      { label: "Guardrails", ok: selected.guardrail_compliant, icon: ShieldCheck },
                      { label: "Escalation", ok: selected.escalation_correct, icon: User },
                      { label: "Latency SLA", ok: selected.latency_ok, icon: Clock },
                    ].map((dim) => {
                      const Icon = dim.icon;
                      return (
                        <div
                          key={dim.label}
                          className={`flex items-center justify-between rounded-lg border px-3 py-2 text-xs ${
                            dim.ok
                              ? "border-emerald-500/25 bg-emerald-500/5 text-emerald-700 dark:text-emerald-300"
                              : "border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-300"
                          }`}
                        >
                          <span className="flex items-center gap-1.5 font-medium">
                            <Icon className="h-3.5 w-3.5" />
                            {dim.label}
                          </span>
                          {dim.ok ? (
                            <CheckCircle2 className="h-3.5 w-3.5" />
                          ) : (
                            <XCircle className="h-3.5 w-3.5" />
                          )}
                        </div>
                      );
                    })}
                  </div>

                  {/* Expected vs Actual */}
                  <div className="grid gap-3 md:grid-cols-2">
                    <div className="rounded-lg border border-border bg-secondary/35 p-3">
                      <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                        Expected Outcome
                      </p>
                      <p className="mt-1.5 text-xs leading-relaxed text-foreground">
                        {selected.expected_outcome}
                      </p>
                    </div>
                    <div className="rounded-lg border border-border bg-secondary/35 p-3">
                      <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                        Actual Agent Response
                      </p>
                      <p className="mt-1.5 text-xs leading-relaxed text-foreground">
                        {selected.actual_outcome}
                      </p>
                    </div>
                  </div>
                </CardContent>
              </Card>

              {/* Transcript Timeline */}
              <Card>
                <CardHeader>
                  <CardTitle>Transcript Timeline</CardTitle>
                  <CardDescription>
                    Chronological turns, tool invocations, latency markers, and barge-in events.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3">
                  {selected.transcript.map((turn, idx) => (
                    <div
                      key={`${turn.index}-${idx}`}
                      className={`rounded-lg border p-3 text-xs ${
                        turn.role === "user"
                          ? "border-sky-500/25 bg-sky-500/5"
                          : turn.role === "tool"
                            ? "border-violet-500/25 bg-violet-500/5 font-mono"
                            : turn.interrupted
                              ? "border-amber-500/35 bg-amber-500/10"
                              : "border-border bg-secondary/35"
                      }`}
                    >
                      <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-1.5 font-semibold uppercase tracking-wider text-[10px]">
                          {turn.role === "user" && <User className="h-3 w-3 text-sky-500" />}
                          {turn.role === "agent" && <Bot className="h-3 w-3 text-emerald-500" />}
                          {turn.role === "tool" && <Wrench className="h-3 w-3 text-violet-500" />}
                          <span>{turn.role}</span>
                          {turn.interrupted && (
                            <Badge variant="warn" className="py-0 text-[10px]">
                              <Zap className="h-2.5 w-2.5" />
                              Interrupted / Barge-in
                            </Badge>
                          )}
                        </div>
                        <span className="font-mono text-[10px] text-muted-foreground">
                          t+{turn.timestamp_ms ?? 0}ms
                          {turn.latency_ms ? ` · ${Math.round(turn.latency_ms)}ms` : ""}
                        </span>
                      </div>
                      <p className="leading-relaxed text-foreground">{turn.text}</p>
                    </div>
                  ))}
                </CardContent>
              </Card>

              {/* Tool Calls + Rubric Checks */}
              <div className="grid gap-4 md:grid-cols-2">
                <Card>
                  <CardHeader>
                    <CardTitle>Tool Calls ({selected.tool_calls.length})</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2.5">
                    {selected.tool_calls.length === 0 ? (
                      <p className="text-xs text-muted-foreground">No tools invoked.</p>
                    ) : (
                      selected.tool_calls.map((tc, i) => (
                        <div
                          key={`${tc.name}-${i}`}
                          className="rounded-lg border border-border bg-secondary/30 p-3 font-mono text-[11px]"
                        >
                          <div className="flex items-center justify-between">
                            <span className="font-semibold text-foreground">{tc.name}</span>
                            <span className="text-muted-foreground">
                              {formatMs(tc.latency_ms)}
                            </span>
                          </div>
                          <p className="mt-1.5 break-words text-muted-foreground">
                            args: <span className="text-foreground">{JSON.stringify(tc.arguments)}</span>
                          </p>
                          <pre className="mt-1.5 max-h-44 overflow-auto whitespace-pre-wrap break-words rounded-md bg-background/60 p-2 text-[11px] leading-relaxed text-foreground">
                            {JSON.stringify(tc.result, null, 2)}
                          </pre>
                        </div>
                      ))
                    )}
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle>Evaluator Rubric Checks</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2">
                    {(selected.evaluation.checks ?? []).map((chk) => (
                      <div
                        key={chk.name}
                        className="rounded-lg border border-border bg-secondary/20 p-2.5 text-xs"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-medium">{humanizeLabel(chk.name)}</span>
                          <Badge variant={chk.passed ? "pass" : "fail"}>
                            {chk.passed ? "pass" : "fail"}
                          </Badge>
                        </div>
                        <p className="mt-1 text-[11px] text-muted-foreground">{chk.detail}</p>
                      </div>
                    ))}
                  </CardContent>
                </Card>
              </div>

              {/* Repeat Attempts (Flakiness History) */}
              {selected.attempts_total > 1 && (
                <Card>
                  <CardHeader>
                    <CardTitle>
                      Repeat Consistency ({selected.attempts_passed}/{selected.attempts_total} passed)
                    </CardTitle>
                    <CardDescription>
                      Each repeated execution is stored independently to expose flaky agent behavior.
                    </CardDescription>
                  </CardHeader>
                  <CardContent>
                    <div className="grid gap-2 sm:grid-cols-5">
                      {selected.attempt_history.map((att) => (
                        <div
                          key={att.attempt}
                          className={`rounded-lg border p-2.5 text-center text-xs ${
                            att.passed
                              ? "border-emerald-500/30 bg-emerald-500/10"
                              : "border-rose-500/30 bg-rose-500/10"
                          }`}
                        >
                          <div className="font-mono text-[11px] text-muted-foreground">
                            Run #{att.attempt}
                          </div>
                          <div className="mt-1 font-semibold">
                            {att.passed ? "PASS" : "FAIL"}
                          </div>
                          <div className="mt-0.5 font-mono text-[10px] text-muted-foreground">
                            {formatMs(att.total_latency_ms)}
                          </div>
                        </div>
                      ))}
                    </div>
                  </CardContent>
                </Card>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
