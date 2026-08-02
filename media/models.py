"""Media understanding models and payload schemas."""

from datetime import UTC, datetime
from enum import Enum

from pydantic import BaseModel, Field


class MediaType(str, Enum):
    """Media payload input type."""

    TEXT = "text"
    IMAGE = "image"
    VOICE = "voice"
    HYBRID = "hybrid"


class MediaMetadata(BaseModel):
    """Metadata associated with incoming notification media."""

    source_app: str = Field(..., description="Application name e.g. WhatsApp, Slack, Email")
    sender_id: str = Field(..., description="Unique sender identifier")
    sender_name: str = Field(..., description="Display name of sender")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="Notification creation timestamp",
    )
    raw_channel: str = Field(default="direct_message", description="Communication channel")
    extra: dict[str, str] = Field(default_factory=dict, description="Custom application metadata")


class UnifiedMessage(BaseModel):
    """Normalized unified message representation produced by Media Understanding."""

    id: str = Field(..., description="Unique message ID")
    media_type: MediaType = Field(..., description="Primary media type")
    content_text: str = Field(..., description="Raw or primary text content")
    ocr_extracted_text: str | None = Field(default=None, description="Text extracted via OCR if image")
    stt_transcription: str | None = Field(default=None, description="Speech-to-text transcript if voice note")
    detected_language: str = Field(default="en", description="ISO language code")
    normalized_text: str = Field(..., description="Cleaned and normalized text for evidence extraction")
    metadata: MediaMetadata = Field(..., description="Associated sender & source metadata")
