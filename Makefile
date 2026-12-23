.PHONY: setup dev-backend dev-frontend test lint evidence evidence-live clean

PYTHON := backend/.venv/bin/python
PYTEST := backend/.venv/bin/pytest
RUFF := backend/.venv/bin/ruff
UVICORN := backend/.venv/bin/uvicorn

setup:
	cd backend && python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
	cd frontend && npm install && npx playwright install chromium

dev-backend:
	cd backend && .venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

dev-frontend:
	cd frontend && npm run dev

lint:
	cd backend && .venv/bin/ruff check .
	cd frontend && npm run typecheck

test:
	cd backend && .venv/bin/pytest -v

evidence:
	$(PYTHON) scripts/generate_evidence.py

evidence-live:
	$(PYTHON) scripts/run_live_evidence.py

clean:
	rm -f backend/voiceops.db
	rm -rf frontend/.next frontend/test-results frontend/playwright-report
