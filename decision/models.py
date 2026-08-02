"""Decision models and enums for Ghost runtime."""

from datetime import UTC, datetime
from enum import Enum

from pydantic import BaseModel, Field


class RoutingDecision(str, Enum):
    """Deterministic routing decision outcomes."""

    NOTIFY = "notify"
    DIGEST = "digest"
    MUTE = "mute"


class DecisionDNA(BaseModel):
    """Immutable cryptographic Decision DNA generated for every execution."""

    decision: RoutingDecision = Field(..., description="Computed routing decision")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Decision confidence score")
    urgency: float = Field(..., ge=0.0, le=1.0, description="Computed urgency score")
    trust: float = Field(..., ge=0.0, le=1.0, description="Sender and payload trust score")
    risk: float = Field(..., ge=0.0, le=1.0, description="Overall risk and scam score")
    personal_relevance: float = Field(..., ge=0.0, le=1.0, description="Personal relevance score")
    attention_cost: float = Field(..., ge=0.0, le=1.0, description="Attention interruption cost")
    delay_cost: float = Field(..., ge=0.0, le=1.0, description="Cost of delaying notification")
    context_objects_used: list[str] = Field(default_factory=list, description="Keys of mounted context objects used")
    execution_hash: str = Field(..., description="SHA-256 hash of execution bundle")
    compiler_version: str = Field(default="1.0.0", description="Version of Decision Compiler")
    runtime_version: str = Field(default="1.0.0", description="Version of Ghost Runtime")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="Execution timestamp",
    )
