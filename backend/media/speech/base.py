"""STT engine abstract contract."""

from abc import ABC, abstractmethod

from pydantic import BaseModel, ConfigDict, Field


class STTResult(BaseModel):
    """Deterministic speech-to-text result."""

    model_config = ConfigDict(frozen=True)

    text: str = ""
    language: str = "unknown"
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    warnings: list[str] = Field(default_factory=list)


class ISTTEngine(ABC):
    """Abstract interface for local speech-to-text."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Engine identifier for processing reports."""
        ...

    @abstractmethod
    async def transcribe(self, audio_bytes: bytes) -> STTResult:
        """Transcribe audio bytes. Must never raise."""
        ...
