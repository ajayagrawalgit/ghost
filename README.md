# Ghost — Deterministic Notification Execution Runtime

> **Every notification is executed before it is delivered.**

Ghost is a local-first, deterministic notification execution runtime that solves a fundamental problem: deciding whether an interruption deserves immediate attention without delegating that decision to an opaque model. Ghost separates **perception** (extracting evidence from messages) from **decision-making** (applying deterministic policy to route notifications).

## Core Philosophy

**LLMs describe evidence; deterministic code decides.**

- Vision, speech, and narrative models extract observable facts from messages
- Every routing decision (`notify`, `digest`, `mute`) is made by transparent, auditable rule+score code
- Decisions are replayable, fast, offline, and explainable
- No model ever chooses the final notification action

## What Ghost Does

Ghost processes incoming messages through a deterministic pipeline and outputs one of three actions:

- **`notify`** — Deliver immediately as a real-time interruption
- **`digest`** — Bundle for later delivery in a summary
- **`mute`** — Suppress entirely

Each decision includes:
- Message type classification (personal, urgent, event, payment, business_update, promotion, greeting, forward, spam, scam, unknown)
- Human-readable reasons explaining the decision
- Confidence score calibrated to decision thresholds
- Evidence message IDs from historical context

## Architecture

```text
Incoming Message
     ↓
Media Understanding Engine (OCR, STT, normalization)
     ↓
Evidence Extraction Engine (entities, intents, signals)
     ↓
Context Intelligence (user profile, relationships, relevance)
     ↓
Safety Engine (scam detection, risk scoring)
     ↓
Personalization Engine (engagement, fatigue, preferences)
     ↓
Decision Matrix (urgency, relevance, trust, risk scoring)
     ↓
Policy Engine (thresholds, overrides, escalation rules)
     ↓
Decision DNA (notify/digest/mute + explanations + hash)
     ↓
Evaluation & Benchmarks
```

The pipeline is deterministic for identical inputs, context, and policy. It runs locally, stores no mandatory cloud dependency, and can replay completed bundles without invoking model inference.

## Key Features

### 🔒 Local-First & Offline
- No API keys required
- No cloud inference dependencies
- Runs entirely from local repository
- Ollama is optional for enhanced perception

### 🎯 Deterministic & Auditable
- Same inputs always produce same outputs
- SHA-256 hashes for every stage and decision
- Complete decision DNA with explanations
- Replay engine reproduces decisions without model calls

### 🧠 Model-Agnostic Perception
- OCR: Tesseract, EasyOCR (or mock)
- Speech-to-Text: Whisper, Faster-Whisper (or mock)
- Vision: Local Ollama models (optional)
- Graceful fallback when models unavailable

### 📊 Comprehensive Evaluation
- CSV-based evaluation workflow
- Accuracy, precision, recall, F1 scores
- Confusion matrices and error analysis
- Performance benchmarks (P95, P99, throughput)
- Judge-ready reports

### 🛡️ Safety & Personalization
- Scam and spam detection
- User engagement patterns
- Quiet hours and DND respect
- Notification fatigue management
- Business relationship intelligence

## Quick Start

### Installation

Install Python 3.12+ and Node.js 18+ (Node 22 recommended). Ollama is optional but recommended for enhanced perception.

**One-command launch:**

```powershell
# Windows PowerShell
.\start.ps1

# macOS/Linux
./start.sh

# Windows Command Prompt
start.bat
```

The launcher automatically:
- Creates a virtual environment
- Installs backend and frontend dependencies
- Checks Ollama (continues if unavailable)
- Starts both services
- Opens Mission Control at `http://127.0.0.1:3000`

**Manual setup:**

```bash
# Backend
python -m pip install -e ".[dev]"
uvicorn backend.app.main:app --reload --port 8000

# Frontend (in another terminal)
cd frontend
npm install
npm run dev
```

**Docker:**

```bash
docker-compose up --build
```

### Access Points

- **Mission Control**: `http://127.0.0.1:3000` — Interactive dashboard
- **API Documentation**: `http://127.0.0.1:8000/docs` — Swagger UI
- **Health Check**: `http://127.0.0.1:8000/health` — Service status

## Usage Examples

### Message Classification

