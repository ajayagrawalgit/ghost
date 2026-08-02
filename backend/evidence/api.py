"""Evidence graph API routes."""

from fastapi import APIRouter, HTTPException

from backend.evidence.services import EvidenceExtractionEngine
from backend.media.models import UnifiedMessage
from evidence.models import EvidenceGraph

router = APIRouter(prefix="/api/v1/evidence", tags=["evidence"])
engine = EvidenceExtractionEngine()
_graphs: dict[str, EvidenceGraph] = {}


@router.post("/extract", response_model=EvidenceGraph)
def extract_evidence(message: UnifiedMessage) -> EvidenceGraph:
    """Transform a unified message into its canonical evidence graph."""
    graph = engine.extract(message)
    _graphs[graph.graph_id] = graph
    return graph


@router.get("/{graph_id}", response_model=EvidenceGraph)
def get_evidence(graph_id: str) -> EvidenceGraph:
    """Retrieve a graph created in this process."""
    graph = _graphs.get(graph_id)
    if graph is None:
        raise HTTPException(status_code=404, detail="evidence graph not found")
    return graph
