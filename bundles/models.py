"""Execution bundle models and audit schema."""

from pydantic import BaseModel, Field

from context.models import ExecutionContext
from decision.models import DecisionDNA
from evidence.models import EvidenceGraph
from media.models import UnifiedMessage
from personalization.models import PersonalizationReport
from safety.models import SafetyReport
from timeline.models import ExecutionTimeline


class ExecutionBundle(BaseModel):
    """Immutable replayable execution bundle produced by Ghost Runtime."""

    bundle_id: str = Field(..., description="Unique bundle identifier")
    execution_id: str = Field(..., description="Execution identifier")
    input_message: UnifiedMessage = Field(..., description="Original normalized message input")
    evidence_graph: EvidenceGraph = Field(..., description="Extracted evidence graph")
    execution_context: ExecutionContext = Field(..., description="Mounted execution context")
    safety_report: SafetyReport = Field(..., description="Safety evaluation report")
    personalization_report: PersonalizationReport = Field(..., description="Personalization report")
    decision_dna: DecisionDNA = Field(..., description="Compiled Decision DNA")
    timeline: ExecutionTimeline = Field(..., description="Execution telemetry timeline")
    checksum: str = Field(..., description="SHA-256 cryptographic checksum of bundle contents")
