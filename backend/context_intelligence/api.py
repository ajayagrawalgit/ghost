from fastapi import APIRouter
from pydantic import BaseModel

from backend.context_intelligence.service import ContextIntelligenceReport, ContextIntelligenceService
from backend.media.models import UnifiedMessage
from evidence.models import EvidenceGraph

router = APIRouter(prefix="/api/v1/context", tags=["context"])
service = ContextIntelligenceService()


class ContextRequest(BaseModel):
    message: UnifiedMessage
    evidence: EvidenceGraph
    user_id: str | None = None


@router.post("/evaluate", response_model=ContextIntelligenceReport)
def evaluate(request: ContextRequest) -> ContextIntelligenceReport:
    return service.evaluate(request.message, request.evidence, request.user_id)
