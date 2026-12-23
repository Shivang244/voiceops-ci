"""Reproducible evidence generator invoked by `make evidence`.

Steps:
1. Build frontend if needed & start FastAPI backend + Next.js server locally.
2. Seed baseline + execute a fresh 12-scenario mock candidate run via the real API.
3. Save exported JSON evidence to `docs/evidence/demo-run.json`.
4. Run ruff, pytest, frontend typecheck, and Playwright E2E into `docs/evidence/test-summary.txt`.
5. Capture real screenshots via Playwright:
   - `docs/evidence/dashboard.png`
   - `docs/evidence/run-detail.png`
   - `docs/evidence/comparison.png`
6. Generate `docs/evidence/RESULTS.md` strictly from real run metrics.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
FRONTEND_DIR = ROOT / "frontend"
EVIDENCE_DIR = ROOT / "docs" / "evidence"
BACKEND_URL = "http://127.0.0.1:8000"
FRONTEND_URL = "http://127.0.0.1:3000"


def _env_with_homebrew() -> dict[str, str]:
    env = os.environ.copy()
    env["PATH"] = f"/opt/homebrew/bin:/usr/local/bin:{env.get('PATH', '')}"
    env["NEXT_PUBLIC_API_URL"] = BACKEND_URL
    return env


def wait_for_http(url: str, timeout_sec: float = 45.0) -> None:
    deadline = time.monotonic() + timeout_sec
    last_err: Exception | None = None
    while time.monotonic() < deadline:
        try:
            r = httpx.get(url, timeout=3.0)
            if r.status_code < 500:
                return
        except Exception as exc:
            last_err = exc
        time.sleep(0.5)
    raise RuntimeError(f"Timed out waiting for {url}: {last_err}")


def run_step(name: str, cmd: list[str], cwd: Path, env: dict[str, str]) -> tuple[bool, str]:
    proc = subprocess.run(
        cmd,
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
    )
    output = f"=== {name} (exit {proc.returncode}) ===\n{proc.stdout}"
    if proc.stderr:
        output += f"\n[stderr]\n{proc.stderr}"
    return proc.returncode == 0, output


def main() -> int:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    env = _env_with_homebrew()

    # Fresh clean DB so evidence is 100% reproducible
    db_file = BACKEND_DIR / "voiceops.db"
    if db_file.exists():
        db_file.unlink()

    print("[1/6] Running static checks & backend unit tests...")
    test_blocks: list[str] = []
    all_ok = True

    ok_ruff, out_ruff = run_step(
        "Ruff Lint (backend)",
        [str(BACKEND_DIR / ".venv/bin/ruff"), "check", "."],
        BACKEND_DIR,
        env,
    )
    test_blocks.append(out_ruff)
    all_ok = all_ok and ok_ruff

    ok_pytest, out_pytest = run_step(
        "Pytest (backend)",
        [str(BACKEND_DIR / ".venv/bin/pytest"), "-v"],
        BACKEND_DIR,
        env,
    )
    test_blocks.append(out_pytest)
    all_ok = all_ok and ok_pytest

    ok_tsc, out_tsc = run_step(
        "TypeScript Typecheck (frontend)",
        ["npm", "run", "typecheck"],
        FRONTEND_DIR,
        env,
    )
    test_blocks.append(out_tsc)
    all_ok = all_ok and ok_tsc

    if not all_ok:
        (EVIDENCE_DIR / "test-summary.txt").write_text(
            "\n\n".join(test_blocks), encoding="utf-8"
        )
        print("Static checks or unit tests failed! See docs/evidence/test-summary.txt")
        return 1

    print("[2/6] Building Next.js frontend...")
    ok_build, out_build = run_step(
        "Next.js Production Build",
        ["npm", "run", "build"],
        FRONTEND_DIR,
        env,
    )
    if not ok_build:
        print(out_build)
        return 1

    print("[3/6] Starting local FastAPI backend & Next.js server...")
    backend_proc = subprocess.Popen(
        [
            str(BACKEND_DIR / ".venv/bin/uvicorn"),
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
        ],
        cwd=str(BACKEND_DIR),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    frontend_proc = subprocess.Popen(
        ["npm", "run", "start", "--", "-p", "3000", "-H", "127.0.0.1"],
        cwd=str(FRONTEND_DIR),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )

    try:
        wait_for_http(f"{BACKEND_URL}/api/health", timeout_sec=30.0)
        wait_for_http(f"{FRONTEND_URL}/", timeout_sec=30.0)

        print("[4/6] Running mock suite & exporting docs/evidence/demo-run.json...")
        runs = httpx.get(f"{BACKEND_URL}/api/runs", timeout=10.0).json()
        baseline_run = next((r for r in runs if r["agent_profile"] == "baseline_v1_0"), runs[-1])

        demo_run_resp = httpx.post(
            f"{BACKEND_URL}/api/runs",
            json={
                "suite_id": "customer-support-v1",
                "provider": "mock",
                "agent_profile": "candidate_v1_1",
                "label": "Evidence Demo · Candidate v1.1",
                "baseline_run_id": baseline_run["id"],
                "sync": True,
            },
            timeout=30.0,
        )
        demo_run_resp.raise_for_status()
        demo_run = demo_run_resp.json()

        evidence_resp = httpx.get(
            f"{BACKEND_URL}/api/runs/{demo_run['id']}/export", timeout=15.0
        )
        evidence_resp.raise_for_status()
        evidence = evidence_resp.json()
        (EVIDENCE_DIR / "demo-run.json").write_text(
            json.dumps(evidence, indent=2), encoding="utf-8"
        )

        comp_resp = httpx.get(
            f"{BACKEND_URL}/api/compare",
            params={
                "baseline_id": baseline_run["id"],
                "candidate_id": demo_run["id"],
            },
            timeout=15.0,
        )
        comp_resp.raise_for_status()
        comparison = comp_resp.json()

        print("[5/6] Capturing real Playwright screenshots & running E2E test...")
        shot_env = env.copy()
        shot_env["PLAYWRIGHT_BASE_URL"] = FRONTEND_URL
        shot_env["EVIDENCE_RUN_ID"] = demo_run["id"]
        shot_env["EVIDENCE_BASELINE_ID"] = baseline_run["id"]

        ok_shots, out_shots = run_step(
            "Playwright Evidence Screenshots",
            ["node", "e2e/capture_evidence.mjs"],
            FRONTEND_DIR,
            shot_env,
        )
        if not ok_shots:
            print(out_shots)
            return 1

        ok_e2e, out_e2e = run_step(
            "Playwright E2E Flow",
            ["npx", "playwright", "test"],
            FRONTEND_DIR,
            shot_env,
        )
        test_blocks.append(out_e2e)
        all_ok = all_ok and ok_e2e

        # Write real combined test output
        (EVIDENCE_DIR / "test-summary.txt").write_text(
            "\n\n".join(test_blocks), encoding="utf-8"
        )

        print("[6/6] Generating docs/evidence/RESULTS.md from real run metrics...")
        summary = evidence["summary"]
        results = evidence["results"]
        rows_md = []
        for res in results:
            status = "PASS" if res["passed"] else ("FLAKY" if res["is_flaky"] else "FAIL")
            ft = res["failure_type"] or "—"
            rows_md.append(
                f"| `{res['scenario_id']}` | `{res['category']}` | `{res['language']}` | "
                f"**{status}** | `{ft}` | {res['first_audio_ms']:.0f} ms | "
                f"{res['total_latency_ms']:.0f} ms | {res['attempts_passed']}/{res['attempts_total']} |"
            )

        results_md = f"""# VoiceOps CI — Generated Evidence Results

