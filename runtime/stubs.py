"""Default stub implementations of subsystem contracts for Phase 1 architecture."""

import hashlib
from datetime import UTC, datetime

from analytics.contracts import IAnalyticsEngine
from analytics.models import AnalyticsMetrics
from bundles.models import ExecutionBundle
from compiler.contracts import IDecisionCompiler
from context.contracts import IContextMountEngine, IContextResolver
from context.models import (
    BusinessContext,
    CalendarEvent,
    ExecutionContext,
    GroupContext,
    UserProfile,
)
from decision.models import DecisionDNA, RoutingDecision
from evidence.contracts import IEvidenceExtractor
from evidence.models import (
    EntityType,
    EvidenceEdge,
    EvidenceGraph,
    EvidenceNode,
    NamedEntity,
    UrgencyIndicator,
)
from media.contracts import IMediaNormalizer, IOCREngine, ISTTEngine
from media.models import MediaMetadata, MediaType, UnifiedMessage
from personalization.contracts import IPersonalizationEngine
from personalization.models import PersonalizationReport
from policy.contracts import IPolicyEngine
from policy.models import PolicyResultSet, PolicyRule
from replay.contracts import IReplayEngine
from safety.contracts import ISafetyEngine
from safety.models import SafetyReport


class StubOCREngine(IOCREngine):
    """Stub OCR Engine implementation for Phase 1."""

    async def extract_text(self, image_bytes: bytes) -> str:
        return "[OCR Stub] Extracted text content"


class StubSTTEngine(ISTTEngine):
    """Stub Speech-to-Text Engine implementation for Phase 1."""

    async def transcribe(self, audio_bytes: bytes) -> str:
        return "[STT Stub] Audio transcription content"


class StubMediaNormalizer(IMediaNormalizer):
    """Stub Media Normalizer for Phase 1."""

    def normalize(
        self,
        raw_text: str,
        media_type: MediaType,
        metadata: MediaMetadata,
        ocr_text: str | None = None,
        stt_text: str | None = None,
    ) -> UnifiedMessage:
        combined = raw_text
        if ocr_text:
            combined += f" {ocr_text}"
        if stt_text:
            combined += f" {stt_text}"

        return UnifiedMessage(
            id=f"msg_{int(datetime.now(UTC).timestamp())}",
            media_type=media_type,
            content_text=raw_text,
            ocr_extracted_text=ocr_text,
            stt_transcription=stt_text,
            detected_language="en",
            normalized_text=combined.strip(),
            metadata=metadata,
        )


class StubEvidenceExtractor(IEvidenceExtractor):
    """Stub Evidence Extractor producing structured EvidenceGraph for Phase 1."""

    def extract_evidence(self, message: UnifiedMessage) -> EvidenceGraph:
        nodes = [
            EvidenceNode(
                id="n1",
                label=message.metadata.sender_name,
                node_type="Sender",
                metadata={"sender_id": message.metadata.sender_id},
            ),
            EvidenceNode(
                id="n2",
                label="Trust Score",
                node_type="Trust",
                metadata={"value": "0.9"},
            ),
        ]
        edges = [
            EvidenceEdge(
                source_id="n1",
                target_id="n2",
                relation="HAS_TRUST",
                weight=0.9,
            )
        ]
        entities = [
            NamedEntity(
                text=message.metadata.sender_name,
                entity_type=EntityType.PERSON,
                confidence=0.95,
            )
        ]
        return EvidenceGraph(
            nodes=nodes,
            edges=edges,
            entities=entities,
            urgency_indicators=[
                UrgencyIndicator(
                    signal="urgent",
                    score=0.7 if "urgent" in message.normalized_text.lower() else 0.2,
                    reasoning_tag="KEYWORD_MATCH",
                )
            ],
            risk_indicators=[],
            deadlines=["tomorrow"] if "tomorrow" in message.normalized_text.lower() else [],
            money_amounts=[],
            mentions=[message.metadata.sender_name],
        )


