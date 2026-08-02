"""Deterministic evaluation, benchmarking, and judge-report services.

These services consume completed routing results; they never participate in
routing, evidence extraction, or policy selection.
"""

from __future__ import annotations

from collections import Counter
from statistics import median

from pydantic import BaseModel, ConfigDict, Field

from decision.models import RoutingDecision

LABELS = tuple(item.value for item in RoutingDecision)


class EvaluationRow(BaseModel):
    """One completed prediction, optionally paired with ground truth."""

    text: str = ""
    predicted: RoutingDecision
    actual: RoutingDecision | None = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    duration_ms: float = Field(default=0.0, ge=0.0)
    media_latency_ms: float = Field(default=0.0, ge=0.0)
    evidence_latency_ms: float = Field(default=0.0, ge=0.0)
    context_latency_ms: float = Field(default=0.0, ge=0.0)
    routing_latency_ms: float = Field(default=0.0, ge=0.0)
    score: float | None = Field(default=None, ge=0.0, le=1.0)


class ClassMetrics(BaseModel):
    model_config = ConfigDict(frozen=True)
    precision: float
    recall: float
    f1: float
    support: int


class BenchmarkReport(BaseModel):
    model_config = ConfigDict(frozen=True)
    average_ms: float = 0.0
    median_ms: float = 0.0
    p95_ms: float = 0.0
    p99_ms: float = 0.0
    messages_per_second: float = 0.0
    ocr_latency_ms: float = 0.0
    evidence_latency_ms: float = 0.0
    context_latency_ms: float = 0.0
    routing_latency_ms: float = 0.0
    total_latency_ms: float = 0.0


class ErrorAnalysisReport(BaseModel):
    model_config = ConfigDict(frozen=True)
    most_common_mistakes: list[str] = Field(default_factory=list)
    most_confused_classes: list[str] = Field(default_factory=list)
    average_confidence_of_mistakes: float = 0.0
    average_confidence_of_correct_predictions: float = 0.0
    failure_examples: list[str] = Field(default_factory=list)
    false_notify: int = 0
    false_digest: int = 0
    false_mute: int = 0


class ThresholdSuggestion(BaseModel):
    model_config = ConfigDict(frozen=True)
    current_threshold: float
    suggested_threshold: float | None = None
    expected_accuracy_impact: float = 0.0
    explanation: str


class ThresholdAnalysisReport(BaseModel):
    model_config = ConfigDict(frozen=True)
    notify: ThresholdSuggestion
    digest: ThresholdSuggestion
    auto_modified: bool = False


class EvaluationReport(BaseModel):
    model_config = ConfigDict(frozen=True)
    total: int
    evaluated: int
    accuracy: float = 0.0
    precision: dict[str, float] = Field(default_factory=dict)
    recall: dict[str, float] = Field(default_factory=dict)
    f1: dict[str, float] = Field(default_factory=dict)
    class_metrics: dict[str, ClassMetrics] = Field(default_factory=dict)
    macro_f1: float = 0.0
    weighted_f1: float = 0.0
    confusion_matrix: dict[str, dict[str, int]] = Field(default_factory=dict)
    prediction_distribution: dict[str, int] = Field(default_factory=dict)
    average_confidence: float = 0.0
    benchmark: BenchmarkReport = Field(default_factory=BenchmarkReport)
    error_analysis: ErrorAnalysisReport = Field(default_factory=ErrorAnalysisReport)
    thresholds: ThresholdAnalysisReport
    error_examples: list[str] = Field(default_factory=list)


def _rounded(value: float) -> float:
    return round(value, 4)


