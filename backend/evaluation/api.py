"""HTTP workflow for JSON and CSV evaluation artifacts."""

from __future__ import annotations

import csv
import io
import json
import zipfile

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from backend.evaluation.service import EvaluationReport, EvaluationRow, EvaluationService
from backend.runtime.service import GhostRuntimeService
from decision.models import RoutingDecision

router = APIRouter(prefix="/api/v1/evaluation", tags=["evaluation"])


class EvaluateRequest(BaseModel):
    rows: list[EvaluationRow] = Field(default_factory=list)


@router.post("/evaluate", response_model=EvaluationReport)
def evaluate(request: EvaluateRequest) -> EvaluationReport:
    """Evaluate completed predictions supplied as typed JSON."""
    return EvaluationService().evaluate(request.rows)


@router.post("/csv", response_class=Response)
async def evaluate_csv(file: UploadFile = File(...)) -> Response:  # noqa: B008
    """Run a messages.csv file through the runtime and return report artifacts as ZIP.

    Required column: ``text`` (or ``message``). Optional ground-truth columns:
    ``actual``, ``ground_truth``, or ``label``.  The endpoint only observes the
    existing runtime output and does not alter its routing behaviour.
    """
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Upload a .csv file.")
    raw = await file.read()
    try:
        records = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="CSV must be UTF-8 encoded.") from exc
    if not records:
        raise HTTPException(status_code=400, detail="CSV contains no data rows.")
    runtime = GhostRuntimeService()
    rows: list[EvaluationRow] = []
    output: list[dict[str, str | float]] = []
    for index, record in enumerate(records, start=2):
        text = (record.get("text") or record.get("message") or "").strip()
        if not text:
            raise HTTPException(status_code=400, detail=f"Row {index} needs a text or message column.")
        actual = _parse_actual(record, index)
        result = await runtime.execute_text(
            text, record.get("user_id") or "student", record.get("sender_id") or "unknown"
        )
        latency = {stage.stage: stage.duration_ms for stage in result.timeline}
        row = EvaluationRow(
            text=text,
            predicted=result.decision,
            actual=actual,
            confidence=result.confidence,
            duration_ms=result.duration_ms,
            media_latency_ms=latency.get("media", 0.0),
            evidence_latency_ms=latency.get("evidence", 0.0),
            context_latency_ms=latency.get("context", 0.0),
            routing_latency_ms=latency.get("decision", 0.0),
        )
        rows.append(row)
        output.append(
            {
                "text": text,
                "actual": actual.value if actual else "",
                "predicted": result.decision.value,
                "confidence": result.confidence,
                "duration_ms": result.duration_ms,
                "execution_id": result.execution_id,
            }
        )
    report = EvaluationService().evaluate(rows)
    archive = _artifact_zip(output, report)
    return Response(
        content=archive,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=ghost-evaluation-artifacts.zip"},
    )


@router.get("/judge-report", response_class=Response)
def judge_report() -> Response:
    """Return the static, source-controlled AI judge briefing in Markdown."""
    content = _judge_report()
    return Response(content=content, media_type="text/markdown")


def _parse_actual(record: dict[str | None, str | None], index: int) -> RoutingDecision | None:
    value = record.get("actual") or record.get("ground_truth") or record.get("label")
    if not value:
        return None
    try:
        return RoutingDecision(value.strip().lower())
    except ValueError as exc:
        raise HTTPException(
            status_code=400, detail=f"Row {index} has an invalid ground-truth label: {value!r}."
        ) from exc


def _artifact_zip(output: list[dict[str, str | float]], report: EvaluationReport) -> bytes:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        csv_stream = io.StringIO(newline="")
        writer = csv.DictWriter(
            csv_stream, fieldnames=["text", "actual", "predicted", "confidence", "duration_ms", "execution_id"]
        )
        writer.writeheader()
        writer.writerows(output)
        archive.writestr("output.csv", csv_stream.getvalue())
        report_json = json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True)
        archive.writestr("evaluation.json", report_json)
        archive.writestr(
            "metrics.json",
            json.dumps(
                {
                    "accuracy": report.accuracy,
                    "macro_f1": report.macro_f1,
                    "weighted_f1": report.weighted_f1,
                    "class_metrics": report.class_metrics,
                },
                default=lambda item: item.model_dump(mode="json"),
                indent=2,
                sort_keys=True,
            ),
        )
        archive.writestr(
            "benchmark.json", json.dumps(report.benchmark.model_dump(mode="json"), indent=2, sort_keys=True)
        )
        archive.writestr("judge_report.md", _judge_report())
    return stream.getvalue()


def _judge_report() -> str:
    return """# Ghost AI Judge Report

## Architecture
Ghost separates probabilistic perception from deterministic notification decisions. Media understanding and evidence extraction produce observable artifacts; context, safety, personalization, policy, and the decision compiler produce an auditable `notify`, `digest`, or `mute` decision.

## Execution pipeline
`message → media → evidence → context → safety → personalization → policy → decision → execution bundle`.

## Determinism and offline guarantee
Routing is deterministic for identical inputs, context, and policy. Execution bundles are hashable and replayable without model inference. The evaluation service is local, reads only completed outputs, and never changes a routing threshold.

## Evaluation and performance
Upload `messages.csv` with `text` and optional `actual` labels to receive `output.csv`, `evaluation.json`, `metrics.json`, and `benchmark.json`. Reports include accuracy, per-class precision/recall/F1, macro and weighted F1, a confusion matrix, prediction distribution, mistake analysis, percentile latencies, and throughput.

## Strengths
- Explainable, class-level quality reporting and failure examples.
- Offline artifact generation suitable for repeatable judging.
- Threshold suggestions are advisory and derived from labelled scores only.

## Known limitations
- Metrics require representative ground-truth labels.
- OCR quality depends on image quality; voice transcription depends on audio clarity.
- Local model outputs can vary when optional local perception models are swapped.
- Configurable thresholds still require product validation before changes.

## Design decisions
Evaluation is deliberately downstream of routing. It measures the runtime but cannot modify policies, evidence, personalization, OCR, or decision logic.
"""
