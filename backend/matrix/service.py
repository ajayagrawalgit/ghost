"""Score evidence and context without emitting a routing outcome."""

import hashlib
import json

from pydantic import BaseModel, ConfigDict, Field

from backend.context_intelligence.service import ContextIntelligenceReport
from evidence.models import EvidenceGraph


class ScoreExplanation(BaseModel):
    model_config = ConfigDict(frozen=True)
    score: float = Field(ge=0, le=1)
    reason: str
    sources: list[str] = Field(default_factory=list)


class DecisionMatrix(BaseModel):
    model_config = ConfigDict(frozen=True)
    execution_id: str
    urgency_score: float = Field(ge=0, le=1)
    relationship_score: float = Field(ge=0, le=1)
    trust_score: float = Field(ge=0, le=1)
    risk_score: float = Field(ge=0, le=1)
    personal_relevance_score: float = Field(ge=0, le=1)
    time_sensitivity_score: float = Field(ge=0, le=1)
    business_importance_score: float = Field(ge=0, le=1)
    social_importance_score: float = Field(ge=0, le=1)
    actionability_score: float = Field(ge=0, le=1)
    spam_probability: float = Field(ge=0, le=1)
    confidence: float = Field(ge=0, le=1)
    explanations: dict[str, ScoreExplanation]
    warnings: list[str] = Field(default_factory=list)
    decision_hash: str


class DecisionMatrixService:
    def evaluate(self, evidence: EvidenceGraph, context: ContextIntelligenceReport, execution_id: str = "") -> DecisionMatrix:
        intents = {item.value for item in evidence.intent}
        deadline = 0.9 if any(value == "tomorrow" for value in evidence.deadlines) else 0.0
        urgency = max(deadline, 1.0 if "emergency" in intents else 0.9 if "school" in intents and deadline else 0.25 if "promotion" in intents else 0.05)
        risk = min(1.0, len(evidence.risk_signals) * 0.2)
        business = 0.8 if evidence.money or any(value in intents for value in ("payment", "delivery")) else 0.0
        social = 0.85 if "social" in intents or evidence.social_signals else 0.0
        action = min(1.0, len(evidence.action_items) * 0.4 + (0.4 if evidence.money else 0.0))
        spam = min(1.0, risk + (0.25 if "promotion" in intents else 0.0))
        trust = round(max(0.05, 1.0 - risk - (0.15 if spam else 0)), 3)
        values = {"urgency_score": urgency, "relationship_score": context.relationship_score, "trust_score": trust, "risk_score": risk, "personal_relevance_score": context.personal_relevance, "time_sensitivity_score": deadline, "business_importance_score": business, "social_importance_score": social, "actionability_score": action, "spam_probability": spam}
        explanations = {key: ScoreExplanation(score=value, reason="deterministic evidence and context rule", sources=[*evidence.risk_signals, *evidence.deadlines]) for key, value in values.items()}
        draft = DecisionMatrix(execution_id=execution_id or evidence.message_id, **values, confidence=0.85, explanations=explanations, decision_hash="")
        encoded = json.dumps(draft.model_dump(mode="json", exclude={"decision_hash"}), sort_keys=True, separators=(",", ":"))
        return draft.model_copy(update={"decision_hash": hashlib.sha256(encoded.encode()).hexdigest()})
