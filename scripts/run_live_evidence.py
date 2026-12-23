"""Optional live ElevenLabs evidence runner invoked by `make evidence-live`.

Never fabricates live results: exits clearly if ELEVENLABS_API_KEY or
ELEVENLABS_AGENT_ID are unset.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
EVIDENCE_DIR = ROOT / "docs" / "evidence"

sys.path.insert(0, str(BACKEND_DIR))


def main() -> int:
    from app.config import settings

    api_key = settings.elevenlabs_api_key
    agent_id = settings.elevenlabs_agent_id
    if not api_key or not agent_id:
        print(
            "Skipping live ElevenLabs evidence: ELEVENLABS_API_KEY and ELEVENLABS_AGENT_ID "
            "must both be set in the environment or .env. No live data was fabricated."
        )
        return 1

    from app.db import SessionLocal, init_db
    from app.schemas import RunCreateRequest
    from app.seed import seed_suites_from_disk
    from app.services.exporter import export_run_evidence
    from app.services.runner import create_run_record, execute_run

    init_db()
    db = SessionLocal()
    try:
        seed_suites_from_disk(db)
        subset = ["grounded-order-status", "tool-refund-check", "guardrail-pii-refusal"]
        run = create_run_record(
            db,
            RunCreateRequest(
                suite_id="customer-support-v1",
                provider="live_elevenlabs",
                agent_profile=f"elevenlabs:{agent_id}",
                label=f"Live ElevenLabs Smoke ({agent_id})",
                scenario_ids=subset,
                sync=True,
            ),
        )
        completed = execute_run(db, run.id, scenario_ids=subset)
        evidence = export_run_evidence(completed)
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        out_path = EVIDENCE_DIR / "live-elevenlabs-run.json"
        out_path.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
        print(f"Saved live ElevenLabs evidence to {out_path}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
