"""Scenario loader and validator supporting YAML and JSON definitions."""

import json
from pathlib import Path
from typing import Literal

import yaml
from pydantic import ValidationError

from app.schemas import ScenarioDefinition, SuiteFileSchema


class ScenarioValidationError(ValueError):
    """Raised when a scenario or suite YAML/JSON payload fails validation."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("; ".join(errors))


def _format_pydantic_errors(exc: ValidationError) -> list[str]:
    messages: list[str] = []
    for err in exc.errors():
        loc = ".".join(str(part) for part in err.get("loc", ()))
        msg = err.get("msg", "Invalid value")
        messages.append(f"{loc}: {msg}" if loc else msg)
    return messages


def parse_scenario_text(
    content: str, fmt: Literal["yaml", "json"] = "yaml"
) -> ScenarioDefinition:
    """Parse and validate a single scenario definition from YAML or JSON text."""
    try:
        raw = json.loads(content) if fmt == "json" else yaml.safe_load(content)
    except Exception as exc:
        raise ScenarioValidationError([f"Failed to parse {fmt.upper()}: {exc}"]) from exc

    if not isinstance(raw, dict):
        raise ScenarioValidationError([f"Scenario {fmt.upper()} must be a mapping/object."])

    try:
        return ScenarioDefinition.model_validate(raw)
    except ValidationError as exc:
        raise ScenarioValidationError(_format_pydantic_errors(exc)) from exc


def load_suite_file(path: Path) -> SuiteFileSchema:
    """Load and validate a suite file (.yaml, .yml, or .json)."""
    if not path.exists():
        raise FileNotFoundError(f"Suite file not found: {path}")

    text = path.read_text(encoding="utf-8")
    try:
        raw = json.loads(text) if path.suffix.lower() == ".json" else yaml.safe_load(text)
    except Exception as exc:
        raise ScenarioValidationError([f"Failed to parse {path.name}: {exc}"]) from exc

    if not isinstance(raw, dict):
        raise ScenarioValidationError([f"{path.name} must contain a root object."])

    try:
        return SuiteFileSchema.model_validate(raw)
    except ValidationError as exc:
        raise ScenarioValidationError(_format_pydantic_errors(exc)) from exc


def discover_suite_files(scenarios_dir: Path) -> list[Path]:
    """Return sorted YAML/JSON suite files in the scenarios directory."""
    if not scenarios_dir.exists():
        return []
    files = [
        p
        for p in scenarios_dir.iterdir()
        if p.is_file() and p.suffix.lower() in {".yaml", ".yml", ".json"}
    ]
    return sorted(files)
