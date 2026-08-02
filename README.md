# Ghost — Message Notification Router

> Every notification is executed before it is delivered.

Ghost is a local-first, deterministic notification execution runtime. It solves a simple but difficult problem: deciding whether an interruption deserves immediate attention without delegating that decision to an opaque model.

## Reproducing `output.csv` for the WhatsApp router brief

The `router/` package consumes the competition dataset directly and emits `output.csv` in the exact required shape (`message_id,action,message_type,reason,confidence,evidence_message_ids`).

```bash
python -m pip install -e ".[dev]"
python -m scripts.predict --dataset dataset --out output.csv
```

Options:
- `--no-media` — skip OCR/STT/VLM (fastest; still correct for text messages).
- `--top-k N` — number of historical evidence ids per row (default 3).
- `--ocr {tesseract,easyocr,mock}` and `--stt {faster_whisper,whisper,mock}`.

Build the submission bundle (`code.zip`, `output.csv`, `APPROACH.md`) with:

```bash
python -m scripts.build_submission --out submission
```

See [docs/APPROACH.md](docs/APPROACH.md) for the judge-facing description of the router pipeline. See [tests/test_router_pipeline.py](tests/test_router_pipeline.py) for the fixture that verifies every action/type/evidence assignment against ground truth.

## What is different

Models may help turn media into evidence. They never choose `notify`, `digest`, or `mute`. Ghost computes routing from evidence, context, safety, personalization, and policy, then emits an auditable Decision DNA and replayable execution bundle.

## Architecture

```text
Message → Media → Evidence → Context → Safety/Personalization → Policy → Decision DNA
                                                              ↓
                                                   Evaluation & Benchmarks
```

The pipeline is deterministic for identical inputs, context, and policy. It runs locally, stores no mandatory cloud dependency, and can replay completed bundles without invoking model inference.

## Run the demo

```bash
python -m pip install -e ".[dev]"
uvicorn backend.app.main:app --reload --port 8000
```

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`. Use Mission Control for an execution walkthrough, Replay Engine for deterministic re-execution, and Evaluation for judge-ready benchmarking. Docker users can run `docker-compose up --build`.

## Evaluation workflow

Create a UTF-8 `messages.csv` with a `text` column and, where ground truth exists, an `actual` column using `notify`, `digest`, or `mute`.

```csv
text,actual
"School project is due tomorrow",notify
"Weekend store promotion",digest
"Verify your password now at this link",mute
```

Upload it in **Evaluation** or `POST` it as multipart form data to `/api/v1/evaluation/csv`. Ghost runs its existing runtime and downloads a ZIP containing:

- `output.csv` — prediction, confidence, execution ID, and latency per input.
- `evaluation.json` and `metrics.json` — accuracy, per-class precision/recall/F1, macro/weighted F1, confusion matrix, distribution, and confidence.
- `benchmark.json` — average, median, P95, P99, throughput, and stage latencies.
- `judge_report.md` — architecture, determinism, offline guarantees, evaluation design, and tradeoffs.

Threshold analysis is advisory only. It never rewrites routing configuration or changes a decision.

## Quality and limitations

Run `scripts/run_checks.sh` for Ruff, Black, strict Mypy, Pytest, frontend lint/typecheck, and production build. See [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) for honest operational constraints and [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) for the five-minute walkthrough.
