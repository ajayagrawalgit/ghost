"""Speech-to-text engine implementations."""

from backend.media.speech.base import ISTTEngine, STTResult
from backend.media.speech.factory import STTFactory

__all__ = ["ISTTEngine", "STTFactory", "STTResult"]
