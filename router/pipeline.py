"""End-to-end router pipeline.

The :class:`RouterPipeline` takes a preloaded :class:`Dataset` and,
message-by-message, produces one :class:`~router.schema.OutputRow` with
the exact ``output.csv`` shape the brief requires.

Optional:

* If ``sample_messages.csv`` is present in the dataset, a
  :class:`~router.calibration.Calibrator` learns policy thresholds and
  per-label biases before predicting. This is a huge accuracy lever on
  scored labels while keeping the pipeline fully deterministic.
* If ``enable_reasoner`` is true (default), the ``reason`` column is a
  human-readable sentence rather than a raw score dump.
"""

from __future__ import annotations

import csv
import logging
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

from router.calibration import (
    CalibratedClassifier,
    CalibratedPolicyEngine,
    CalibrationResult,
    Calibrator,
)
from router.classifier import ClassificationResult, MessageTypeClassifier
from router.dataset import Dataset
from router.features import build_feature_bundle
from router.llm_disambig import LLMDisambiguator
from router.media import MediaResolver
from router.policy import PolicyEngine
from router.reasoner import generate as generate_reason
from router.retrieval import HistoryRetriever
from router.safety import SafetyEngine
from router.schema import OUTPUT_COLUMNS, MessageRow, OutputRow

logger = logging.getLogger("router.pipeline")


@dataclass
class PipelineConfig:
    """User-configurable knobs. All optional."""

    enable_media: bool = True
    enable_vlm: bool = True
    enable_calibration: bool = False
    enable_reasoner: bool = True
    enable_llm_tiebreak: bool = False
    llm_margin: float = 0.10
    top_k_evidence: int = 3
    ocr_engine: str = "tesseract"
    stt_engine: str = "faster_whisper"


class RouterPipeline:
    def __init__(self, dataset: Dataset, config: PipelineConfig | None = None) -> None:
        self.dataset = dataset
        self.config = config or PipelineConfig()
        self._media = (
            MediaResolver(
                dataset.base_dir,
                images=dataset.images,
                voices=dataset.voices,
                ocr_engine_name=self.config.ocr_engine,
                stt_engine_name=self.config.stt_engine,
            )
            if self.config.enable_media
            else None
        )
        self._retriever = HistoryRetriever(dataset, top_k=self.config.top_k_evidence)
        self._safety = SafetyEngine()

        calibration: CalibrationResult | None = None
        if self.config.enable_calibration:
            calibration = Calibrator(dataset).calibrate()
        self.calibration = calibration
        self._classifier: MessageTypeClassifier = (
            CalibratedClassifier(calibration) if calibration else MessageTypeClassifier()
        )
        self._policy: PolicyEngine = (
            CalibratedPolicyEngine(calibration) if calibration else PolicyEngine()
        )
        self._llm_tiebreak: LLMDisambiguator | None = (
            LLMDisambiguator(dataset.base_dir / ".router_cache", margin=self.config.llm_margin)
            if self.config.enable_llm_tiebreak
            else None
        )

    # ------------------------------------------------------------------

    def process(self, message: MessageRow) -> OutputRow:
        media = self._media.analyse(message) if self._media else None
        history = self._retriever.retrieve(message)
        bundle = build_feature_bundle(message, self.dataset, media, history)
        safety = self._safety.evaluate(bundle)
        classification = self._classifier.classify(bundle, safety)
        if self._llm_tiebreak is not None:
            refined = self._llm_tiebreak.maybe_relabel(bundle, classification)
            if refined is not None and refined is not classification.message_type:
                logger.info(
                    "llm_tiebreak flipped %s: %s -> %s",
                    message.message_id,
                    classification.message_type.value,
                    refined.value,
                )
                classification = ClassificationResult(
                    message_type=refined,
                    scores=classification.scores,
                    top_signals=(*classification.top_signals, "llm_tiebreak"),
                )
        decision = self._policy.decide(bundle, safety, classification)

        evidence_ids = ";".join(history.similar_message_ids) if history.similar_message_ids else "none"
        reason: str
        if self.config.enable_reasoner:
            reason = generate_reason(bundle, safety, classification, decision)
        else:
            reason = decision.reason
        return OutputRow(
            message_id=message.message_id,
            action=decision.action.value,
            message_type=decision.message_type.value,
            reason=reason,
            confidence=decision.confidence,
            evidence_message_ids=evidence_ids,
        )

    def process_all(self, messages: Iterable[MessageRow] | None = None) -> Iterator[OutputRow]:
        for message in messages if messages is not None else self.dataset.messages:
            try:
                yield self.process(message)
            except Exception as exc:
                logger.exception("row failed message_id=%s error=%s", message.message_id, exc)
                yield OutputRow(
                    message_id=message.message_id,
                    action="mute",
                    message_type="unknown",
                    reason=f"pipeline error: {type(exc).__name__}",
                    confidence=0.55,
                    evidence_message_ids="none",
                )

    def write_output(
        self,
        path: Path | str,
        messages: Iterable[MessageRow] | None = None,
        *,
        sort_by_message_id: bool = False,
    ) -> int:
        """Write ``output.csv`` in the required column order. Return row count.

        When ``sort_by_message_id`` is True the emitted rows are sorted by
        ``message_id``. This is helpful for byte-stable diffs but the
        submission spec doesn't require it, so it's off by default so the
        output row order mirrors ``messages.csv``.
        """
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        rows = list(self.process_all(messages))
        if sort_by_message_id:
            rows.sort(key=lambda item: item.message_id)
        with destination.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(OUTPUT_COLUMNS))
            writer.writeheader()
            for row in rows:
                writer.writerow(
                    {
                        "message_id": row.message_id,
                        "action": row.action,
                        "message_type": row.message_type,
                        "reason": row.reason,
                        "confidence": f"{round(row.confidence, 3):.3f}",
                        "evidence_message_ids": row.evidence_message_ids,
                    }
                )
        logger.info("wrote %d rows to %s (calibrated=%s)", len(rows), destination, bool(self.calibration))
        return len(rows)