def _percentile(values: list[float], percentile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    position = (len(ordered) - 1) * percentile
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


class MetricsService:
    """Computes label metrics from an actual-by-predicted matrix."""

    def calculate(self, matrix: dict[str, dict[str, int]]) -> tuple[dict[str, ClassMetrics], float, float, float]:
        metrics: dict[str, ClassMetrics] = {}
        correct = 0
        evaluated = 0
        for label in LABELS:
            true_positive = matrix[label][label]
            false_positive = sum(matrix[actual][label] for actual in LABELS if actual != label)
            false_negative = sum(matrix[label][predicted] for predicted in LABELS if predicted != label)
            support = sum(matrix[label].values())
            precision = true_positive / (true_positive + false_positive) if true_positive + false_positive else 0.0
            recall = true_positive / (true_positive + false_negative) if true_positive + false_negative else 0.0
            f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
            metrics[label] = ClassMetrics(
                precision=_rounded(precision), recall=_rounded(recall), f1=_rounded(f1), support=support
            )
            correct += true_positive
            evaluated += support
        accuracy = _rounded(correct / evaluated) if evaluated else 0.0
        macro_f1 = _rounded(sum(item.f1 for item in metrics.values()) / len(LABELS))
        weighted_f1 = (
            _rounded(sum(item.f1 * item.support for item in metrics.values()) / evaluated) if evaluated else 0.0
        )
        return metrics, accuracy, macro_f1, weighted_f1


class ConfusionMatrixService:
    """Builds a stable actual-by-predicted confusion matrix."""

    def build(self, rows: list[EvaluationRow]) -> dict[str, dict[str, int]]:
        matrix = {actual: {predicted: 0 for predicted in LABELS} for actual in LABELS}
        for row in rows:
            if row.actual is not None:
                matrix[row.actual.value][row.predicted.value] += 1
        return matrix


class BenchmarkService:
    """Summarizes completed execution timings without timing the evaluator itself."""

    def benchmark(self, rows: list[EvaluationRow]) -> BenchmarkReport:
        durations = [row.duration_ms for row in rows]
        average = sum(durations) / len(durations) if durations else 0.0
        return BenchmarkReport(
            average_ms=round(average, 3),
            median_ms=round(median(durations), 3) if durations else 0.0,
            p95_ms=round(_percentile(durations, 0.95), 3),
            p99_ms=round(_percentile(durations, 0.99), 3),
            messages_per_second=round(1000 / average, 3) if average else 0.0,
            ocr_latency_ms=self._average(rows, "media_latency_ms"),
            evidence_latency_ms=self._average(rows, "evidence_latency_ms"),
            context_latency_ms=self._average(rows, "context_latency_ms"),
            routing_latency_ms=self._average(rows, "routing_latency_ms"),
            total_latency_ms=round(average, 3),
        )

    @staticmethod
    def _average(rows: list[EvaluationRow], field: str) -> float:
        return round(sum(float(getattr(row, field)) for row in rows) / len(rows), 3) if rows else 0.0


class ErrorAnalysisService:
    """Explains mistakes using observable prediction and label data."""

    def analyze(self, rows: list[EvaluationRow]) -> ErrorAnalysisReport:
        evaluated = [row for row in rows if row.actual is not None]
        mistakes = [row for row in evaluated if row.actual != row.predicted]
        correct = [row for row in evaluated if row.actual == row.predicted]
        pairs = Counter(f"{row.actual.value} → {row.predicted.value}" for row in mistakes if row.actual is not None)
        examples = [
            f"expected {row.actual.value}, predicted {row.predicted.value}: {row.text}"
            for row in mistakes[:10]
            if row.actual
        ]
        return ErrorAnalysisReport(
            most_common_mistakes=[pair for pair, _ in pairs.most_common(5)],
            most_confused_classes=[pair for pair, _ in pairs.most_common(3)],
            average_confidence_of_mistakes=(
                _rounded(sum(row.confidence for row in mistakes) / len(mistakes)) if mistakes else 0.0
            ),
            average_confidence_of_correct_predictions=(
                _rounded(sum(row.confidence for row in correct) / len(correct)) if correct else 0.0
            ),
            failure_examples=examples,
            false_notify=sum(row.predicted is RoutingDecision.NOTIFY for row in mistakes),
            false_digest=sum(row.predicted is RoutingDecision.DIGEST for row in mistakes),
            false_mute=sum(row.predicted is RoutingDecision.MUTE for row in mistakes),
        )


class ThresholdOptimizer:
    """Suggests score cutoffs from labelled data; it never changes configuration."""

    def analyze(self, rows: list[EvaluationRow]) -> ThresholdAnalysisReport:
        scored = [row for row in rows if row.actual is not None and row.score is not None]
        return ThresholdAnalysisReport(
            notify=self._suggest(scored, RoutingDecision.NOTIFY, 0.70),
            digest=self._suggest(scored, RoutingDecision.DIGEST, 0.35),
        )

    def _suggest(self, rows: list[EvaluationRow], label: RoutingDecision, current: float) -> ThresholdSuggestion:
        if not rows:
            return ThresholdSuggestion(
                current_threshold=current,
                explanation="No labelled decision scores supplied; configuration is unchanged.",
            )
        candidates = sorted({current, *(row.score for row in rows if row.score is not None)})
        baseline = self._binary_accuracy(rows, label, current)
        candidate, best = max(
            ((value, self._binary_accuracy(rows, label, value)) for value in candidates), key=lambda item: item[1]
        )
        return ThresholdSuggestion(
            current_threshold=current,
            suggested_threshold=round(candidate, 4),
            expected_accuracy_impact=_rounded(best - baseline),
            explanation="Suggestion is derived from labelled scores only; Ghost does not auto-modify routing thresholds.",
        )

    @staticmethod
    def _binary_accuracy(rows: list[EvaluationRow], label: RoutingDecision, threshold: float) -> float:
        correct = sum(((row.score or 0.0) >= threshold) == (row.actual is label) for row in rows)
        return correct / len(rows)


class EvaluationService:
    """Composes deterministic metric, benchmark, error, and threshold reports."""

    def __init__(self) -> None:
        self.metrics = MetricsService()
        self.confusion = ConfusionMatrixService()
        self.benchmarks = BenchmarkService()
        self.errors = ErrorAnalysisService()
        self.thresholds = ThresholdOptimizer()

    def evaluate(self, rows: list[EvaluationRow]) -> EvaluationReport:
        matrix = self.confusion.build(rows)
        class_metrics, accuracy, macro_f1, weighted_f1 = self.metrics.calculate(matrix)
        distribution = {label: sum(row.predicted.value == label for row in rows) for label in LABELS}
        errors = self.errors.analyze(rows)
        return EvaluationReport(
            total=len(rows),
            evaluated=sum(row.actual is not None for row in rows),
            accuracy=accuracy,
            precision={label: item.precision for label, item in class_metrics.items()},
            recall={label: item.recall for label, item in class_metrics.items()},
            f1={label: item.f1 for label, item in class_metrics.items()},
            class_metrics=class_metrics,
            macro_f1=macro_f1,
            weighted_f1=weighted_f1,
            confusion_matrix=matrix,
            prediction_distribution=distribution,
            average_confidence=_rounded(sum(row.confidence for row in rows) / len(rows)) if rows else 0.0,
            benchmark=self.benchmarks.benchmark(rows),
            error_analysis=errors,
            thresholds=self.thresholds.analyze(rows),
            error_examples=errors.failure_examples,
        )
