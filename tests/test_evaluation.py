from backend.evaluation.service import EvaluationRow, EvaluationService
from decision.models import RoutingDecision


def test_evaluation_metrics() -> None:
    report = EvaluationService().evaluate([EvaluationRow(predicted=RoutingDecision.NOTIFY, actual=RoutingDecision.NOTIFY, duration_ms=10), EvaluationRow(predicted=RoutingDecision.MUTE, actual=RoutingDecision.DIGEST, duration_ms=20)])
    assert report.accuracy == 0.5
    assert report.confusion_matrix['digest']['mute'] == 1