> **Generated at:** `{datetime.now(UTC).isoformat()}`
> **Provider / Authenticity:** `{evidence['run']['provider']}` (`{evidence['data_authenticity']}`)
> **Live ElevenLabs API used:** **No** (mock mode; `ELEVENLABS_API_KEY` / `ELEVENLABS_AGENT_ID` were not set during this run)

## Run Summary (`{demo_run['label']}` · `{demo_run['id']}`)

| Metric | Value |
| --- | --- |
| Total Scenarios | {summary['total_scenarios']} |
| Passed | {summary['passed_scenarios']} |
| Failed | {summary['failed_scenarios']} |
| Flaky | {summary['flaky_scenarios']} |
| Pass Rate | **{summary['pass_rate_pct']:.1f}%** |
| P50 Latency | {summary['p50_latency_ms']:.1f} ms |
| P95 Latency | {summary['p95_latency_ms']:.1f} ms |
| Avg First Audio Latency | {summary['avg_first_audio_ms']:.1f} ms |

## Baseline vs Candidate Comparison (`{baseline_run['label']}` → `{demo_run['label']}`)

- **Pass rate delta:** {comparison['pass_rate_delta']:+.1f}% ({baseline_run['pass_rate']:.1f}% → {demo_run['pass_rate']:.1f}%)
- **Regressions detected:** {comparison['regressions_count']}
- **Improvements:** {comparison['improvements_count']}
- **P95 latency delta:** {comparison['p95_latency_delta_ms']:+.1f} ms

## Scenario Results

| Scenario ID | Category | Lang | Status | Root Cause | First Audio | Total Latency | Attempts |
| --- | --- | --- | --- | --- | ---: | ---: | ---: |
{chr(10).join(rows_md)}

## Generated Artifacts

- Raw JSON export: [`demo-run.json`](./demo-run.json)
- Automated check output: [`test-summary.txt`](./test-summary.txt)
- Screenshots (captured via Playwright Chromium against the running app):
  - [`dashboard.png`](./dashboard.png)
  - [`run-detail.png`](./run-detail.png)
  - [`comparison.png`](./comparison.png)
"""
        (EVIDENCE_DIR / "RESULTS.md").write_text(results_md, encoding="utf-8")
        print(f"Evidence generated successfully! All tests passed: {all_ok}")
        return 0 if all_ok else 1
    finally:
        for proc in (frontend_proc, backend_proc):
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    sys.exit(main())
