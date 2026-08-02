"""Speech engine factory."""

from typing import ClassVar

from backend.media.speech.base import ISTTEngine
from backend.media.speech.faster_whisper import FasterWhisperSTT
from backend.media.speech.mock import MockSTT
from backend.media.speech.whisper import WhisperSTT


class STTFactory:
    """Creates local speech engines by name for dependency injection."""

    _ENGINES: ClassVar[dict[str, type[ISTTEngine]]] = {
        "mock": MockSTT,
        "whisper": WhisperSTT,
        "faster_whisper": FasterWhisperSTT,
    }

    @classmethod
    def create(cls, engine_name: str = "mock") -> ISTTEngine:
        return cls._ENGINES.get(engine_name, MockSTT)()

    @classmethod
    def default(cls) -> ISTTEngine:
        return cls.create("mock")
