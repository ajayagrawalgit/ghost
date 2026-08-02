# Architecture

```text
Incoming message
  -> media understanding
  -> evidence extraction
  -> selective context
  -> safety and personalization
  -> deterministic policy and decision compiler
  -> Decision DNA and replayable execution bundle
  -> evaluation, benchmark, and judge artifacts
```

The evaluation boundary is deliberately downstream: it consumes completed results and never modifies the routing, evidence, or decision-matrix modules.
