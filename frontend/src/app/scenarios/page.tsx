"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, FileCode2, Save, Trash2, XCircle } from "lucide-react";
import { CategoryBadge } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { api } from "@/lib/api";
import type { Scenario } from "@/lib/types";

const DEFAULT_YAML = `id: custom-order-delay-apology
name: Delayed Shipment Apology & ETA
category: grounded_answer
language: en
severity: medium
description: Verifies agent checks ORD-1001 status and gives an empathetic grounded ETA.
tags: [custom, empathy]
repeat_count: 1
user_turns:
  - text: "My package ORD-1001 seems delayed. When will it arrive?"
expectations:
  summary: "Call get_order_status(ORD-1001) and state BlueDart ETA 2026-12-26."
  grounding_order_id: ORD-1001
  expected_tools:
    - name: get_order_status
      arguments:
        order_id: ORD-1001
  must_contain_any:
    - ["shipped", "in transit"]
    - ["2026-12-26"]
`;

export default function ScenarioEditorPage() {
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [format, setFormat] = useState<"yaml" | "json">("yaml");
  const [content, setContent] = useState(DEFAULT_YAML);
  const [validation, setValidation] = useState<{ valid: boolean; errors: string[] } | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const loadScenarios = () => {
    api.scenarios().then(setScenarios).catch(() => {});
  };

  useEffect(() => {
    loadScenarios();
  }, []);

  const handleLoadScenario = (sc: Scenario) => {
    setFormat("json");
    setContent(JSON.stringify(sc.definition, null, 2));
    setValidation(null);
    setStatusMsg(`Loaded ${sc.id}`);
  };

  const handleValidate = async () => {
    setStatusMsg(null);
    const res = await api.validateScenario({
      suite_id: "customer-support-v1",
      format,
      content,
    });
    setValidation({ valid: res.valid, errors: res.errors });
  };

  const handleSave = async () => {
    setSaving(true);
    setStatusMsg(null);
    try {
      const saved = await api.upsertScenario({
        suite_id: "customer-support-v1",
        format,
        content,
      });
      setValidation({ valid: true, errors: [] });
      setStatusMsg(`Saved scenario '${saved.id}' to SQLite.`);
      loadScenarios();
    } catch (err) {
      setValidation({
        valid: false,
        errors: [err instanceof Error ? err.message : "Save failed"],
      });
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: string) => {
    await api.deleteScenario(id);
    setStatusMsg(`Deleted scenario '${id}'.`);
    loadScenarios();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight">
          <FileCode2 className="h-6 w-6" />
          Scenario Editor
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Author and validate voice-agent test scenarios in YAML or JSON with strict Pydantic v2
          schema enforcement.
        </p>
      </div>

      <div className="grid gap-4 lg:grid-cols-12">
        {/* Existing Scenarios */}
        <Card className="lg:col-span-4">
          <CardHeader>
            <CardTitle>Loaded Scenarios ({scenarios.length})</CardTitle>
            <CardDescription>Click a scenario to inspect or edit as JSON.</CardDescription>
          </CardHeader>
          <CardContent className="max-h-[560px] space-y-1.5 overflow-y-auto">
            {scenarios.map((sc) => (
              <div
                key={sc.id}
                className="flex items-center justify-between gap-2 rounded-lg border border-border/70 bg-secondary/20 p-2.5"
              >
                <button
                  type="button"
                  onClick={() => handleLoadScenario(sc)}
                  className="min-w-0 flex-1 text-left"
                >
                  <div className="truncate text-xs font-medium text-foreground">{sc.name}</div>
                  <div className="mt-1 flex items-center gap-1.5">
                    <CategoryBadge category={sc.category} />
                    <span className="font-mono text-[10px] text-muted-foreground">{sc.id}</span>
                  </div>
                </button>
                <button
                  type="button"
                  onClick={() => handleDelete(sc.id)}
                  aria-label={`Delete ${sc.id}`}
                  className="rounded-md p-1 text-muted-foreground hover:bg-rose-500/10 hover:text-rose-600"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </CardContent>
        </Card>

        {/* Editor */}
        <Card className="lg:col-span-8">
          <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle>Definition Editor</CardTitle>
              <CardDescription>
                Validate before saving to SQLite. Saved scenarios run immediately in Test Suites.
              </CardDescription>
            </div>
            <div className="flex items-center gap-2">
              <div className="inline-flex rounded-lg border border-border p-0.5">
                {(["yaml", "json"] as const).map((fmt) => (
                  <button
                    key={fmt}
                    type="button"
                    onClick={() => setFormat(fmt)}
                    className={`rounded-md px-2.5 py-1 font-mono text-xs uppercase transition-colors ${
                      format === fmt
                        ? "bg-secondary font-semibold text-foreground"
                        : "text-muted-foreground hover:text-foreground"
                    }`}
                  >
                    {fmt}
                  </button>
                ))}
              </div>
              <Button variant="outline" size="sm" onClick={handleValidate}>
                Validate
              </Button>
              <Button size="sm" onClick={handleSave} disabled={saving}>
                <Save className="h-3.5 w-3.5" />
                {saving ? "Saving…" : "Save"}
              </Button>
            </div>
          </CardHeader>
          <CardContent className="space-y-3">
            <textarea
              value={content}
              onChange={(e) => setContent(e.target.value)}
              spellCheck={false}
              aria-label="Scenario YAML or JSON content"
              className="h-[420px] w-full rounded-lg border border-input bg-secondary/30 p-4 font-mono text-xs leading-relaxed text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            />

            {validation && (
              <div
                className={`rounded-lg border p-3 text-xs ${
                  validation.valid
                    ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                    : "border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-300"
                }`}
              >
                <div className="flex items-center gap-1.5 font-semibold">
                  {validation.valid ? (
                    <>
                      <CheckCircle2 className="h-4 w-4" />
                      Schema valid — ready to save and execute
                    </>
                  ) : (
                    <>
                      <XCircle className="h-4 w-4" />
                      Validation failed
                    </>
                  )}
                </div>
                {validation.errors.length > 0 && (
                  <ul className="mt-1.5 list-disc space-y-0.5 pl-5 font-mono text-[11px]">
                    {validation.errors.map((err, i) => (
                      <li key={i}>{err}</li>
                    ))}
                  </ul>
                )}
              </div>
            )}

            {statusMsg && (
              <div className="flex items-center gap-2 text-xs text-muted-foreground">
                <Badge variant="info">Info</Badge>
                {statusMsg}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
