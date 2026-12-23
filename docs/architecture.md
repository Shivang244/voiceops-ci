# VoiceOps CI Architecture

VoiceOps CI is a lean, local-first automated evaluation harness and dashboard for AI voice agents—designed to catch reliability, tool-routing, hallucination, escalation, safety, multilingual, interruption, and latency regressions before deployment.

## High-Level Flow

```mermaid
flowchart LR
    YAML["Scenario Suites (YAML / JSON)"] --> Loader["Scenario Loader & Validator"]
    Loader --> DB[("SQLite (SQLAlchemy)")]
    UI["Next.js Dashboard (TypeScript + Recharts)"] <--> API["FastAPI REST API"]
    API <--> DB
    API --> Runner["Test-Run Service (sync / BackgroundTasks)"]
    Runner --> Interface["AgentProvider Interface"]
    Interface --> Mock["MockAgentProvider (Deterministic)"]
    Interface --> Live["ElevenLabsProvider (Official ConvAI API)"]
    Mock --> Domain["Mock Customer Support Tools"]
    Runner --> Eval["Transparent Rubric Evaluator"]
    Eval --> DB
    API --> Metrics["Metrics & Comparison Service"]
    API --> Export["Evidence Export Service (JSON)"]
```

## Core Components

### 1. Backend (`backend/app/`)
- **`providers/base.py`** — Abstract `AgentProvider` contract returning a normalized `ExecutionTrace` (transcript timeline, tool calls, first-audio latency, total latency, barge-in recovery flag).
- **`providers/mock_provider.py`** — Deterministic simulator over safe mock customer-support orders (`ORD-1001`–`ORD-1005`) with three versioned agent profiles:
  - `baseline_v1_0` — Stable baseline prompt (high pass rate, known flaky edge case)
  - `candidate_v1_1` — Realistic regression build (invented order status, wrong tool call, unsupported 90-day policy claim, missed barge-in escalation, high latency SLA breach)
  - `candidate_v1_2` — Release candidate fixing v1.1 regressions
- **`providers/elevenlabs_provider.py`** — Optional live integration using current official ElevenLabs Conversational AI Agent Testing & Conversations REST endpoints (`xi-api-key` auth):
  - `POST /v1/convai/agent-testing/create`
  - `POST /v1/convai/agents/{agent_id}/run-tests`
  - `GET /v1/convai/test-invocations/{test_invocation_id}`
  - `GET /v1/convai/conversations`
  - `GET /v1/convai/conversations/{conversation_id}`
  - Legacy deprecated `/simulate-conversation` endpoints are intentionally avoided.
- **`services/scenario_loader.py`** — Strict Pydantic v2 validation for YAML and JSON scenarios.
- **`services/evaluator.py`** — Explainable, deterministic rubric producing per-check pass/fail verdicts (`tool_call_correctness`, `escalation_behavior`, `guardrail_compliance`, `grounded_outcome`, `barge_in_recovery`, `latency_sla`) plus a root-cause `failure_type` and human-readable rationale.
- **`services/runner.py`** — Orchestrates repeated attempts (`repeat_count`) for flakiness detection, tracks P50/P95 latency, and persists results to SQLite.
- **`services/metrics.py`** — Aggregates dashboard overview metrics and builds scenario-level baseline-vs-candidate diffs (`regression`, `improved`, `unchanged_pass`, `unchanged_fail`).
- **`services/exporter.py`** — Produces versioned `voiceops-ci.evidence.v1` JSON artifacts labeled explicitly with `deterministic_mock_provider` or `live_elevenlabs_api`.

### 2. Frontend (`frontend/src/`)
- **Overview (`/`)** — Live backend metrics, pass-rate trend, latency comparison, category breakdown, failure breakdown, flaky test radar, and recent runs.
- **Test Suites (`/suites`)** — Scenario catalog with filters (category/language), provider toggle (`mock` vs `live_elevenlabs`), profile selector, and "Run suite" action.
- **Run Detail (`/runs/[id]`)** — Transcript timeline (including barge-in interruption markers), tool-call inspector, per-attempt flakiness history, evaluator rubric breakdown, and JSON evidence download.
- **Compare (`/compare`)** — Side-by-side baseline vs candidate diff highlighting regressions, improvements, latency deltas, and failure rationale.
- **Scenario Editor (`/scenarios`)** — YAML/JSON editor with real-time backend schema validation and SQLite persistence.

### 3. Mock Customer Support Tools
- `get_order_status(order_id)` — Shipping status, carrier, tracking code, and ETA.
- `refund_eligible(order_id)` — Enforces the 30-day return window and flags orders >$500 for human review.
- `handoff_to_human(reason)` — Escalates the session and returns ticket `ESC-9042`.

## Design Trade-offs (Portfolio Scope)
- SQLite + FastAPI `BackgroundTasks` instead of Postgres/Redis/Celery keeps setup to two commands with zero external services.
- All runs carry an explicit `provider` tag (`mock` or `live_elevenlabs`) so simulated demos are never confused with live API executions.
- Deterministic evaluation checks prioritize transparent failure explanations over opaque LLM-as-judge scores.
