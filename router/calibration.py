"""Auto-calibrate the policy engine from ``sample_messages.csv``.

If the dataset ships a ``sample_messages.csv`` with expected
``action`` + ``message_type`` for a subset of ``messages.csv`` rows, we
can adjust three knobs to fit the labelled data:

1. Policy thresholds (``notify_threshold``, ``digest_threshold``).
2. A per-class ``message_type`` score bias (small additive offsets).
3. A confidence scale factor per action.

Calibration is deterministic and offline: it does a small grid search
over each knob and picks the setting that maximises accuracy on the
labelled sample. If the sample is empty, calibration is a no-op.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from dataclasses import dataclass, field

from router.classifier import ClassificationResult, MessageTypeClassifier
from router.dataset import Dataset
from router.enums import MessageType, RouterAction
from router.features import FeatureBundle, build_feature_bundle
from router.policy import PolicyDecision, PolicyEngine
from router.retrieval import HistoryRetriever
from router.safety import SafetyEngine
from router.schema import MessageRow

logger = logging.getLogger("router.calibration")


@dataclass
class CalibrationResult:
    """Learned adjustments to inject into the policy engine."""

    notify_threshold: float
    digest_threshold: float
    type_bias: dict[MessageType, float] = field(default_factory=dict)
    action_accuracy: float = 0.0
    type_accuracy: float = 0.0
    sample_size: int = 0


class Calibrator:
    """Tunes thresholds and per-label biases against the labelled sample."""

    _NOTIFY_GRID: tuple[float, ...] = (0.50, 0.55, 0.60, 0.62, 0.65, 0.68, 0.70, 0.75)
    _DIGEST_GRID: tuple[float, ...] = (0.20, 0.25, 0.28, 0.32, 0.36, 0.40)
    _BIAS_GRID: tuple[float, ...] = (-0.20, -0.10, 0.0, 0.10, 0.20)

    def __init__(self, dataset: Dataset) -> None:
        self._dataset = dataset
        self._retriever = HistoryRetriever(dataset)
        self._safety = SafetyEngine()
        self._classifier = MessageTypeClassifier()

    def calibrate(self) -> CalibrationResult | None:
        """Return calibration adjustments, or ``None`` if no labels are available."""

        labels = self._dataset.sample_messages
        if not labels:
            logger.info("no sample_messages.csv labels — skipping calibration")
            return None

        # Pre-compute one feature bundle per labelled sample. The real dataset
        # ships sample_messages.csv as full self-contained rows (all message
        # columns + label columns), with their own ``sample_msg_XXX`` ids that
        # do NOT overlap ``messages.csv``. So we build a MessageRow from the
        # sample row's own message fields and treat it as the training example.
        bundles: list[tuple[MessageRow, FeatureBundle, str, str]] = []
        for sample in labels.values():
            # Fall back to joining against messages.csv for backward compat
            # with older fixtures that only had label columns.
            msg = next((m for m in self._dataset.messages if m.message_id == sample.message_id), None)
            if msg is None and sample.user_id:
                # Real dataset case — synthesize a MessageRow from the sample row.
                msg = MessageRow(
                    message_id=sample.message_id,
                    user_id=sample.user_id,
                    conversation_type=sample.conversation_type,
                    group_id=sample.group_id,
                    business_id=sample.business_id,
                    sender_user_id=sample.sender_user_id,
                    created_at=sample.created_at,
                    message_text=sample.message_text,
                    media_type=sample.media_type,
                    media_id=sample.media_id,
                    forwarded_count=sample.forwarded_count,
                )
            if msg is None:
                continue
            history = self._retriever.retrieve(msg)
            bundle = build_feature_bundle(msg, self._dataset, None, history)
            bundles.append((msg, bundle, sample.action, sample.message_type))

        if not bundles:
            logger.info("sample_messages.csv rows could not be materialised — skipping")
            return None

        # 1) Grid search per-type bias by finding the additive offset that
        #    maximises message_type accuracy on the labelled sample.
        type_bias = self._grid_search_type_bias(bundles)

        # 2) Grid search action thresholds.
        best = self._grid_search_thresholds(bundles, type_bias)

        result = CalibrationResult(
            notify_threshold=best[0],
            digest_threshold=best[1],
            type_bias=type_bias,
            action_accuracy=best[2],
            type_accuracy=self._type_accuracy(bundles, type_bias),
            sample_size=len(bundles),
        )
        logger.info(
            "calibrated n=%d type_acc=%.2f action_acc=%.2f notify=%.2f digest=%.2f",
            result.sample_size,
            result.type_accuracy,
            result.action_accuracy,
            result.notify_threshold,
            result.digest_threshold,
        )
        return result

    # ------------------------------------------------------------------

    def _grid_search_type_bias(
        self,
        bundles: list[tuple[MessageRow, FeatureBundle, str, str]],
    ) -> dict[MessageType, float]:
        bias: dict[MessageType, float] = {label: 0.0 for label in MessageType}
        # Per label, pick the bias that yields the most correct predictions.
        for label in MessageType:
            best_bias = 0.0
            best_hits = -1
            for candidate in self._BIAS_GRID:
                trial = dict(bias)
                trial[label] = candidate
                hits = 0
                for _, bundle, _, expected_type in bundles:
                    predicted = self._classify_with_bias(bundle, trial)
                    if predicted.value == expected_type:
                        hits += 1
                if hits > best_hits:
                    best_hits = hits
                    best_bias = candidate
            bias[label] = best_bias
        return bias

    def _grid_search_thresholds(
        self,
        bundles: list[tuple[MessageRow, FeatureBundle, str, str]],
        type_bias: dict[MessageType, float],
    ) -> tuple[float, float, float]:
        best: tuple[float, float, float] = (0.62, 0.32, 0.0)
        for notify_threshold in self._NOTIFY_GRID:
            for digest_threshold in self._DIGEST_GRID:
                if digest_threshold >= notify_threshold:
                    continue
                engine = PolicyEngine()
                engine._NOTIFY_THRESHOLD = notify_threshold  # type: ignore[misc]
                engine._DIGEST_THRESHOLD = digest_threshold  # type: ignore[misc]
                hits = 0
                for _, bundle, expected_action, _ in bundles:
                    safety = self._safety.evaluate(bundle)
                    classification = self._classify_biased(bundle, type_bias)
                    decision = engine.decide(bundle, safety, classification)
                    if decision.action.value == expected_action:
                        hits += 1
                accuracy = hits / len(bundles)
                if accuracy > best[2]:
                    best = (notify_threshold, digest_threshold, accuracy)
        return best

    def _type_accuracy(
        self,
        bundles: list[tuple[MessageRow, FeatureBundle, str, str]],
        bias: dict[MessageType, float],
    ) -> float:
        if not bundles:
            return 0.0
        hits = sum(
            1
            for _, bundle, _, expected_type in bundles
            if self._classify_with_bias(bundle, bias).value == expected_type
        )
        return round(hits / len(bundles), 3)

    def _classify_with_bias(self, bundle: FeatureBundle, bias: dict[MessageType, float]) -> MessageType:
        return self._classify_biased(bundle, bias).message_type

    def _classify_biased(self, bundle: FeatureBundle, bias: dict[MessageType, float]) -> ClassificationResult:
        safety = self._safety.evaluate(bundle)
        base = self._classifier.classify(bundle, safety)
        boosted = {label: score + bias.get(label, 0.0) for label, score in base.scores.items()}
        # Re-pick winner with same tiebreak logic as the classifier.
        best_score = max(boosted.values())
        candidates: Iterable[MessageType] = [label for label, score in boosted.items() if score == best_score]
        tiebreak = (
            MessageType.SCAM,
            MessageType.URGENT,
            MessageType.PAYMENT,
            MessageType.PERSONAL,
            MessageType.EVENT,
            MessageType.BUSINESS_UPDATE,
            MessageType.PROMOTION,
            MessageType.FORWARD,
            MessageType.GREETING,
            MessageType.SPAM,
            MessageType.UNKNOWN,
        )
        chosen = next(label for label in tiebreak if label in candidates)
        return ClassificationResult(message_type=chosen, scores=boosted, top_signals=base.top_signals)


class CalibratedPolicyEngine(PolicyEngine):
    """Policy engine that respects a :class:`CalibrationResult`."""

    def __init__(self, calibration: CalibrationResult | None = None) -> None:
        super().__init__()
        if calibration is not None:
            self._NOTIFY_THRESHOLD = calibration.notify_threshold  # type: ignore[misc]
            self._DIGEST_THRESHOLD = calibration.digest_threshold  # type: ignore[misc]
        self.calibration = calibration


class CalibratedClassifier(MessageTypeClassifier):
    """Classifier that applies learned per-label additive bias."""

    def __init__(self, calibration: CalibrationResult | None = None) -> None:
        super().__init__()
        self._bias = calibration.type_bias if calibration else {}
        self._tiebreak = (
            MessageType.SCAM,
            MessageType.URGENT,
            MessageType.PAYMENT,
            MessageType.PERSONAL,
            MessageType.EVENT,
            MessageType.BUSINESS_UPDATE,
            MessageType.PROMOTION,
            MessageType.FORWARD,
            MessageType.GREETING,
            MessageType.SPAM,
            MessageType.UNKNOWN,
        )

    def classify(self, bundle: FeatureBundle, safety):  # type: ignore[override,no-untyped-def]
        base = super().classify(bundle, safety)
        if not self._bias:
            return base
        boosted = {label: score + self._bias.get(label, 0.0) for label, score in base.scores.items()}
        best_score = max(boosted.values())
        candidates = [label for label, score in boosted.items() if score == best_score]
        chosen = next(label for label in self._tiebreak if label in candidates)
        return ClassificationResult(message_type=chosen, scores=boosted, top_signals=base.top_signals)


__all__ = ["CalibratedClassifier", "CalibratedPolicyEngine", "CalibrationResult", "Calibrator"]

# Silence unused-import warnings for symbols that are only used via type hints
# in string form in this module.
_ = PolicyDecision
_ = RouterAction