Process a single message through the runtime:

```json
{
  "raw_text": "Tomorrow is the science project deadline for your child! Please send materials.",
  "media_type": "text",
  "metadata": {
    "source_app": "WhatsApp",
    "sender_id": "usr_teacher_01",
    "sender_name": "Mrs. Gable (Teacher)",
    "raw_channel": "direct_message"
  },
  "user_id": "usr_parent_alice"
}
```

Result: `notify` with high confidence (urgent, personal, actionable)

### Scam Detection

```json
{
  "raw_text": "URGENT: Your account balance is $0! Click http://verify-bank-fraud.ru/login immediately!",
  "media_type": "text",
  "metadata": {
    "source_app": "SMS",
    "sender_id": "unknown_sender_99",
    "sender_name": "+1-800-FAKE-BANK",
    "raw_channel": "sms"
  },
  "user_id": "usr_parent_alice"
}
```

Result: `mute` with high confidence (scam patterns, suspicious URL, urgency without context)

### Newsletter Digest

```json
{
  "raw_text": "Weekly Digest: 10 tips for clean code formatting and developer productivity.",
  "media_type": "text",
  "metadata": {
    "source_app": "Email",
    "sender_id": "newsletter@devdigest.io",
    "sender_name": "Dev Digest Newsletter",
    "raw_channel": "email"
  },
  "user_id": "usr_parent_alice"
}
```

Result: `digest` (low urgency, opt-in content, not time-sensitive)

## Evaluation Workflow

### CSV-Based Evaluation

Create a UTF-8 `messages.csv` with a `text` column and optional `actual` labels:

```csv
text,actual
"School project is due tomorrow",notify
"Weekend store promotion",digest
"Verify your password now at this link",mute
```

Upload via the **Evaluation** dashboard or POST to `/api/v1/evaluation/csv`.

### Evaluation Artifacts

Download `ghost-evaluation-artifacts.zip` containing:

- **`output.csv`** — Predictions, confidence, execution ID, latency per input
- **`evaluation.json`** — Full evaluation results and error analysis
- **`metrics.json`** — Accuracy, per-class precision/recall/F1, macro/weighted F1
- **`benchmark.json`** — Average, median, P95, P99 latency, throughput, stage timings
- **`judge_report.md`** — Architecture, determinism, offline guarantees, tradeoffs

### Important: Evaluation Read-Only

Threshold analysis is **advisory only**. Evaluation never modifies:
- Routing configuration (`config/routing.yaml`)
- Decision logic or policy rules
- Safety thresholds or penalties

## WhatsApp Router Competition

### Reproducing `output.csv`

The `router/` package consumes the competition dataset directly and emits `output.csv` in the exact required shape:

```bash
python -m pip install -e ".[dev]"
python -m scripts.predict --dataset dataset --out output.csv
```

**Options:**
- `--no-media` — Skip OCR/STT/VLM (fastest; still correct for text messages)
- `--top-k N` — Number of historical evidence IDs per row (default 3)
- `--ocr {tesseract,easyocr,mock}` — OCR engine selection
- `--stt {faster_whisper,whisper,mock}` — Speech-to-text engine selection

### Building Submission Bundle

```bash
python -m scripts.build_submission --out submission
```

Generates:
- `code.zip` — Source code submission
- `output.csv` — Competition predictions
- `APPROACH.md` — Judge-facing technical description

See [docs/APPROACH.md](docs/APPROACH.md) for the complete pipeline description and [tests/test_router_pipeline.py](tests/test_router_pipeline.py) for verification against ground truth.

## Configuration

### Routing Configuration

Edit `config/routing.yaml` to adjust decision weights and thresholds:

```yaml
weights:
  urgency: 0.25
  relevance: 0.20
  trust: 0.15
  risk: 0.20
  time_sensitivity: 0.10
  actionability: 0.10

thresholds:
  notify: 0.70
  digest: 0.35

penalties:
  scam_probability: 0.30
  risk_mute: 0.70
```

### Personalization

User profiles in JSON format control:
- Engagement rates (open, reply, dismiss, mute, report)
- Quiet hours and DND settings
- Notification fatigue thresholds
- Group roles and mute states
- Business relationships and opt-in/out status

## Documentation

