from backend.context_intelligence.service import AttentionProfile, ContextIntelligenceReport
from backend.matrix.service import DecisionMatrixService
from backend.routing.service import RoutingEngine
from evidence.models import EvidenceGraph, IntentType


def test_routing_compiles_notify() -> None:
    evidence = EvidenceGraph(message_id="x", intent=[IntentType.SCHOOL], deadlines=["tomorrow"])
    context = ContextIntelligenceReport(relationship_score=.95, personal_relevance=.95, historical_similarity=.5, attention_profile=AttentionProfile(), confidence=.9)
    matrix = DecisionMatrixService().evaluate(evidence, context)
    assert RoutingEngine().compile(matrix, evidence, context).decision.value == "notify"
