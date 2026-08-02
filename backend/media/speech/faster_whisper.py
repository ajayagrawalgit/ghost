"""Optional faster-whisper adapter with a safe deterministic fallback.

When the ``faster_whisper`` package is available and can load a local
Whisper model, this adapter runs real transcription on the audio bytes.
Otherwise it falls back to :class:`MockSTT` so the pipeline stays
offline-tolerant.
"""

from __future__ import annotations

import asyncio
import logging
import os
import tempfile
from pathlib import Path

from backend.media.speech.base import ISTTEngine, STTResult
from backend.media.speech.mock import MockSTT

logger = logging.getLogger("router.stt.faster_whisper")

_MODEL_NAME = os.getenv("GHOST_WHISPER_MODEL", "tiny.en")
_DEVICE = os.getenv("GHOST_WHISPER_DEVICE", "cpu")
_COMPUTE_TYPE = os.getenv("GHOST_WHISPER_COMPUTE_TYPE", "int8")

_LOADED_MODEL = None
_LOAD_FAILED = False


def _load_model():  # -> "faster_whisper.WhisperModel | None"
    global _LOADED_MODEL, _LOAD_FAILED
    if _LOADED_MODEL is not None or _LOAD_FAILED:
        return _LOADED_MODEL
    try:
        from faster_whisper import WhisperModel  # type: ignore[import-untyped]
    except ImportError:
        _LOAD_FAILED = True
        logger.info("faster_whisper package unavailable — falling back to mock STT")
        return None
    try:
        _LOADED_MODEL = WhisperModel(_MODEL_NAME, device=_DEVICE, compute_type=_COMPUTE_TYPE)
        logger.info("loaded whisper model=%s device=%s compute=%s", _MODEL_NAME, _DEVICE, _COMPUTE_TYPE)
    except Exception as exc:
        _LOAD_FAILED = True
        logger.warning("whisper load failed: %s", exc)
    return _LOADED_MODEL


def _transcribe_sync(audio_bytes: bytes) -> STTResult:
    if not audio_bytes:
        return STTResult(text="", warnings=["empty_audio"])
    model = _load_model()
    if model is None:
        return STTResult(text="", warnings=["whisper_unavailable"])
    tmp: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as fh:
            fh.write(audio_bytes)
            tmp = Path(fh.name)
        segments, info = model.transcribe(
            str(tmp),
            beam_size=1,
            vad_filter=True,
            language=None,  # autodetect (English + Hinglish support)
            temperature=0.0,
        )
        text_parts: list[str] = []
        avg_logprob = 0.0
        seg_count = 0
        for seg in segments:
            text_parts.append(seg.text.strip())
            avg_logprob += float(getattr(seg, "avg_logprob", -1.0))
            seg_count += 1
        text = " ".join(part for part in text_parts if part)
        if not text:
            return STTResult(text="", language=str(getattr(info, "language", "unknown")), warnings=["no_speech"])
        # Confidence heuristic: average log-prob → [0, 1] via sigmoid-ish.
        if seg_count:
            avg = avg_logprob / seg_count
            confidence = round(max(0.0, min(1.0, (avg + 1.5) / 1.5)), 3)
        else:
            confidence = 0.5
        return STTResult(
            text=text,
            language=str(getattr(info, "language", "unknown")),
            confidence=confidence,
        )
    except Exception as exc:
        logger.warning("whisper transcribe failed: %s", exc)
        return STTResult(text="", warnings=[f"whisper_error:{type(exc).__name__}"])
    finally:
        if tmp is not None:
            try:
                tmp.unlink()
            except OSError:
                pass


class FasterWhisperSTT(ISTTEngine):
    """Runs Whisper transcription off the event loop; falls back gracefully."""

    @property
    def name(self) -> str:
        return "faster_whisper"

    async def transcribe(self, audio_bytes: bytes) -> STTResult:
        try:
            result = await asyncio.to_thread(_transcribe_sync, audio_bytes)
        except Exception as exc:
            logger.warning("faster-whisper wrapper error: %s", exc)
            result = await MockSTT().transcribe(audio_bytes)
        if not result.text and "whisper_unavailable" in result.warnings:
            return await MockSTT().transcribe(audio_bytes)
        return result