- **[Architecture](docs/architecture.md)** — System architecture and data flow
- **[Approach](docs/APPROACH.md)** — Judge-facing technical description
- **[Media Engine](docs/MEDIA_ENGINE.md)** — OCR, STT, and media parsing
- **[Evidence Engine](docs/EVIDENCE_ENGINE.md)** — Entity and intent extraction
- **[Context Intelligence](docs/CONTEXT_INTELLIGENCE.md)** — User profiles and relationships
- **[Decision Matrix](docs/DECISION_MATRIX.md)** — Scoring and decision logic
- **[Routing Engine](docs/ROUTING_ENGINE.md)** — Policy and threshold application
- **[Safety Engine](docs/SAFETY_ENGINE.md)** — Scam and spam detection
- **[Runtime](docs/RUNTIME.md)** — Execution lifecycle and API
- **[Offline Guarantee](docs/OFFLINE_GUARANTEE.md)** — Local-only operation
- **[Known Limitations](docs/KNOWN_LIMITATIONS.md)** — Operational constraints
- **[FAQ](docs/FAQ.md)** — Common questions
- **[Demo Script](docs/DEMO_SCRIPT.md)** — Five-minute walkthrough
- **[Install Guide](docs/INSTALL.md)** — Detailed installation instructions

## Quality Assurance

Run the complete quality check suite:

```bash
scripts/run_checks.sh
```

Includes:
- **Ruff** — Python linting
- **Black** — Code formatting
- **Mypy** — Strict type checking
- **Pytest** — Test suite with coverage
- **Frontend lint** — ESLint and TypeScript checks
- **Production build** — Frontend build verification

## Project Structure

```
ghost/
├── backend/              # FastAPI backend services
│   ├── app/             # Main application
│   ├── media/           # Media understanding engine
│   ├── evidence/        # Evidence extraction engine
│   ├── context_intelligence/  # User context service
│   ├── matrix/          # Decision matrix scoring
│   ├── routing/         # Policy engine
│   ├── runtime/         # Execution orchestration
│   └── evaluation/      # CSV evaluation service
├── frontend/            # Next.js dashboard
│   └── src/            # React components and pages
├── router/              # WhatsApp router competition
│   ├── dataset.py       # Competition dataset loader
│   ├── media.py         # Media resolution and caching
│   ├── features.py      # Feature bundle builder
│   ├── retrieval.py     # Historical evidence retrieval
│   ├── safety.py        # Safety and scam scoring
│   ├── classifier.py    # Message type classifier
│   ├── policy.py        # Policy engine and overrides
│   └── pipeline.py      # End-to-end prediction pipeline
├── config/              # Configuration files
│   └── routing.yaml     # Decision weights and thresholds
├── docs/                # Documentation
├── examples/            # Example message payloads
├── tests/               # Test suite
└── scripts/             # Utility scripts
```

## Technology Stack

### Backend
- **FastAPI** — Modern async web framework
- **Pydantic** — Data validation and settings
- **SQLAlchemy** — Database ORM
- **Uvicorn** — ASGI server
- **Python 3.12+** — Type-safe, strict mode

### Frontend
- **Next.js 14** — React framework with App Router
- **TypeScript** — Type-safe JavaScript
- **Tailwind CSS** — Utility-first styling
- **React Query** — Data fetching and caching

### Media Processing
- **Tesseract** — OCR engine
- **EasyOCR** — Alternative OCR
- **Whisper** — OpenAI speech recognition
- **Faster-Whisper** — Optimized Whisper implementation
- **Ollama** — Local LLM inference (optional)

## License

This project is licensed under the GNU General Public License v3.0 - see the [LICENSE](LICENSE) file for details.

## Contributing

We welcome contributions to Ghost! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for detailed guidelines on:

- Development setup and environment configuration
- Code style and quality standards
- Testing procedures
- Documentation requirements
- Pull request process
- Community guidelines

For direct support or questions about contributing, contact: ajayagrawalofficial@gmail.com

## Code of Conduct

This project adheres to a Code of Conduct that all contributors must follow. Please see [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) for details.

By participating in this project, you agree to abide by its terms.

---

**Ghost** — Deterministic notification execution, local-first, model-agnostic decision-making.
