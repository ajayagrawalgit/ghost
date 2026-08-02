"""Contracts for Context Resolver and Context Mount Engine."""

from abc import ABC, abstractmethod

from context.models import ExecutionContext
from evidence.models import EvidenceGraph
from media.models import UnifiedMessage


class IContextResolver(ABC):
    """Abstract interface for resolving user, business, group, and calendar context."""

    @abstractmethod
    def resolve_context(self, user_id: str, sender_id: str, source_app: str) -> ExecutionContext:
        """Fetch raw candidate context for execution."""
        pass


class IContextMountEngine(ABC):
    """Abstract interface for mounting only relevant context objects into execution context."""

    @abstractmethod
    def mount_context(
        self,
        candidate_context: ExecutionContext,
        message: UnifiedMessage,
        evidence: EvidenceGraph,
    ) -> ExecutionContext:
        """Filters candidate context objects down to mounted_object_keys necessary for execution."""
        pass
