"""JSON-backed user-aware context evaluation with no routing decisions."""

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from backend.media.models import UnifiedMessage
from evidence.models import EvidenceGraph

_ROOT = Path(__file__).resolve().parents[2] / "contexts"


class AttentionProfile(BaseModel):
    model_config = ConfigDict(frozen=True)
    interruptibility: float = 0.5
    shopping_interest: float = 0.0
    family_priority: float = 0.5
    business_priority: float = 0.5
    education_priority: float = 0.5
    health_priority: float = 0.5
    spam_tolerance: float = 0.5
    digest_preference: str = "hourly"


class ContextIntelligenceReport(BaseModel):
    model_config = ConfigDict(frozen=True)
    relationship_score: float = Field(ge=0, le=1)
    personal_relevance: float = Field(ge=0, le=1)
    historical_similarity: float = Field(ge=0, le=1)
    attention_profile: AttentionProfile
    loaded_context_objects: list[str] = Field(default_factory=list)
    ignored_context_objects: list[str] = Field(default_factory=list)
    explanations: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)


class ContextIntelligenceService:
    _RELATIONSHIPS = {"parent": 0.98, "child": 0.99, "spouse": 0.99, "teacher": 0.95, "manager": 0.9, "colleague": 0.72, "delivery": 0.45}

    def evaluate(self, message: UnifiedMessage, evidence: EvidenceGraph, user_id: str | None = None) -> ContextIntelligenceReport:
        profile, warnings = self._profile(user_id or message.receiver_id)
        text = message.normalized_text.lower()
        relation = next((score for key, score in self._RELATIONSHIPS.items() if key in message.sender_id.lower() or key in text), 0.15)
        occupation = str(profile.get("occupation", ""))
        relevance = 0.2
        explanations: list[str] = [f"relationship score {relation:.2f} from sender relationship rules"]
        if "exam" in text and ("student" in occupation.lower() or profile.get("education")):
            relevance, explanations = 0.95, ["exam evidence matches the user's education profile"]
        elif "school" in text and profile.get("children"):
            relevance, explanations = 0.99, ["school evidence matches a loaded child profile"]
        elif any(token in text for token in ("sale", "discount", "amazon")):
            relevance = 0.9 if profile.get("shopping_interests") else 0.15
            explanations = ["promotion evidence evaluated against shopping interests"]
        elif any(intent.value in {"medical", "meeting", "reminder"} for intent in evidence.intent):
            relevance, explanations = 0.7, ["intent has a deterministic personal relevance baseline"]
        attention = AttentionProfile(shopping_interest=0.9 if profile.get("shopping_interests") else 0.1, family_priority=0.95 if profile.get("children") else 0.4, education_priority=0.95 if profile.get("education") else 0.3, health_priority=0.8 if profile.get("medical_conditions") else 0.4, digest_preference=str(profile.get("notification_preferences", {}).get("digest", "hourly")))
        loaded = [f"users/{user_id or message.receiver_id}.json"]
        return ContextIntelligenceReport(relationship_score=relation, personal_relevance=relevance, historical_similarity=float(profile.get("history_score", 0.5)), attention_profile=attention, loaded_context_objects=loaded, ignored_context_objects=["calendar", "business", "groups"], explanations=explanations, warnings=warnings, confidence=0.85 if not warnings else 0.6)

    @staticmethod
    def _profile(user_id: str) -> tuple[dict[str, object], list[str]]:
        path = _ROOT / "users" / f"{user_id}.json"
        try:
            return json.loads(path.read_text(encoding="utf-8")), []
        except (OSError, json.JSONDecodeError):
            return {}, [f"context_profile_unavailable:{user_id}"]
