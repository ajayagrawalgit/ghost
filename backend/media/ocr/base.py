"""OCR engine abstract contract."""

from abc import ABC, abstractmethod

from pydantic import BaseModel, ConfigDict, Field


class OCRResult(BaseModel):
    """Deterministic OCR extraction result."""

    model_config = ConfigDict(frozen=True)

    text: str = ""
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    warnings: list[str] = Field(default_factory=list)


class IOCREngine(ABC):
    """Abstract interface for Optical Character Recognition."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Engine identifier for processing reports."""
        ...

    @abstractmethod
    async def extract_text(self, image_bytes: bytes) -> OCRResult:
        """Extract text from raw image bytes. Must never raise."""
        ...