class StubContextResolver(IContextResolver):
    """Stub Context Resolver for Phase 1."""

    def resolve_context(self, user_id: str, sender_id: str, source_app: str) -> ExecutionContext:
        user = UserProfile(
            user_id=user_id,
            name="Alice Smith",
            dnd_active=False,
            priority_contacts=[sender_id],
        )
        business = BusinessContext(
            organization_id="org_ghost",
            working_hours_active=True,
        )
        group = GroupContext(
            group_id="grp_dev",
            group_name="Dev Team",
            is_muted=False,
        )
        calendar = [
            CalendarEvent(
                event_id="cal_1",
                title="Focus Block",
                start_time=datetime.now(UTC),
                end_time=datetime.now(UTC),
                is_busy=True,
            )
        ]
        return ExecutionContext(
            execution_id="cand_exec",
            user=user,
            business=business,
            group=group,
            active_calendar_events=calendar,
            mounted_object_keys=[
                "user.profile",
                "business.context",
                "group.context",
                "calendar.focus_block",
            ],
        )


class StubContextMountEngine(IContextMountEngine):
    """Stub Context Mount Engine selecting necessary context keys for execution."""

    def mount_context(
        self,
        candidate_context: ExecutionContext,
        message: UnifiedMessage,
        evidence: EvidenceGraph,
    ) -> ExecutionContext:
        # Mount selective keys
        mounted_keys = ["user.profile"]
        if candidate_context.business and candidate_context.business.working_hours_active:
            mounted_keys.append("business.context")
        if candidate_context.group and not candidate_context.group.is_muted:
            mounted_keys.append("group.context")

        return ExecutionContext(
            execution_id=candidate_context.execution_id,
            user=candidate_context.user,
            business=candidate_context.business,
            group=candidate_context.group,
            active_calendar_events=candidate_context.active_calendar_events,
            mounted_object_keys=mounted_keys,
        )


class StubSafetyEngine(ISafetyEngine):
    """Stub Safety Engine for Phase 1."""

    def evaluate_safety(
        self,
        message: UnifiedMessage,
        evidence: EvidenceGraph,
        context: ExecutionContext,
    ) -> SafetyReport:
        has_risk = any(r.score > 0.8 for r in evidence.risk_indicators)
        return SafetyReport(
            is_safe=not has_risk,
            overall_risk_score=0.1 if not has_risk else 0.85,
            detected_risks=evidence.risk_indicators,
            unsafe_links=[],
            unsafe_qr_codes=[],
            spoofing_detected=False,
            fraud_suspected=False,
            financial_risk_score=0.0,
        )


class StubPersonalizationEngine(IPersonalizationEngine):
    """Stub Personalization Engine for Phase 1."""

    def evaluate_personalization(
        self,
        message: UnifiedMessage,
        evidence: EvidenceGraph,
        context: ExecutionContext,
    ) -> PersonalizationReport:
        is_priority = message.metadata.sender_id in context.user.priority_contacts
        strength = 0.95 if is_priority else 0.4
        return PersonalizationReport(
            relationship_strength=strength,
            historical_importance=0.8 if is_priority else 0.3,
            reading_pattern_score=0.75,
            digest_frequency="hourly",
            personal_relevance_score=strength,
        )


class StubPolicyEngine(IPolicyEngine):
    """Stub deterministic Policy Engine for Phase 1."""

    def evaluate_policies(
        self,
        message: UnifiedMessage,
        evidence: EvidenceGraph,
        safety: SafetyReport,
        context: ExecutionContext,
    ) -> PolicyResultSet:
        triggered: list[PolicyRule] = []
        override: RoutingDecision | None = None

        if context.group and context.group.is_muted:
            override = RoutingDecision.MUTE
            triggered.append(
                PolicyRule(
                    rule_id="pol_muted_channel",
                    name="Channel Muted Override",
                    condition_expression="group.is_muted == True",
                    target_decision=RoutingDecision.MUTE,
                )
            )

        policy_bytes = json_format_stub(triggered, override)
        p_hash = hashlib.sha256(policy_bytes.encode()).hexdigest()

        return PolicyResultSet(
            triggered_rules=triggered,
            override_decision=override,
            policy_hash=p_hash,
        )


