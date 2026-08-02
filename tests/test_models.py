"""Unit tests for Ghost domain models, checksums, and validation."""

from bundles.utils import compute_bundle_checksum
from decision.models import DecisionDNA, RoutingDecision
from media.models import MediaMetadata, MediaType, UnifiedMessage


def test_routing_decision_values() -> None:
    assert RoutingDecision.NOTIFY.value == "notify"
    assert RoutingDecision.DIGEST.value == "digest"
    assert RoutingDecision.MUTE.value == "mute"


def test_decision_dna_instantiation() -> None:
    dna = DecisionDNA(
        decision=RoutingDecision.NOTIFY,
        confidence=0.95,
        urgency=0.9,
        trust=0.98,
        risk=0.02,
        personal_relevance=0.92,
        attention_cost=0.5,
        delay_cost=0.85,
        context_objects_used=["user.profile"],
        execution_hash="test_hash_123",
    )
    assert dna.decision == RoutingDecision.NOTIFY
    assert dna.confidence == 0.95
    assert dna.compiler_version == "1.0.0"


def test_bundle_checksum_determinism() -> None:
    dict1 = {"a": 1, "b": "test", "nested": {"x": [1, 2, 3]}}
    dict2 = {"b": "test", "a": 1, "nested": {"x": [1, 2, 3]}}

    hash1 = compute_bundle_checksum(dict1)
    hash2 = compute_bundle_checksum(dict2)

    assert hash1 == hash2
    assert len(hash1) == 64


def test_unified_message_construction() -> None:
    meta = MediaMetadata(
        source_app="Slack",
        sender_id="usr_teacher_123",
        sender_name="Mrs. Gable (Teacher)",
    )
    msg = UnifiedMessage(
        id="msg_123",
        media_type=MediaType.TEXT,
        content_text="Tomorrow is the science project deadline for your child.",
        normalized_text="Tomorrow is the science project deadline for your child.",
        metadata=meta,
    )
    assert msg.media_type == MediaType.TEXT
    assert msg.metadata.source_app == "Slack"
