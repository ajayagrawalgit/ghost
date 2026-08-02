"""Pydantic request and response schemas for FastAPI backend."""

from datetime import UTC, datetime

from pydantic import BaseModel, Field

from media.models import MediaMetadata, MediaType


class ExecuteRequest(BaseModel):
    """Payload to request Ghost execution runtime evaluation."""

    raw_text: str = Field(..., description="Raw text of incoming notification")
    media_type: MediaType = Field(default=MediaType.TEXT, description="Input media type")
    metadata: MediaMetadata = Field(..., description="Notification metadata")
    user_id: str = Field(default="user_default", description="Recipient user ID")
    ocr_text: str | None = Field(default=None, description="Optional pre-extracted OCR text")
    stt_text: str | None = Field(default=None, description="Optional pre-extracted STT text")
    correlation_id: str | None = Field(default=None, description="Optional trace correlation ID")


class HealthResponse(BaseModel):
    """System status response schema."""

    status: str = Field(default="healthy")
    runtime_version: str = Field(default="1.0.0")
    compiler_version: str = Field(default="1.0.0")
    environment: str = Field(default="development")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ComponentHealth(BaseModel):
    """One dependency status exposed by the release health endpoint."""

    status: str
    detail: str


class SystemHealthResponse(BaseModel):
    """Non-fatal readiness report for local Ghost installations."""

    overall_status: str
    backend: ComponentHealth
    frontend: ComponentHealth
    ollama: ComponentHealth
    ocr: ComponentHealth
    whisper: ComponentHealth
    filesystem: ComponentHealth
    configuration: ComponentHealth
