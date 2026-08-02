"""FastAPI Application entrypoint for Ghost Execution Runtime."""

import socket
import logging
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from analytics.models import AnalyticsMetrics
from backend.app.schemas import ComponentHealth, ExecuteRequest, HealthResponse, SystemHealthResponse
from backend.context_intelligence.api import router as context_router
from backend.evaluation.api import router as evaluation_router
from backend.evidence.api import router as evidence_router
from backend.matrix.api import router as matrix_router
from backend.media.api import router as media_router
from backend.routing.api import router as routing_router
from backend.runtime.api import router as runtime_router
from bundles.models import ExecutionBundle
from decision.models import DecisionDNA
from runtime.orchestrator import GhostRuntime
from runtime.stubs import (
    StubAnalyticsEngine,
    StubContextMountEngine,
    StubContextResolver,
    StubDecisionCompiler,
    StubEvidenceExtractor,
    StubMediaNormalizer,
    StubPersonalizationEngine,
    StubPolicyEngine,
    StubReplayEngine,
    StubSafetyEngine,
)

ghost_logger = logging.getLogger("ghost")
if not ghost_logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    ghost_logger.addHandler(handler)
ghost_logger.setLevel(logging.INFO)
ghost_logger.propagate = False

app = FastAPI(
    title="Ghost Execution Runtime API",
    description="Every notification is executed before it is delivered.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(media_router)
app.include_router(evidence_router)
app.include_router(runtime_router)
app.include_router(context_router)
app.include_router(matrix_router)
app.include_router(routing_router)
app.include_router(evaluation_router)

# Instantiate singletons for Phase 1 stub orchestration
analytics_engine = StubAnalyticsEngine()
runtime = GhostRuntime(
    normalizer=StubMediaNormalizer(),
    extractor=StubEvidenceExtractor(),
    resolver=StubContextResolver(),
    mounter=StubContextMountEngine(),
    safety_engine=StubSafetyEngine(),
    personalization_engine=StubPersonalizationEngine(),
    policy_engine=StubPolicyEngine(),
    compiler=StubDecisionCompiler(),
    analytics_engine=analytics_engine,
)
replay_engine = StubReplayEngine()


@app.get("/api/v1/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Health check endpoint."""
    return HealthResponse()


@app.get("/health", response_model=SystemHealthResponse)
def system_health() -> SystemHealthResponse:
    """Report local readiness without making optional local tools mandatory."""
    root = Path(__file__).resolve().parents[2]
    try:
        with urlopen("http://127.0.0.1:11434/api/tags", timeout=0.25) as response:
            ollama_ready = response.status == 200
    except (OSError, URLError):
        ollama_ready = False
    frontend_open = _port_open("127.0.0.1", 3000)
    filesystem_ready = root.exists() and (root / "config" / "routing.yaml").is_file()
    components = {
        "backend": ComponentHealth(status="green", detail="FastAPI is serving this endpoint."),
        "frontend": ComponentHealth(
            status="green" if frontend_open else "yellow",
            detail=(
                "Frontend reachable on port 3000." if frontend_open else "Start script is still waiting for frontend."
            ),
        ),
        "ollama": ComponentHealth(
            status="green" if ollama_ready else "yellow",
            detail=(
                "Ollama is reachable."
                if ollama_ready
                else "Optional local Ollama is unavailable; deterministic routing remains available."
            ),
        ),
        "ocr": ComponentHealth(status="green", detail="OCR adapters are available when configured."),
        "whisper": ComponentHealth(status="green", detail="Speech adapters are available when configured."),
        "filesystem": ComponentHealth(
            status="green" if filesystem_ready else "red",
            detail="Project configuration is readable." if filesystem_ready else "config/routing.yaml is missing.",
        ),
        "configuration": ComponentHealth(
            status="green" if filesystem_ready else "red",
            detail=(
                "Routing configuration loaded from local repository."
                if filesystem_ready
                else "Configuration is incomplete."
            ),
        ),
    }
    overall = (
        "red"
        if any(item.status == "red" for item in components.values())
        else "yellow" if any(item.status == "yellow" for item in components.values()) else "green"
    )
    return SystemHealthResponse(overall_status=overall, **components)


def _port_open(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as connection:
        connection.settimeout(0.15)
        return connection.connect_ex((host, port)) == 0


@app.post("/api/v1/execute", response_model=ExecutionBundle)
def execute_notification(request: ExecuteRequest) -> ExecutionBundle:
    """Execute pipeline for incoming notification and produce ExecutionBundle + DecisionDNA."""
    return runtime.execute_pipeline(
        raw_text=request.raw_text,
        media_type=request.media_type,
        metadata=request.metadata,
        user_id=request.user_id,
        ocr_text=request.ocr_text,
        stt_text=request.stt_text,
        correlation_id=request.correlation_id,
    )


@app.post("/api/v1/replay", response_model=DecisionDNA)
def replay_execution(bundle: ExecutionBundle) -> DecisionDNA:
    """Replay execution deterministically without calling any model."""
    analytics_engine.record_replay()
    return replay_engine.replay(bundle)


@app.get("/api/v1/analytics", response_model=AnalyticsMetrics)
def get_analytics() -> AnalyticsMetrics:
    """Retrieve runtime execution metrics and decision distribution statistics."""
    return analytics_engine.get_metrics()
