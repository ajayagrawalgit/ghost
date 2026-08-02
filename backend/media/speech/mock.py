"""Deterministic mock STT engine."""

from backend.media.speech.base import ISTTEngine, STTResult


class MockSTT(ISTTEngine):
    """Returns deterministic transcript for known test fixtures."""

    @property
    def name(self) -> str:
        return "mock_stt"

    async def transcribe(self, audio_bytes: bytes) -> STTResult:
        if not audio_bytes:
            return STTResult(text="", confidence=0.0, warnings=["empty_audio"])

        if b"GHOST_TEST_VOICE" in audio_bytes:
            return STTResult(
                text="Please pick up the kids from school at three thirty",
                language="en",
                confidence=0.88,
            )

        return STTResult(text="", confidence=0.0, warnings=["no_speech_detected"])
