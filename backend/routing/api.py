from fastapi import APIRouter
from pydantic import BaseModel

from backend.context_intelligence.service import ContextIntelligenceReport
from backend.matrix.service import DecisionMatrix
from backend.routing.service import CompiledRoutingDecision, RoutingEngine
from evidence.models import EvidenceGraph

router = APIRouter(tags=["routing"])


class RouteRequest(BaseModel):
    matrix: DecisionMatrix
    evidence: EvidenceGraph
    context: ContextIntelligenceReport


@router.post("/api/v1/route", response_model=CompiledRoutingDecision)
def route(request: RouteRequest) -> CompiledRoutingDecision:
    return RoutingEngine().compile(request.matrix, request.evidence, request.context)
