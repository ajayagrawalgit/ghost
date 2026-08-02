# Evidence Extraction Engine

Phase 3 turns a `UnifiedMessage` into an immutable `EvidenceGraph`, the downstream source of truth. It extracts observable entities, relative temporal facts resolved from the message timestamp, explicit action phrases, intent labels, and risk/business/social signals. It makes no routing, trust, personalization, or policy decisions.

The default extractor is deterministic and offline: canonical source text is scanned by rules and the graph checksum is SHA-256 over canonical JSON. Optional local Ollama structured extraction can be introduced through a separate adapter; if unavailable, the rule extractor remains the safe fallback. `POST /api/v1/evidence/extract` builds a graph and `GET /api/v1/evidence/{graph_id}` retrieves it for the current process.
