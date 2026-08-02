# Ghost Runtime

`POST /api/v1/runtime/execute` runs the deterministic local lifecycle: media parsing, evidence extraction, JSON context resolution, safety signals, personalization heuristics, and decision compilation. It returns notify, digest, or mute with a stage timeline and SHA-256 execution hash. Extraction failures return empty facts and warnings rather than crashing; no cloud services are required.
