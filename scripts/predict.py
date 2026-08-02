"""CLI: read ``dataset/messages.csv`` → write ``output.csv``.

Usage
-----

.. code:: bash

    python -m scripts.predict --dataset dataset --out output.csv
    python -m scripts.predict --dataset tests/fixtures/dataset --out /tmp/out.csv --no-media

The command loads the full dataset once, then streams every row of
``messages.csv`` through :class:`router.pipeline.RouterPipeline` and
writes the required output shape.
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

from router.dataset import Dataset
from router.pipeline import PipelineConfig, RouterPipeline


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Message Notification Router — batch predictor")
    parser.add_argument("--dataset", type=Path, default=Path("dataset"), help="Path to the dataset directory")
    parser.add_argument("--out", type=Path, default=Path("output.csv"), help="Output CSV path")
    parser.add_argument("--top-k", type=int, default=3, help="Historical evidence top-k")
    parser.add_argument("--ocr", type=str, default="tesseract", help="OCR engine name")
    parser.add_argument("--stt", type=str, default="faster_whisper", help="STT engine name")
    parser.add_argument("--no-media", action="store_true", help="Skip image/voice analysis")
    parser.add_argument("--no-vlm", action="store_true", help="Skip local Ollama VLM captions")
    parser.add_argument(
        "--no-calibration",
        action="store_true",
        help="Skip sample_messages.csv-driven calibration",
    )
    parser.add_argument(
        "--no-reasoner",
        action="store_true",
        help="Emit algorithmic reason instead of natural-language reason",
    )
    parser.add_argument("--sort", action="store_true", help="Sort output.csv by message_id (byte-stable)")
    parser.add_argument(
        "--llm-tiebreak",
        action="store_true",
        help="Use local Ollama to disambiguate tight classifier margins (cached, offline-tolerant)",
    )
    parser.add_argument(
        "--llm-margin",
        type=float,
        default=0.10,
        help="Top-1 vs top-2 score margin below which the LLM tiebreaker is queried",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=("DEBUG", "INFO", "WARNING", "ERROR"),
        help="Logger level",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    logging.basicConfig(
        level=args.log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logger = logging.getLogger("scripts.predict")

    if not args.dataset.is_dir():
        logger.error("dataset directory not found: %s", args.dataset)
        return 2

    logger.info("loading dataset from %s", args.dataset)
    start = time.perf_counter()
    dataset = Dataset.load(args.dataset)
    logger.info(
        "loaded messages=%d users=%d groups=%d businesses=%d history=%d in %.2fs",
        len(dataset.messages),
        len(dataset.users),
        len(dataset.groups),
        len(dataset.businesses),
        len(dataset._history_all),
        time.perf_counter() - start,
    )

    config = PipelineConfig(
        enable_media=not args.no_media,
        enable_vlm=not args.no_vlm,
        enable_calibration=not args.no_calibration,
        enable_reasoner=not args.no_reasoner,
        enable_llm_tiebreak=args.llm_tiebreak,
        llm_margin=args.llm_margin,
        top_k_evidence=args.top_k,
        ocr_engine=args.ocr,
        stt_engine=args.stt,
    )
    pipeline = RouterPipeline(dataset, config)

    if pipeline.calibration is not None:
        cal = pipeline.calibration
        logger.info(
            "calibration active: notify=%.2f digest=%.2f type_acc=%.2f action_acc=%.2f (n=%d)",
            cal.notify_threshold,
            cal.digest_threshold,
            cal.type_accuracy,
            cal.action_accuracy,
            cal.sample_size,
        )

    predict_start = time.perf_counter()
    written = pipeline.write_output(args.out, sort_by_message_id=args.sort)
    logger.info(
        "wrote %d predictions to %s in %.2fs",
        written,
        args.out,
        time.perf_counter() - predict_start,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
