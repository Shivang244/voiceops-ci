"""Abstract AgentProvider interface shared by mock and live ElevenLabs providers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from app.schemas import ProviderType, ScenarioDefinition


@dataclass
class ExecutionTrace:
    """Normalized execution trace returned by any AgentProvider."""

    provider: ProviderType
    agent_profile: str
    transcript: list[dict[str, Any]] = field(default_factory=list)
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    final_agent_text: str = ""
    first_audio_ms: float = 0.0
    total_latency_ms: float = 0.0
    barge_in_recovered: bool = False
    raw_metadata: dict[str, Any] = field(default_factory=dict)


class AgentProvider(ABC):
    """Contract for executing a single scenario attempt against a voice agent."""

    provider_name: ProviderType

    @abstractmethod
    def run_scenario(
        self,
        scenario: ScenarioDefinition,
        attempt: int = 1,
    ) -> ExecutionTrace:
        """Execute one attempt of the given scenario and return a normalized trace."""
