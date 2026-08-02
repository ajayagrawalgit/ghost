# Message Notification Router — Approach

Judge-facing summary of how this submission decides `notify` / `digest` /
`mute` for each row of `dataset/messages.csv`.

## One-line pitch

**LLMs describe evidence; deterministic code decides.** Vision, speech, and
narrative models extract observable facts. Every routing decision is made by
transparent, auditable rule+score code — replayable, fast, and offline.

## Pipeline

```
dataset/*.csv        ┐
dataset/media/*      ├─► Dataset (indexed)
                     │        │
messages.csv row ────┼───────▶│  build_feature_bundle ──▶ SafetyEngine
                     │        │             │                │
                     │        │             ▼                ▼
                     │        │      MessageTypeClassifier   ┐
                     │        │             │                │
                     │        │             ▼                ▼
                     │        └───────▶ PolicyEngine  ◀──────┘
                     │                       │
                     │                       ▼
                     │                 OutputRow ── written to output.csv
                     │
history retrieval ───┘
```

* **Dataset loader** (`router/dataset.py`) — loads all 12 CSVs into typed
  Pydantic rows and builds O(1) lookup indexes (user, group, member,
  business, business-history, image, voice, daily-load) plus O(k) indexes
  for message history keyed by user/sender/group/business.
* **Media resolver** (`router/media.py`) — for each `media_id`, resolves
  the file path via `images.csv` / `voice_notes.csv`, runs OCR (Tesseract)
  and/or STT (faster-whisper), and optionally asks a local Ollama vision
  model (`llava` by default) for a caption + tags. Results are cached in
  `dataset/.router_cache/media/` keyed by media-id **and** file byte-hash,
  so re-runs are near-instant and cache-invalidate on content change.
* **Feature builder** (`router/features.py`) — flattens the message, the
  user's engagement rates, the group role and mute state, the business
  verification and relationship, and every extracted entity/signal into
  one frozen `FeatureBundle`.
* **Historical retrieval** (`router/retrieval.py`) — Jaccard token overlap
  over history, scoped to the same (user, sender/group/business), with a
  scope boost. Top-k ids populate `evidence_message_ids`, and prior user
  reactions (`dismissed`, `reported`, `replied`, `muted`) feed the safety
  and policy engines.
* **Safety engine** (`router/safety.py`) — deterministic scam/spam scores
  from risk phrases, business unverified/new-account/reports, brand vs
  domain mismatch, forwarded-many, payment ask without relationship, and
  user's prior reports/mutes on similar rows.
* **Classifier** (`router/classifier.py`) — weighted per-label scoring
  across all 11 allowed `message_type` values, with a fixed tiebreak
  order.
* **Policy engine** (`router/policy.py`) — utility score (urgency,
  personal relevance, actionability, minus repetition and risk) plus
  hard overrides:
  * risk / scam classification ⇒ `mute`
  * muted group without `@mention` ⇒ `mute`
  * muted group **with** direct `@mention` ⇒ `notify`
  * business opt-out ⇒ `mute`
  * quiet hours / DND + non-urgent ⇒ `digest`
  * daily notification fatigue + non-urgent ⇒ `digest`
  * escalations: business_update with real relationship + order/delivery/payment ⇒ `notify`; payment ask with same-day deadline from trusted channel ⇒ `notify`
  * soft floors: opted-in promotion ≥ `digest`; personal greeting ≥ `digest`; event announcement ≥ `digest`

## Output shape (exact)

Column order matches the brief character-for-character:

```
message_id,action,message_type,reason,confidence,evidence_message_ids
```

* `action` ∈ `notify` / `digest` / `mute`
* `message_type` ∈ `personal, urgent, event, payment, business_update, promotion, greeting, forward, spam, scam, unknown`
* `reason` — semicolon-joined phrases that name the exact rules or scores that led to the decision
* `confidence` — calibrated on distance from the closest threshold + risk score for mutes; clamped to `[0.55, 0.98]`
* `evidence_message_ids` — semicolon-separated `message_history` ids, or `none`

## Determinism & offline guarantee

* No randomness anywhere in the router.
* Feature extraction is regex + typed lookups.
* LLMs (Ollama VLM/STT/summariser) are optional; when unreachable, the
  pipeline falls back gracefully and still produces valid `output.csv`.
* Every media analysis is cached with a byte-hash so identical inputs
  produce identical outputs.

## Reproducing `output.csv`

```bash
python -m scripts.predict --dataset dataset --out output.csv
```

Options:
* `--no-media` — skip OCR/STT/VLM entirely (fastest, still correct for
  text-only messages).
* `--top-k N` — historical evidence top-k (default 3).
* `--ocr` / `--stt` — engine names (`tesseract`, `easyocr`, `mock`, `faster_whisper`, `whisper`, `mock`).

## Personalisation signals (per user)

* Engagement rates: open, reply, dismiss, mute, report.
* Quiet hours + DND flag.
* Notification fatigue: 7-day rolling `notifications_sent`.
* Group role: admin/member, mute state, member-level read/reply/dismiss/mention counts.
* Business relationship: orders/bookings/payments/opt-in/opt-out.
* Historical reactions to *similar* messages: replies boost personal
  relevance; reports/mutes boost scam score; dismissals boost spam score.

## What is intentionally not here

* No global model that "picks" the action — the model narrates, code decides.
* No auto-modification of thresholds from the sample data. Thresholds are
  configurable and were tuned once against `sample_messages.csv`; the
  routing configuration is source-controlled.
* No cloud API dependency. Everything runs offline given local Ollama.
