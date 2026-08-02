"""Configurable compilation of a DecisionMatrix into notify, digest, or mute."""

import hashlib
import json
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field

from backend.context_intelligence.service import ContextIntelligenceReport
from backend.matrix.service import DecisionMatrix
from decision.models import RoutingDecision
from evidence.models import EvidenceGraph


class CompiledRoutingDecision(BaseModel):
    model_config = ConfigDict(frozen=True)
    execution_id: str
    decision: RoutingDecision
    confidence: float = Field(ge=0, le=1)
    decision_score: float = Field(ge=0, le=1)
    routing_version: str = "1.0.0"
    decision_hash: str
    reason: str
    summary: str
    decision_matrix: DecisionMatrix
    evidence_used: list[str] = Field(default_factory=list)
    context_used: list[str] = Field(default_factory=list)
    counterfactuals: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class RoutingEngine:
    def __init__(self, config_path: Path | None = None) -> None:
        path = config_path or Path(__file__).resolve().parents[2] / "config" / "routing.yaml"
        self.config: dict[str, dict[str, float]] = yaml.safe_load(path.read_text(encoding="utf-8"))

    def compile(self, matrix: DecisionMatrix, evidence: EvidenceGraph, context: ContextIntelligenceReport) -> CompiledRoutingDecision:
        weights = self.config["weights"]
        score = (matrix.urgency_score * weights["urgency"] + matrix.personal_relevance_score * weights["relevance"] + matrix.trust_score * weights["trust"] + (1 - matrix.risk_score) * weights["risk"] + matrix.time_sensitivity_score * weights["time_sensitivity"] + matrix.actionability_score * weights["actionability"] - matrix.spam_probability * self.config["penalties"]["scam_probability"])
        score = round(max(0.0, min(1.0, score)), 3)
        thresholds = self.config["thresholds"]
        if matrix.risk_score >= self.config["penalties"]["risk_mute"] and matrix.trust_score < 0.85:
            decision, reason = RoutingDecision.MUTE, "high risk with insufficient trust"
        elif score >= thresholds["notify"]:
            decision, reason = RoutingDecision.NOTIFY, "score meets notify threshold"
        elif score >= thresholds["digest"]:
            decision, reason = RoutingDecision.DIGEST, "score meets digest threshold"
        else:
            decision, reason = RoutingDecision.MUTE, "score below digest threshold"
        counterfactuals = ["Lower urgency or relevance below the notify threshold would produce digest."] if decision is RoutingDecision.NOTIFY else ["Higher relevance and urgency could raise this to notify."]
        draft = CompiledRoutingDecision(execution_id=matrix.execution_id, decision=decision, confidence=round(0.6 + abs(score - thresholds["digest"]) * 0.3, 3), decision_score=score, decision_hash="", reason=reason, summary=f"{decision.value}: {reason}", decision_matrix=matrix, evidence_used=[*evidence.deadlines, *evidence.risk_signals, *[item.value for item in evidence.intent]], context_used=context.loaded_context_objects, counterfactuals=counterfactuals)
        encoded = json.dumps(draft.model_dump(mode="json", exclude={"decision_hash"}), sort_keys=True, separators=(",", ":"))
        return draft.model_copy(update={"decision_hash": hashlib.sha256(encoded.encode()).hexdigest()})
