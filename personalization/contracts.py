"""Personalization Engine contracts."""

from abc import ABC, abstractmethod

from context.models import ExecutionContext
from evidence.models import EvidenceGraph
from media.models import UnifiedMessage
from personalization.models import PersonalizationReport


class IPersonalizationEngine(ABC):
    """Abstract interface for Personalization Engine evaluation."""

    @abstractmethod
    def evaluate_personalization(
        self,
        message: UnifiedMessage,
        evidence: EvidenceGraph,
        context: ExecutionContext,
    ) -> PersonalizationReport:
        """Compute personalization metrics based on history, sender strength, and user context."""
        pass
