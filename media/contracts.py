"""Interfaces and abstract contracts for Media Understanding subsystem."""

from abc import ABC, abstractmethod

from media.models import MediaMetadata, MediaType, UnifiedMessage


class IOCREngine(ABC):
    """Abstract interface for Optical Character Recognition engine."""

    @abstractmethod
    async def extract_text(self, image_bytes: bytes) -> str:
        """Extract text content from raw image payload."""
        pass


class ISTTEngine(ABC):
    """Abstract interface for Speech-to-Text transcription engine."""

    @abstractmethod
    async def transcribe(self, audio_bytes: bytes) -> str:
        """Transcribe speech audio into text."""
        pass


class IMediaNormalizer(ABC):
    """Abstract interface for media payload normalization."""

    @abstractmethod
    def normalize(
        self,
        raw_text: str,
        media_type: MediaType,
        metadata: MediaMetadata,
        ocr_text: str | None = None,
        stt_text: str | None = None,
    ) -> UnifiedMessage:
        """Combine raw inputs into a UnifiedMessage."""
        pass
