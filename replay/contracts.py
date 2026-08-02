"""Replay Engine abstract contract."""

from abc import ABC, abstractmethod

from bundles.models import ExecutionBundle
from decision.models import DecisionDNA


class IReplayEngine(ABC):
    """Abstract contract for zero-LLM deterministic replay of Execution Bundles."""

    @abstractmethod
    def replay(self, bundle: ExecutionBundle) -> DecisionDNA:
        """Replay execution using bundle evidence & context without invoking models."""
        pass
