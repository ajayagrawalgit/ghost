"""Runtime execution API."""

from pydantic import BaseModel
from fastapi import APIRouter

from backend.runtime.service import ExecutionResult, GhostRuntimeService

router = APIRouter(prefix="/api/v1/runtime", tags=["runtime"])
service = GhostRuntimeService()


class RuntimeRequest(BaseModel):
    text: str
    user_id: str = "student"
    sender_id: str = "unknown"


@router.post("/execute", response_model=ExecutionResult)
async def execute(request: RuntimeRequest) -> ExecutionResult:
    return await service.execute_text(request.text, request.user_id, request.sender_id)