def json_format_stub(rules: list[PolicyRule], override: RoutingDecision | None) -> str:
    return f"{len(rules)}:{override}"


class StubDecisionCompiler(IDecisionCompiler):
    """Stub Decision Compiler implementing deterministic decision algorithm for Phase 1."""

    def compile_decision(
        self,
        evidence: EvidenceGraph,
        safety: SafetyReport,
        context: ExecutionContext,
        personalization: PersonalizationReport,
        policy_results: PolicyResultSet,
        execution_id: str,
    ) -> DecisionDNA:
        if policy_results.override_decision is not None:
            decision = policy_results.override_decision
        elif not safety.is_safe:
            decision = RoutingDecision.MUTE
        elif personalization.personal_relevance_score > 0.7 or any(u.score > 0.6 for u in evidence.urgency_indicators):
            decision = RoutingDecision.NOTIFY
        elif personalization.personal_relevance_score > 0.3:
            decision = RoutingDecision.DIGEST
        else:
            decision = RoutingDecision.MUTE

        exec_hash = hashlib.sha256(f"{execution_id}:{decision}:{context.mounted_object_keys}".encode()).hexdigest()

        return DecisionDNA(
            decision=decision,
            confidence=0.92,
            urgency=0.8 if any(u.score > 0.5 for u in evidence.urgency_indicators) else 0.2,
            trust=0.95 if safety.is_safe else 0.1,
            risk=safety.overall_risk_score,
            personal_relevance=personalization.personal_relevance_score,
            attention_cost=0.4 if decision == RoutingDecision.NOTIFY else 0.1,
            delay_cost=0.8 if decision == RoutingDecision.NOTIFY else 0.2,
            context_objects_used=context.mounted_object_keys,
            execution_hash=exec_hash,
            compiler_version="1.0.0",
            runtime_version="1.0.0",
            timestamp=datetime.now(UTC),
        )


class StubReplayEngine(IReplayEngine):
    """Stub Replay Engine implementing zero-LLM deterministic replay."""

    def replay(self, bundle: ExecutionBundle) -> DecisionDNA:
        compiler = StubDecisionCompiler()
        policy_engine = StubPolicyEngine()

        policy_results = policy_engine.evaluate_policies(
            message=bundle.input_message,
            evidence=bundle.evidence_graph,
            safety=bundle.safety_report,
            context=bundle.execution_context,
        )

        return compiler.compile_decision(
            evidence=bundle.evidence_graph,
            safety=bundle.safety_report,
            context=bundle.execution_context,
            personalization=bundle.personalization_report,
            policy_results=policy_results,
            execution_id=bundle.execution_id,
        )


class StubAnalyticsEngine(IAnalyticsEngine):
    """Stub in-memory analytics engine for Phase 1."""

    def __init__(self) -> None:
        self._bundles: list[ExecutionBundle] = []
        self._replays: int = 0

    def record_execution(self, bundle: ExecutionBundle) -> None:
        self._bundles.append(bundle)

    def record_replay(self) -> None:
        self._replays += 1

    def get_metrics(self) -> AnalyticsMetrics:
        total = len(self._bundles)
        if total == 0:
            return AnalyticsMetrics()

        n_cnt = sum(1 for b in self._bundles if b.decision_dna.decision == RoutingDecision.NOTIFY)
        d_cnt = sum(1 for b in self._bundles if b.decision_dna.decision == RoutingDecision.DIGEST)
        m_cnt = sum(1 for b in self._bundles if b.decision_dna.decision == RoutingDecision.MUTE)
        avg_conf = sum(b.decision_dna.confidence for b in self._bundles) / total

        return AnalyticsMetrics(
            total_executions=total,
            notify_count=n_cnt,
            digest_count=d_cnt,
            mute_count=m_cnt,
            notify_rate=n_cnt / total,
            digest_rate=d_cnt / total,
            mute_rate=m_cnt / total,
            average_confidence=round(avg_conf, 4),
            top_context_objects=["user.profile", "business.context", "group.context"],
            top_scam_signals=["phishing_link_domain", "urgency_mismatch"],
            replay_count=self._replays,
        )
