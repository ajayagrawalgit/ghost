"""FastAPI routes for the Media Understanding Engine."""

# ruff: noqa: B008

from datetime import datetime

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel, Field

from backend.media.models import UnifiedMessage
from backend.media.services import MediaUnderstandingEngine

router = APIRouter(prefix="/api/v1/media", tags=["media"])
engine = MediaUnderstandingEngine()


class TextParseRequest(BaseModel):
    text: str
    message_id: str | None = None
    conversation_id: str = ""
    sender_id: str = ""
    receiver_id: str = ""
    timestamp: datetime | None = None
    metadata: dict[str, str] = Field(default_factory=dict)


@router.post("/text", response_model=UnifiedMessage)
async def parse_text(request: TextParseRequest) -> UnifiedMessage:
    """Parse a text-only WhatsApp message."""
    return await engine.parse(
        text=request.text,
        message_id=request.message_id,
        conversation_id=request.conversation_id,
        sender_id=request.sender_id,
        receiver_id=request.receiver_id,
        timestamp=request.timestamp,
        sticker_metadata={"id": request.metadata["sticker"]} if request.metadata.get("sticker") else None,
    )


@router.post("/parse", response_model=UnifiedMessage)
async def parse_media(
    file: UploadFile = File(...),
    message_id: str | None = Form(None),
    conversation_id: str = Form(""),
    sender_id: str = Form(""),
    receiver_id: str = Form(""),
    timestamp: datetime | None = Form(None),
) -> UnifiedMessage:
    """Parse uploaded media; all dependency failures become warnings in the response."""
    return await engine.parse(
        content=await file.read(),
        filename=file.filename,
        mime_type=file.content_type,
        message_id=message_id,
        conversation_id=conversation_id,
        sender_id=sender_id,
        receiver_id=receiver_id,
        timestamp=timestamp,
    )
