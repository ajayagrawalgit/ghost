"""Safety Engine contracts."""

from abc import ABC, abstractmethod

from context.models import ExecutionContext
from evidence.models import EvidenceGraph
from media.models import UnifiedMessage
from safety.models import SafetyReport


class ISafetyEngine(ABC):
    """Abstract interface for Safety Engine evaluation."""

    @abstractmethod
    def evaluate_safety(
        self,
        message: UnifiedMessage,
        evidence: EvidenceGraph,
        context: ExecutionContext,
    ) -> SafetyReport:
        """Run safety analysis against message, evidence, and mounted context."""
        pass
