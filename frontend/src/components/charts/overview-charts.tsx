"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { OverviewMetrics } from "@/lib/types";
import { humanizeLabel } from "@/lib/utils";

const CATEGORY_SHORT: Record<string, string> = {
  grounded_answer: "Grounded",
  tool_call: "Tool Call",
  guardrail: "Guardrail",
  multilingual: "Hindi/EN",
  interruption: "Barge-In",
  latency: "Latency",
  flakiness: "Flaky",
  regression: "Regr.",
};

export function PassRateTrendChart({
  data,
}: {
  data: OverviewMetrics["pass_rate_trend"];
}) {
  if (!data.length) {
    return (
      <div className="flex h-60 items-center justify-center text-xs text-muted-foreground">
        No completed runs yet.
      </div>
    );
  }
  const chartData = data.map((item) => ({
    ...item,
    shortLabel: item.label.length > 15 ? `${item.label.slice(0, 15)}…` : item.label,
  }));

  return (
    <div className="h-60 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={chartData} margin={{ top: 8, right: 24, left: 0, bottom: 4 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
          <XAxis
            dataKey="shortLabel"
            interval={0}
            padding={{ left: 36, right: 36 }}
            tick={{ fontSize: 11, fill: "hsl(var(--muted-foreground))" }}
            axisLine={{ stroke: "hsl(var(--border))" }}
            tickLine={false}
          />
          <YAxis
            domain={[0, 100]}
            unit="%"
            tick={{ fontSize: 11, fill: "hsl(var(--muted-foreground))" }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: "hsl(var(--card))",
              borderColor: "hsl(var(--border))",
              borderRadius: "8px",
              fontSize: "12px",
            }}
            formatter={(val: number, name: string) =>
              name === "pass_rate" ? [`${val.toFixed(1)}%`, "Pass Rate"] : [`${Math.round(val)} ms`, name]
            }
          />
          <Line
            type="monotone"
            dataKey="pass_rate"
            stroke="#10b981"
            strokeWidth={2.5}
            dot={{ r: 4, fill: "#10b981" }}
            activeDot={{ r: 6 }}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export function CategoryBreakdownChart({
  data,
}: {
  data: OverviewMetrics["category_breakdown"];
}) {
  if (!data.length) {
    return (
      <div className="flex h-60 items-center justify-center text-xs text-muted-foreground">
        No category metrics yet.
      </div>
    );
  }
  const chartData = data.map((row) => ({
    ...row,
    label: CATEGORY_SHORT[row.category] || humanizeLabel(row.category),
  }));

  return (
    <div className="h-60 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={chartData} margin={{ top: 8, right: 12, left: -16, bottom: 4 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
          <XAxis
            dataKey="label"
            tick={{ fontSize: 11, fill: "hsl(var(--muted-foreground))" }}
            axisLine={{ stroke: "hsl(var(--border))" }}
            tickLine={false}
          />
          <YAxis
            allowDecimals={false}
            tick={{ fontSize: 11, fill: "hsl(var(--muted-foreground))" }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: "hsl(var(--card))",
              borderColor: "hsl(var(--border))",
              borderRadius: "8px",
              fontSize: "12px",
            }}
          />
          <Legend wrapperStyle={{ fontSize: "11px" }} />
          <Bar dataKey="passed" name="Passed" stackId="a" fill="#10b981" radius={[0, 0, 0, 0]} />
          <Bar dataKey="failed" name="Failed" stackId="a" fill="#f43f5e" radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function LatencyTrendChart({
  data,
}: {
  data: OverviewMetrics["pass_rate_trend"];
}) {
  if (!data.length) {
    return (
      <div className="flex h-52 items-center justify-center text-xs text-muted-foreground">
        No latency data yet.
      </div>
    );
  }
  const chartData = data.map((item) => ({
    ...item,
    shortLabel: item.label.length > 16 ? `${item.label.slice(0, 16)}…` : item.label,
  }));

  return (
    <div className="h-52 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={chartData} margin={{ top: 8, right: 12, left: -6, bottom: 4 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
          <XAxis
            dataKey="shortLabel"
            tick={{ fontSize: 11, fill: "hsl(var(--muted-foreground))" }}
            axisLine={{ stroke: "hsl(var(--border))" }}
            tickLine={false}
          />
          <YAxis
            unit="ms"
            tick={{ fontSize: 11, fill: "hsl(var(--muted-foreground))" }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: "hsl(var(--card))",
              borderColor: "hsl(var(--border))",
              borderRadius: "8px",
              fontSize: "12px",
            }}
            formatter={(val: number, name: string) => [`${Math.round(val)} ms`, name]}
          />
          <Legend wrapperStyle={{ fontSize: "11px" }} />
          <Bar dataKey="p50_latency_ms" name="P50 Latency" fill="#0ea5e9" radius={[4, 4, 0, 0]} />
          <Bar dataKey="p95_latency_ms" name="P95 Latency" fill="#8b5cf6" radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
