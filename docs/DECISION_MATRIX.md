# Decision Matrix

The matrix consumes only EvidenceGraph and ContextIntelligenceReport artifacts. Scores are bounded 0–1: deadlines and relevant intents drive urgency; evidence risk signals drive risk/spam and reduce trust; context supplies relationship and relevance; money/delivery signals drive business importance; social signals drive social importance; explicit actions drive actionability. It never routes notifications or calls an LLM. Its SHA-256 hash covers canonical JSON of all scores and explanations.
