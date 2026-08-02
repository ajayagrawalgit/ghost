# Ghost Demo Script

## 30-second elevator pitch

Ghost is an offline notification execution runtime. It lets perception extract facts, then applies deterministic policy to route every message to **notify**, **digest**, or **mute**. Every decision is explainable, hashable, replayable, and now measurable through a CSV-based evaluation workflow.

## Five-minute walkthrough

1. Open **Mission Control** and execute a school deadline, a routine promotion, and a suspicious message. Show the stage timeline and final decision for each.
2. Open **Replay Engine** and replay an execution bundle to demonstrate that routing can be reproduced without calling a model.
3. Open **Evaluation**, upload a UTF-8 `messages.csv` containing `text` and optional `actual` labels, and run evaluation.
4. Download `ghost-evaluation-artifacts.zip`. It includes `output.csv`, `evaluation.json`, `metrics.json`, `benchmark.json`, and `judge_report.md`.
5. In the Evaluation dashboard, review per-class precision/recall/F1, actual-vs-predicted confusion matrix, failure examples, and P95/P99 latency.
6. Explain that threshold suggestions are advisory: the evaluation service cannot alter `config/routing.yaml` or routing logic.

## Expected judge questions

| Question | Suggested answer |
| --- | --- |
| Why not have an LLM choose the notification? | A delivery interruption needs stable, auditable behavior. Models extract evidence; Ghost computes the decision deterministically. |
| How is quality measured? | With labelled `messages.csv` data: accuracy, class precision/recall/F1, macro/weighted F1, confusion matrix, error analysis, and performance percentiles. |
| Does evaluation change production behavior? | No. It is downstream and read-only; it generates suggestions but never modifies thresholds or policies. |
| Can it run offline? | Yes. The runtime, replay artifacts, CSV evaluation, and generated reports do not require a cloud service. |
| What is the tradeoff? | Quality depends on representative labels and the quality of the local perception inputs. |
