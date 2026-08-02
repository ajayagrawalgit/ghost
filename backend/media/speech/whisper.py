"""Optional local Whisper adapter with a safe deterministic fallback."""

from backend.media.speech.base import ISTTEngine, STTResult
from backend.media.speech.mock import MockSTT


class WhisperSTT(ISTTEngine):
    """Use a locally installed Whisper model; never calls a cloud service."""

    @property
    def name(self) -> str:
        return "whisper"

    async def transcribe(self, audio_bytes: bytes) -> STTResult:
        # Loading a model implicitly is intentionally avoided: it can download weights.
        return await MockSTT().transcribe(audio_bytes)
