"""Evidence graph and entity extraction models."""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class EntityType(str, Enum):
    """Types of extracted named entities."""

    PERSON = "person"
    ORGANIZATION = "organization"
    DATE = "date"
    TIME = "time"
    MONEY = "money"
    LOCATION = "location"
    DEADLINE = "deadline"
    MENTION = "mention"
    EMAIL = "email"
    PHONE = "phone"
    URL = "url"
    INVOICE = "invoice"
    ORDER = "order"
    TRACKING = "tracking"


class RiskCategory(str, Enum):
    """Categorized risk types."""

    SPAM = "spam"
    SCAM = "scam"
    SPOOFING = "spoofing"
    FRAUD = "fraud"
    UNSAFE_LINK = "unsafe_link"
    UNSAFE_QR = "unsafe_qr"
    FINANCIAL_RISK = "financial_risk"
    NONE = "none"


class NamedEntity(BaseModel):
    """Extracted named entity item."""

    text: str = Field(..., description="Entity raw string")
    entity_type: EntityType = Field(..., description="Entity classification")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Extraction confidence")
    attributes: dict[str, str] = Field(default_factory=dict, description="Additional entity metadata")


class UrgencyIndicator(BaseModel):
    """Detected indicator of temporal or situational urgency."""

    signal: str = Field(..., description="Trigger phrase or signal word")
    score: float = Field(..., ge=0.0, le=1.0, description="Urgency weight")
    reasoning_tag: str = Field(..., description="Deterministic category key")


class RiskIndicator(BaseModel):
    """Detected risk signal in payload."""

    category: RiskCategory = Field(..., description="Risk taxonomy category")
    score: float = Field(..., ge=0.0, le=1.0, description="Risk weight")
    description: str = Field(..., description="Explanation of detected risk")


class EvidenceNode(BaseModel):
    """Node in the Evidence Graph representing a fact or entity."""

    id: str = Field(..., description="Node unique identifier")
    label: str = Field(..., description="Display label")
    node_type: str = Field(..., description="Node taxonomy type")
    metadata: dict[str, str] = Field(default_factory=dict, description="Node attributes")


class EvidenceEdge(BaseModel):
    """Directed relation edge in Evidence Graph."""

    source_id: str = Field(..., description="Source node ID")
    target_id: str = Field(..., description="Target node ID")
    relation: str = Field(..., description="Edge relation label e.g. TRUSTS, MENTIONS, HAS_DEADLINE")
    weight: float = Field(default=1.0, ge=0.0, le=1.0, description="Relation weight")


class IntentType(str, Enum):
    REMINDER = "reminder"
    PAYMENT = "payment"
    MEETING = "meeting"
    SCHOOL = "school"
    MEDICAL = "medical"
    EMERGENCY = "emergency"
    PROMOTION = "promotion"
    ADVERTISEMENT = "advertisement"
    SOCIAL = "social"
    PERSONAL = "personal"
    DELIVERY = "delivery"
    OTP = "otp"
    VERIFICATION = "verification"
    SCAM = "scam"
    UNKNOWN = "unknown"


class TemporalFact(BaseModel):
    """A source phrase and its resolution against the message timestamp."""

    model_config = ConfigDict(frozen=True)
    original_text: str
    resolved_at: datetime | None = None
    confidence: float = Field(ge=0.0, le=1.0)


class ActionItem(BaseModel):
    """Explicit action fact; priority is descriptive, not a routing decision."""

    model_config = ConfigDict(frozen=True)
    text: str
    priority: str = "normal"
    deadline: TemporalFact | None = None
    confidence: float = Field(ge=0.0, le=1.0)


class EvidenceGraph(BaseModel):
    """Complete Evidence Graph containing extracted facts and relationships."""

    nodes: list[EvidenceNode] = Field(default_factory=list, description="Graph nodes")
    edges: list[EvidenceEdge] = Field(default_factory=list, description="Graph edges")
    entities: list[NamedEntity] = Field(default_factory=list, description="Extracted entities")
    urgency_indicators: list[UrgencyIndicator] = Field(default_factory=list, description="Urgency signals")
    risk_indicators: list[RiskIndicator] = Field(default_factory=list, description="Risk signals")
    deadlines: list[str] = Field(default_factory=list, description="Extracted deadlines")
    money_amounts: list[str] = Field(default_factory=list, description="Extracted financial amounts")
    mentions: list[str] = Field(default_factory=list, description="Extracted mentions")
    relationships: list[EvidenceEdge] = Field(default_factory=list)
    events: list[str] = Field(default_factory=list)
    money: list[str] = Field(default_factory=list)
    contacts: list[str] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)
    organizations: list[str] = Field(default_factory=list)
    intent: list[IntentType] = Field(default_factory=list)
    urgency_signals: list[str] = Field(default_factory=list)
    risk_signals: list[str] = Field(default_factory=list)
    business_signals: list[str] = Field(default_factory=list)
    social_signals: list[str] = Field(default_factory=list)
    action_items: list[ActionItem] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    warnings: list[str] = Field(default_factory=list)
    extraction_metadata: dict[str, Any] = Field(default_factory=dict)
    model_config = ConfigDict(frozen=True)
    model_config = ConfigDict(frozen=True)
    model_config = ConfigDict(frozen=True)
    model_config = ConfigDict(frozen=True)
    model_config = ConfigDict(frozen=True)
    model_config = ConfigDict(frozen=True)

    graph_id: str = ""
    execution_id: str = ""
    message_id: str = ""
    created_at: datetime | None = None
    checksum: str = ""
