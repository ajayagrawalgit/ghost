"""Decision Compiler abstract interface."""

from abc import ABC, abstractmethod

from context.models import ExecutionContext
from decision.models import DecisionDNA
from evidence.models import EvidenceGraph
from personalization.models import PersonalizationReport
from policy.models import PolicyResultSet
from safety.models import SafetyReport


class IDecisionCompiler(ABC):
    """Abstract contract for compiling evidence, safety, context, and policy into Decision DNA."""

    @abstractmethod
    def compile_decision(
        self,
        evidence: EvidenceGraph,
        safety: SafetyReport,
        context: ExecutionContext,
        personalization: PersonalizationReport,
        policy_results: PolicyResultSet,
        execution_id: str,
    ) -> DecisionDNA:
        """Deterministically aggregate all signals and return DecisionDNA."""
        pass
