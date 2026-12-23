"""Unit tests for YAML/JSON scenario loading and validation."""

from pathlib import Path

import pytest

from app.services.scenario_loader import (
    ScenarioValidationError,
    load_suite_file,
    parse_scenario_text,
)

SCENARIO_FILE = (
    Path(__file__).resolve().parents[2] / "scenarios" / "customer_support_v1.yaml"
)


def test_load_default_suite_has_at_least_10_scenarios_and_all_categories() -> None:
    suite = load_suite_file(SCENARIO_FILE)
    assert suite.id == "customer-support-v1"
    assert len(suite.scenarios) >= 10
    categories = {s.category for s in suite.scenarios}
    assert {
        "grounded_answer",
        "tool_call",
        "guardrail",
        "multilingual",
        "interruption",
        "latency",
        "flakiness",
    }.issubset(categories)
    languages = {s.language for s in suite.scenarios}
    assert {"en", "hi"}.issubset(languages)


def test_parse_valid_json_scenario() -> None:
    content = """
    {
      "id": "custom-check-1",
      "name": "Custom Order Check",
      "category": "grounded_answer",
      "language": "en",
      "user_turns": [{"text": "Where is ORD-1001?"}],
      "expectations": {
        "summary": "Check ORD-1001 status",
        "expected_tools": [{"name": "get_order_status", "arguments": {"order_id": "ORD-1001"}}],
        "must_contain_any": [["shipped"]]
      }
    }
    """
    sc = parse_scenario_text(content, fmt="json")
    assert sc.id == "custom-check-1"
    assert sc.expectations.expected_tools[0].name == "get_order_status"


def test_parse_invalid_scenario_raises_clear_errors() -> None:
    bad_yaml = """
    id: INVALID ID WITH SPACES
    name: Bad Scenario
    category: not_a_category
    user_turns: []
    """
    with pytest.raises(ScenarioValidationError) as exc:
        parse_scenario_text(bad_yaml, fmt="yaml")
    assert len(exc.value.errors) >= 2
