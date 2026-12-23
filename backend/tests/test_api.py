"""API endpoint integration tests using FastAPI TestClient."""

from fastapi.testclient import TestClient


def test_health_endpoint(client: TestClient) -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database"] == "sqlite:connected"
    assert len(body["available_mock_profiles"]) >= 3


def test_suites_and_scenarios_endpoints(client: TestClient) -> None:
    suites = client.get("/api/suites")
    assert suites.status_code == 200
    assert suites.json()[0]["scenario_count"] >= 10

    scenarios = client.get("/api/scenarios?language=hi")
    assert scenarios.status_code == 200
    assert len(scenarios.json()) >= 2


def test_validate_and_upsert_scenario(client: TestClient) -> None:
    yaml_payload = """
id: api-smoke-scenario
name: API Smoke Test Scenario
category: grounded_answer
language: en
user_turns:
  - text: "Check status for ORD-1001"
expectations:
  summary: "Check ORD-1001 shipping status"
  expected_tools:
    - name: get_order_status
      arguments:
        order_id: ORD-1001
  must_contain_any:
    - ["shipped"]
"""
    val = client.post(
        "/api/scenarios/validate",
        json={"suite_id": "customer-support-v1", "format": "yaml", "content": yaml_payload},
    )
    assert val.status_code == 200
    assert val.json()["valid"] is True

    created = client.post(
        "/api/scenarios",
        json={"suite_id": "customer-support-v1", "format": "yaml", "content": yaml_payload},
    )
    assert created.status_code == 201
    assert created.json()["id"] == "api-smoke-scenario"

    deleted = client.delete("/api/scenarios/api-smoke-scenario")
    assert deleted.status_code == 204


def test_run_suite_inspect_compare_and_export(client: TestClient) -> None:
    create_res = client.post(
        "/api/runs",
        json={
            "suite_id": "customer-support-v1",
            "provider": "mock",
            "agent_profile": "candidate_v1_2",
            "label": "Release Candidate v1.2",
            "sync": True,
        },
    )
    assert create_res.status_code == 201
    run = create_res.json()
    assert run["status"] == "completed"
    assert run["provider"] == "mock"
    assert run["pass_rate"] > 80.0

    detail = client.get(f"/api/runs/{run['id']}")
    assert detail.status_code == 200
    assert len(detail.json()["results"]) >= 12

    exported = client.get(f"/api/runs/{run['id']}/export")
    assert exported.status_code == 200
    ev = exported.json()
    assert ev["schema_version"] == "voiceops-ci.evidence.v1"
    assert ev["data_authenticity"] == "deterministic_mock_provider"

    overview = client.get("/api/metrics/overview")
    assert overview.status_code == 200
    assert overview.json()["total_runs"] >= 3


def test_live_elevenlabs_run_rejects_when_unconfigured(client: TestClient, monkeypatch) -> None:
    from app.config import settings

    monkeypatch.setattr(settings, "elevenlabs_api_key", None)
    monkeypatch.setattr(settings, "elevenlabs_agent_id", None)
    res = client.post(
        "/api/runs",
        json={
            "suite_id": "customer-support-v1",
            "provider": "live_elevenlabs",
            "sync": True,
        },
    )
    assert res.status_code == 400
    assert "ELEVENLABS_API_KEY" in res.json()["detail"]
