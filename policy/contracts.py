"""Policy Engine contracts."""

from abc import ABC, abstractmethod

from context.models import ExecutionContext
from evidence.models import EvidenceGraph
from media.models import UnifiedMessage
from policy.models import PolicyResultSet
from safety.models import SafetyReport


class IPolicyEngine(ABC):
    """Abstract interface for deterministic Policy Engine execution."""

    @abstractmethod
    def evaluate_policies(
        self,
        message: UnifiedMessage,
        evidence: EvidenceGraph,
        safety: SafetyReport,
        context: ExecutionContext,
    ) -> PolicyResultSet:
        """Evaluate deterministic rules against evidence, safety, and mounted context."""
        pass
