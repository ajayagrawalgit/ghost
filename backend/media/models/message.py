"""Immutable Pydantic models for media understanding output."""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class MessageType(str, Enum):
    """Detected incoming message category."""

    TEXT = "text"
    IMAGE = "image"
    VOICE = "voice"
    DOCUMENT = "document"
    CONTACT = "contact"
    LOCATION = "location"
    UNKNOWN = "unknown"


class LanguageInfo(BaseModel):
    """Detected language with confidence score."""

    model_config = ConfigDict(frozen=True)

    code: str = Field(..., description="ISO 639-1 language code or 'unknown'")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Detection confidence")


class LocationInfo(BaseModel):
    """Geographic location from a location message."""

    model_config = ConfigDict(frozen=True)

    latitude: float
    longitude: float
    name: str | None = None
    address: str | None = None


class ContactInfo(BaseModel):
    """Contact card payload."""

    model_config = ConfigDict(frozen=True)

    name: str
    phone: str | None = None
    email: str | None = None
    organization: str | None = None


class ImageAnalysis(BaseModel):
    """Non-recognition image feature extraction."""

    model_config = ConfigDict(frozen=True)

    width: int | None = None
    height: int | None = None
    aspect_ratio: float | None = None
    dominant_colors: list[str] = Field(default_factory=list)
    contains_text: bool = False
    contains_qr: bool = False
    contains_faces: bool = False


class VoiceAnalysis(BaseModel):
    """Voice note feature extraction."""

    model_config = ConfigDict(frozen=True)

    duration_seconds: float | None = None
    sample_rate: int | None = None
    channels: int | None = None
    transcript: str = ""
    language: str = "unknown"


class ProcessingReport(BaseModel):
    """Per-processor execution report."""

    model_config = ConfigDict(frozen=True)

    processor: str
    duration_ms: float
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class MediaEngineMetadata(BaseModel):
    """Extracted file and media metadata."""

    model_config = ConfigDict(frozen=True)

    mime_type: str | None = None
    file_size: int | None = None
    file_hash: str | None = None
    creation_timestamp: datetime | None = None
    image_analysis: ImageAnalysis | None = None
    voice_analysis: VoiceAnalysis | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


class UnifiedMessage(BaseModel):
    """Deterministic unified message produced by the Media Understanding Engine."""

    model_config = ConfigDict(frozen=True)

    message_id: str
    conversation_id: str
    sender_id: str
    receiver_id: str
    group_id: str | None = None
    business_id: str | None = None
    timestamp: datetime
    message_type: MessageType
    language: LanguageInfo
    original_text: str = ""
    normalized_text: str = ""
    ocr_text: str = ""
    speech_text: str = ""
    combined_text: str = ""
    media_path: str | None = None
    mime_type: str | None = None
    duration: float | None = None
    image_width: int | None = None
    image_height: int | None = None
    pdf_pages: int | None = None
    location: LocationInfo | None = None
    contact: ContactInfo | None = None
    metadata: MediaEngineMetadata = Field(default_factory=MediaEngineMetadata)
    processing_reports: list[ProcessingReport] = Field(default_factory=list)
    processing_time_ms: float = 0.0
    checksum: str = ""
