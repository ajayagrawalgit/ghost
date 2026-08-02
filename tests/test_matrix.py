from backend.context_intelligence.service import AttentionProfile, ContextIntelligenceReport
from backend.matrix.service import DecisionMatrixService
from evidence.models import EvidenceGraph, IntentType


def test_matrix_is_deterministic() -> None:
    context = ContextIntelligenceReport(relationship_score=0.9, personal_relevance=0.95, historical_similarity=0.5, attention_profile=AttentionProfile(), confidence=0.9)
    evidence = EvidenceGraph(message_id="x", intent=[IntentType.SCHOOL], deadlines=["tomorrow"])
    first = DecisionMatrixService().evaluate(evidence, context)
    assert first.decision_hash == DecisionMatrixService().evaluate(evidence, context).decision_hash
    assert first.urgency_score == 0.9
