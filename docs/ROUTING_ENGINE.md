# Routing Engine

Routing is the sole producer of `notify`, `digest`, and `mute`. `routing.yaml` defines weights, thresholds, and risk penalties. The compiler consumes only matrix, evidence, and context reports; it applies a high-risk/low-trust mute conflict rule, then threshold evaluation. It emits a canonical hash, source facts, and deterministic counterfactuals.
