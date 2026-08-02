# Ghost AI Judge Report

## Architecture

Ghost separates reasoning from decision making. Media processing and evidence extraction expose observable facts. Context, safety, personalization, policy, and the decision compiler produce a deterministic routing outcome.

## Pipeline

`message → media → evidence → context → safety → personalization → policy → decision → execution bundle`

## Determinism and offline execution

The same evidence, execution context, and policy yield the same route. Execution bundles are hashable and replayable without model inference. The evaluation workflow is local and strictly downstream of the runtime.

## Evaluation and performance

`POST /api/v1/evaluation/csv` accepts `messages.csv` with `text` and optional `actual` labels. It runs the existing runtime and downloads `output.csv`, `evaluation.json`, `metrics.json`, `benchmark.json`, and this report. Metrics include accuracy, per-class precision/recall/F1, macro/weighted F1, confusion matrix, prediction distribution, confidence, error analysis, mean/median/P95/P99 latency, and throughput.

## Strengths

- Decisions are explainable and replayable.
- Evaluation identifies class-level regressions and concrete failure examples.
- Threshold suggestions are advisory and never auto-modify routing.

## Known limitations

See [KNOWN_LIMITATIONS.md](../KNOWN_LIMITATIONS.md). Perception quality and label representativeness remain the primary evaluation constraints.
