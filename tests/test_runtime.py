"""Integration tests for Ghost Runtime orchestration, determinism, and zero-LLM replay."""

from decision.models import RoutingDecision
from media.models import MediaMetadata, MediaType
from runtime.orchestrator import GhostRuntime
from runtime.stubs import (
    StubAnalyticsEngine,
    StubContextMountEngine,
    StubContextResolver,
    StubDecisionCompiler,
    StubEvidenceExtractor,
    StubMediaNormalizer,
    StubPersonalizationEngine,
    StubPolicyEngine,
    StubReplayEngine,
    StubSafetyEngine,
)


def create_test_runtime() -> tuple[GhostRuntime, StubAnalyticsEngine]:
    analytics = StubAnalyticsEngine()
    rt = GhostRuntime(
        normalizer=StubMediaNormalizer(),
        extractor=StubEvidenceExtractor(),
        resolver=StubContextResolver(),
        mounter=StubContextMountEngine(),
        safety_engine=StubSafetyEngine(),
        personalization_engine=StubPersonalizationEngine(),
        policy_engine=StubPolicyEngine(),
        compiler=StubDecisionCompiler(),
        analytics_engine=analytics,
    )
    return rt, analytics


def test_pipeline_execution_success() -> None:
    rt, analytics = create_test_runtime()
    metadata = MediaMetadata(
        source_app="WhatsApp",
        sender_id="usr_teacher_01",
        sender_name="Math Teacher",
    )
    bundle = rt.execute_pipeline(
        raw_text="Urgent math assignment deadline tomorrow!",
        media_type=MediaType.TEXT,
        metadata=metadata,
        user_id="usr_parent",
    )

    assert bundle.decision_dna.decision == RoutingDecision.NOTIFY
    assert bundle.checksum is not None
    assert len(bundle.timeline.events) == 7
    assert analytics.get_metrics().total_executions == 1


def test_zero_llm_replay_determinism() -> None:
    rt, _ = create_test_runtime()
    metadata = MediaMetadata(
        source_app="Email",
        sender_id="usr_friend",
        sender_name="John Doe",
    )
    bundle = rt.execute_pipeline(
        raw_text="Hey let's grab coffee this weekend",
        media_type=MediaType.TEXT,
        metadata=metadata,
        user_id="usr_alice",
    )

    replay_engine = StubReplayEngine()
    replayed_dna = replay_engine.replay(bundle)

    assert replayed_dna.decision == bundle.decision_dna.decision
    assert replayed_dna.confidence == bundle.decision_dna.confidence
    assert replayed_dna.context_objects_used == bundle.decision_dna.context_objects_used
