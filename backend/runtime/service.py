"""Deterministic orchestration of media, evidence, context, safety and decision stages."""

import hashlib
import json
import logging
import re
import time
from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field

from backend.context_intelligence.service import ContextIntelligenceService
from backend.evidence.services import EvidenceExtractionEngine
from backend.media.models import UnifiedMessage
from backend.media.services import MediaUnderstandingEngine
from backend.runtime.ollama import OllamaNarrationService
from decision.models import RoutingDecision
from evidence.models import EvidenceGraph

logger = logging.getLogger("ghost.runtime")
CRITICAL_WINDOW = re.compile(r"\b(?:in|next)\s+([1-9]|[12]\d|30)\s*(?:m|min|mins|minute|minutes)\b", re.IGNORECASE)


class StageReport(BaseModel):
    model_config = ConfigDict(frozen=True)
    stage: str
    duration_ms: float
    status: str = "completed"


class ExecutionResult(BaseModel):
    model_config = ConfigDict(frozen=True)
    execution_id: str
    started_at: datetime
    completed_at: datetime
    duration_ms: float
    decision: RoutingDecision
    confidence: float = Field(ge=0, le=1)
    reason: str
    evidence_graph: EvidenceGraph
    context_used: dict[str, object]
    safety_report: dict[str, object]
    personalization_report: dict[str, object]
    timeline: list[StageReport]
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    execution_hash: str
    local_model_summary: str | None = None


class GhostRuntimeService:
    """Orchestrates subsystem outputs; its only decision logic is delegated scoring."""

    def __init__(self) -> None:
        self.media = MediaUnderstandingEngine()
        self.evidence = EvidenceExtractionEngine()
        self.context_intelligence = ContextIntelligenceService()
        self.ollama = OllamaNarrationService()

    async def execute_text(self, text: str, user_id: str = "student", sender_id: str = "unknown") -> ExecutionResult:
        logger.info("execution started user_id=%s sender_id=%s chars=%d", user_id, sender_id, len(text))
        started = datetime.now(UTC)
        clock = time.perf_counter()
        timeline: list[StageReport] = []
        step = time.perf_counter()
        message = await self.media.parse(text=text, sender_id=sender_id, receiver_id=user_id, conversation_id=user_id)
        timeline.append(StageReport(stage="media", duration_ms=self._ms(step)))
        step = time.perf_counter()
        evidence = self.evidence.extract(message)
        timeline.append(StageReport(stage="evidence", duration_ms=self._ms(step)))
        local_model_summary = await self.ollama.summarize_evidence(evidence)
        step = time.perf_counter()
        context_report = self.context_intelligence.evaluate(message, evidence, user_id)
        context = context_report.model_dump(mode="json")
        timeline.append(StageReport(stage="context", duration_ms=self._ms(step)))
        step = time.perf_counter()
        risks = evidence.risk_signals
        safety = {"risk_signals": risks, "risk_score": min(1.0, len(risks) * 0.2), "is_safe": not risks}
        timeline.append(StageReport(stage="safety", duration_ms=self._ms(step)))
        step = time.perf_counter()
        importance = context_report.personal_relevance
        personalization = {"importance": importance, "relationship": context_report.relationship_score}
        timeline.append(StageReport(stage="personalization", duration_ms=self._ms(step)))
        step = time.perf_counter()
        critical_deadline = next((deadline for deadline in evidence.deadlines if CRITICAL_WINDOW.search(deadline)), None)
        urgency = 0.8 if critical_deadline else 0.25 if evidence.deadlines else 0.0
        score = importance + urgency - float(safety["risk_score"])
        decision = RoutingDecision.MUTE if risks else RoutingDecision.NOTIFY if score >= 0.75 else RoutingDecision.DIGEST
        urgency_reason = f"critical_deadline={critical_deadline}" if critical_deadline else "no_critical_deadline"
        reason = f"importance={importance:.2f}; urgency={urgency:.2f}; risk={float(safety['risk_score']):.2f}; {urgency_reason}"
        timeline.append(StageReport(stage="decision", duration_ms=self._ms(step)))
        completed = datetime.now(UTC)
        execution_id = hashlib.sha256(f"{message.checksum}:{user_id}".encode()).hexdigest()[:24]
        payload = {"execution_id": execution_id, "decision": decision.value, "evidence": evidence.checksum, "context": context, "safety": safety}
        result = ExecutionResult(
            execution_id=execution_id,
            started_at=started,
            completed_at=completed,
            duration_ms=self._ms(clock),
            decision=decision,
            confidence=round(min(0.95, 0.55 + abs(score - 0.5) * 0.4), 3),
            reason=reason,
            evidence_graph=evidence,
            context_used=context,
            safety_report=safety,
            personalization_report=personalization,
            timeline=timeline,
            execution_hash=hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest(),
            local_model_summary=local_model_summary,
        )
        logger.info(
            "execution completed id=%s decision=%s confidence=%.3f duration_ms=%.3f",
            result.execution_id,
            result.decision.value,
            result.confidence,
            result.duration_ms,
        )
        return result

    @staticmethod
    def _ms(started: float) -> float:
        return round((time.perf_counter() - started) * 1000, 3)
