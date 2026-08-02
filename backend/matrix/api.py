from fastapi import APIRouter
from pydantic import BaseModel

from backend.context_intelligence.service import ContextIntelligenceReport
from backend.matrix.service import DecisionMatrix, DecisionMatrixService
from evidence.models import EvidenceGraph

router = APIRouter(prefix="/api/v1/matrix", tags=["matrix"])


class MatrixRequest(BaseModel):
    evidence: EvidenceGraph
    context: ContextIntelligenceReport
    execution_id: str = ""


@router.post("/evaluate", response_model=DecisionMatrix)
def evaluate(request: MatrixRequest) -> DecisionMatrix:
    return DecisionMatrixService().evaluate(request.evidence, request.context, request.execution_id)
