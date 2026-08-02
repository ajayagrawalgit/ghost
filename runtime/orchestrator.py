"""Ghost Runtime orchestrator - the core heart of notification execution."""

import time
import uuid

from analytics.contracts import IAnalyticsEngine
from bundles.models import ExecutionBundle
from bundles.utils import compute_bundle_checksum
from compiler.contracts import IDecisionCompiler
from context.contracts import IContextMountEngine, IContextResolver
from context.models import ExecutionContext
from decision.models import DecisionDNA
from evidence.contracts import IEvidenceExtractor
from evidence.models import EvidenceGraph
from media.contracts import IMediaNormalizer
from media.models import MediaMetadata, MediaType, UnifiedMessage
from personalization.contracts import IPersonalizationEngine
from personalization.models import PersonalizationReport
from policy.contracts import IPolicyEngine
from safety.contracts import ISafetyEngine
from safety.models import SafetyReport
from timeline.models import ExecutionTimeline, TimelineEvent


class GhostRuntime:
    """Ghost Execution Runtime Orchestrator.

    Executes evidence extraction, context mounting, safety checking, personalization evaluation,
    policy execution, decision compilation, and bundle production deterministically.
    """

    def __init__(
        self,
        normalizer: IMediaNormalizer,
        extractor: IEvidenceExtractor,
        resolver: IContextResolver,
        mounter: IContextMountEngine,
        safety_engine: ISafetyEngine,
        personalization_engine: IPersonalizationEngine,
        policy_engine: IPolicyEngine,
        compiler: IDecisionCompiler,
        analytics_engine: IAnalyticsEngine | None = None,
    ) -> None:
        self.normalizer = normalizer
        self.extractor = extractor
        self.resolver = resolver
        self.mounter = mounter
        self.safety_engine = safety_engine
        self.personalization_engine = personalization_engine
        self.policy_engine = policy_engine
        self.compiler = compiler
        self.analytics_engine = analytics_engine

    def execute_pipeline(
        self,
        raw_text: str,
        media_type: MediaType,
        metadata: MediaMetadata,
        user_id: str,
        ocr_text: str | None = None,
        stt_text: str | None = None,
        correlation_id: str | None = None,
    ) -> ExecutionBundle:
        """Run complete Ghost execution runtime pipeline."""
        exec_id = f"exec_{uuid.uuid4().hex[:12]}"
        corr_id = correlation_id or f"corr_{uuid.uuid4().hex[:12]}"

        events: list[TimelineEvent] = []
        pipeline_start = time.perf_counter()

        # Step 1: Media Normalization
        t0 = time.perf_counter()
        message: UnifiedMessage = self.normalizer.normalize(
            raw_text=raw_text,
            media_type=media_type,
            metadata=metadata,
            ocr_text=ocr_text,
            stt_text=stt_text,
        )
        events.append(
            TimelineEvent(
                event_id=f"evt_{len(events)+1}",
                stage="media_normalization",
                component=self.normalizer.__class__.__name__,
                duration_ms=round((time.perf_counter() - t0) * 1000, 3),
            )
        )

        # Step 2: Evidence Extraction
        t0 = time.perf_counter()
        evidence: EvidenceGraph = self.extractor.extract_evidence(message)
        events.append(
            TimelineEvent(
                event_id=f"evt_{len(events)+1}",
                stage="evidence_extraction",
                component=self.extractor.__class__.__name__,
                duration_ms=round((time.perf_counter() - t0) * 1000, 3),
            )
        )

        # Step 3: Context Resolution & Mounting
        t0 = time.perf_counter()
        candidate_context = self.resolver.resolve_context(
            user_id=user_id,
            sender_id=metadata.sender_id,
            source_app=metadata.source_app,
        )
        context: ExecutionContext = self.mounter.mount_context(
            candidate_context=candidate_context,
            message=message,
            evidence=evidence,
        )
        events.append(
            TimelineEvent(
                event_id=f"evt_{len(events)+1}",
                stage="context_mounting",
                component=self.mounter.__class__.__name__,
                duration_ms=round((time.perf_counter() - t0) * 1000, 3),
            )
        )

        # Step 4: Safety Engine
        t0 = time.perf_counter()
        safety: SafetyReport = self.safety_engine.evaluate_safety(
            message=message,
            evidence=evidence,
            context=context,
        )
        events.append(
            TimelineEvent(
                event_id=f"evt_{len(events)+1}",
                stage="safety_evaluation",
                component=self.safety_engine.__class__.__name__,
                duration_ms=round((time.perf_counter() - t0) * 1000, 3),
            )
        )

        # Step 5: Personalization Engine
        t0 = time.perf_counter()
        personalization: PersonalizationReport = self.personalization_engine.evaluate_personalization(
            message=message,
            evidence=evidence,
            context=context,
        )
        events.append(
            TimelineEvent(
                event_id=f"evt_{len(events)+1}",
                stage="personalization_evaluation",
                component=self.personalization_engine.__class__.__name__,
                duration_ms=round((time.perf_counter() - t0) * 1000, 3),
            )
        )

        # Step 6: Policy Engine
        t0 = time.perf_counter()
        policy_results = self.policy_engine.evaluate_policies(
            message=message,
            evidence=evidence,
            safety=safety,
            context=context,
        )
        events.append(
            TimelineEvent(
                event_id=f"evt_{len(events)+1}",
                stage="policy_evaluation",
                component=self.policy_engine.__class__.__name__,
                duration_ms=round((time.perf_counter() - t0) * 1000, 3),
            )
        )

        # Step 7: Decision Compiler
        t0 = time.perf_counter()
        decision_dna: DecisionDNA = self.compiler.compile_decision(
            evidence=evidence,
            safety=safety,
            context=context,
            personalization=personalization,
            policy_results=policy_results,
            execution_id=exec_id,
        )
        events.append(
            TimelineEvent(
                event_id=f"evt_{len(events)+1}",
                stage="decision_compilation",
                component=self.compiler.__class__.__name__,
                duration_ms=round((time.perf_counter() - t0) * 1000, 3),
            )
        )

        total_ms = round((time.perf_counter() - pipeline_start) * 1000, 3)
        timeline = ExecutionTimeline(
            execution_id=exec_id,
            correlation_id=corr_id,
            events=events,
            total_duration_ms=total_ms,
        )

        raw_bundle = {
            "bundle_id": f"bun_{exec_id}",
            "execution_id": exec_id,
            "input_message": message.model_dump(mode="json"),
            "evidence_graph": evidence.model_dump(mode="json"),
            "execution_context": context.model_dump(mode="json"),
            "safety_report": safety.model_dump(mode="json"),
            "personalization_report": personalization.model_dump(mode="json"),
            "decision_dna": decision_dna.model_dump(mode="json"),
            "timeline": timeline.model_dump(mode="json"),
        }
        checksum = compute_bundle_checksum(raw_bundle)

        bundle = ExecutionBundle(
            bundle_id=f"bun_{exec_id}",
            execution_id=exec_id,
            input_message=message,
            evidence_graph=evidence,
            execution_context=context,
            safety_report=safety,
            personalization_report=personalization,
            decision_dna=decision_dna,
            timeline=timeline,
            checksum=checksum,
        )

        if self.analytics_engine is not None:
            self.analytics_engine.record_execution(bundle)

        return bundle
