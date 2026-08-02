"""Interfaces for evidence extraction."""

from abc import ABC, abstractmethod

from evidence.models import EvidenceGraph
from media.models import UnifiedMessage


class IEvidenceExtractor(ABC):
    """Abstract contract for evidence extraction from UnifiedMessage."""

    @abstractmethod
    def extract_evidence(self, message: UnifiedMessage) -> EvidenceGraph:
        """Extract evidence graph and indicators from normalized message."""
        pass
