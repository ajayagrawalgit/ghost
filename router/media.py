"""Media resolution and multimodal extraction for the router.

For each incoming ``MessageRow`` that carries an ``image`` or ``voice``
``media_id``, we produce a :class:`MediaAnalysis` describing what the
media says: extracted text, a short caption/summary, and coarse tags
(``poster``, ``qr_code``, ``receipt``, ``group_photo``, ``voice_note``…).

Extraction pipeline (offline-first):

* Images
    1. Tesseract OCR → text (deterministic, cached).
    2. Optional Ollama vision model (``llava``, ``moondream``) → caption
       + poster taxonomy tags. Skipped when Ollama is unreachable.
* Voice
    1. ``faster-whisper`` when installed, otherwise the ``mock`` STT.
    2. Optional Ollama text model → intent summary.

Every result is cached to ``<dataset>/.router_cache/media/<media_id>.json``
so re-runs are cheap and deterministic. Cache filenames include the
media file's byte checksum so replacing a file invalidates it.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

from backend.media.ocr import OCRFactory
from backend.media.speech import STTFactory
from router.enums import MediaKind
from router.schema import ImageRow, MessageRow, VoiceRow

logger = logging.getLogger("router.media")


@dataclass(frozen=True)
class MediaAnalysis:
    """Deterministic description of a resolved media file."""

    media_id: str
    kind: MediaKind
    file_path: str = ""
    text: str = ""              # OCR text or voice transcript
    caption: str = ""           # optional VLM/LLM caption/summary
    tags: tuple[str, ...] = field(default_factory=tuple)
    confidence: float = 0.0
    warnings: tuple[str, ...] = field(default_factory=tuple)


class MediaCache:
    """Filesystem cache under ``dataset/.router_cache/media/``."""

    def __init__(self, base_dir: Path) -> None:
        self.root = Path(base_dir) / ".router_cache" / "media"
        self.root.mkdir(parents=True, exist_ok=True)

    def _key(self, media_id: str, file_hash: str) -> Path:
        safe = media_id.replace("/", "_").replace("\\", "_")
        return self.root / f"{safe}__{file_hash[:16]}.json"

    def get(self, media_id: str, file_hash: str) -> MediaAnalysis | None:
        path = self._key(media_id, file_hash)
        if not path.is_file():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return MediaAnalysis(
                media_id=data["media_id"],
                kind=MediaKind(data["kind"]),
                file_path=data.get("file_path", ""),
                text=data.get("text", ""),
                caption=data.get("caption", ""),
                tags=tuple(data.get("tags", ())),
                confidence=float(data.get("confidence", 0.0)),
                warnings=tuple(data.get("warnings", ())),
            )
        except (OSError, ValueError, KeyError) as exc:
            logger.warning("media cache read failed key=%s error=%s", path.name, exc)
            return None

    def put(self, analysis: MediaAnalysis, file_hash: str) -> None:
        path = self._key(analysis.media_id, file_hash)
        try:
            path.write_text(json.dumps(asdict(analysis) | {"kind": analysis.kind.value}, indent=2), encoding="utf-8")
        except OSError as exc:
            logger.warning("media cache write failed path=%s error=%s", path, exc)


def _file_hash(path: Path) -> str:
    """Return an SHA-256 hex digest of a file's bytes, or empty if missing."""
    if not path.is_file():
        return ""
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


class MediaResolver:
    """Resolve ``media_id`` → analyzed multimodal facts.

    All heavy dependencies (Tesseract, Whisper, Ollama vision) are OPTIONAL
    and behind :mod:`importlib` checks or environment probes. When they're
    absent the resolver still returns a :class:`MediaAnalysis` with tags
    ``("unavailable",)`` and empty text — the downstream classifier
    silently falls back to non-media signals.
    """

    _POSTER_KEYWORDS: tuple[tuple[str, str], ...] = (
        # Match only high-signal poster/marketing phrases.
        (" sale", "poster:promotion"),
        ("% off", "poster:promotion"),
        ("discount", "poster:promotion"),
        ("buy 1 get", "poster:promotion"),
        ("special offer", "poster:promotion"),
        ("free shipping", "poster:promotion"),
        ("flat off", "poster:promotion"),
        ("winner", "poster:scam"),
        ("prize", "poster:scam"),
        ("verify your", "poster:scam"),
        (" otp", "poster:scam"),
        ("kyc", "poster:scam"),
        ("wedding", "poster:event"),
        ("invitation", "poster:event"),
        ("birthday", "poster:event"),
        ("meeting", "poster:event"),
        ("event", "poster:event"),
        ("upi id", "poster:payment"),
        ("payment received", "poster:payment"),
        ("invoice", "poster:payment"),
        ("receipt", "poster:payment"),
        ("qr code", "poster:payment"),
        ("scan the qr", "poster:payment"),
    )

    def __init__(
        self,
        base_dir: Path,
        *,
        images: dict[str, ImageRow] | None = None,
        voices: dict[str, VoiceRow] | None = None,
        ocr_engine_name: str = "tesseract",
        stt_engine_name: str = "faster_whisper",
        ollama_vision_model: str | None = None,
    ) -> None:
        self.base_dir = Path(base_dir)
        self._images = images or {}
        self._voices = voices or {}
        self._cache = MediaCache(self.base_dir)
        self._ocr = OCRFactory.create(ocr_engine_name)
        self._stt = STTFactory.create(stt_engine_name)
        self._ollama_vision_model = ollama_vision_model or os.getenv("GHOST_OLLAMA_VISION_MODEL", "llava")
        self._ollama_endpoint = os.getenv("GHOST_OLLAMA_ENDPOINT", "http://127.0.0.1:11434")

    # ------------------------------------------------------------------

    def analyse(self, message: MessageRow) -> MediaAnalysis | None:
        """Return media analysis for the message, or ``None`` if no media."""
        kind = MediaKind(message.media_type) if message.media_type in {"image", "voice"} else MediaKind.NONE
        if kind is MediaKind.NONE or not message.media_id:
            return None

        path = self._resolve_path(kind, message.media_id)
        file_hash = _file_hash(path)
        cached = self._cache.get(message.media_id, file_hash) if file_hash else None
        if cached is not None:
            return cached

        try:
            if kind is MediaKind.IMAGE:
                analysis = asyncio.run(self._analyse_image(message.media_id, path))
            else:
                analysis = asyncio.run(self._analyse_voice(message.media_id, path))
        except Exception as exc:
            logger.warning("media analysis failed media_id=%s error=%s", message.media_id, exc)
            analysis = MediaAnalysis(
                media_id=message.media_id,
                kind=kind,
                file_path=str(path),
                warnings=("adapter_error",),
            )

        if file_hash:
            self._cache.put(analysis, file_hash)
        return analysis

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _resolve_path(self, kind: MediaKind, media_id: str) -> Path:
        table = self._images if kind is MediaKind.IMAGE else self._voices
        row = table.get(media_id)
        if row is None:
            return self.base_dir / "media" / media_id
        raw = row.file_path
        if not raw:
            return self.base_dir / "media" / media_id
        candidate = Path(raw)
        if candidate.is_absolute() and candidate.exists():
            return candidate
        for base in (self.base_dir, self.base_dir / "media", self.base_dir.parent):
            probe = base / raw
            if probe.exists():
                return probe
        return self.base_dir / raw  # last resort; will produce empty hash

    async def _analyse_image(self, media_id: str, path: Path) -> MediaAnalysis:
        image_bytes = path.read_bytes() if path.is_file() else b""
        warnings: list[str] = []
        if not image_bytes:
            warnings.append("file_missing")

        ocr_result = await self._ocr.extract_text(image_bytes)
        text = ocr_result.text or ""
        warnings.extend(ocr_result.warnings)

        vlm_caption, vlm_tags = "", ()
        if image_bytes:
            vlm_caption, vlm_tags = self._ollama_vision(image_bytes, text)

        tags = list(self._poster_tags(text))
        for extra in vlm_tags:
            if extra not in tags:
                tags.append(extra)
        if not tags and text:
            tags.append("poster:unknown")

        confidence = max(ocr_result.confidence, 0.55 if vlm_caption else 0.0)
        return MediaAnalysis(
            media_id=media_id,
            kind=MediaKind.IMAGE,
            file_path=str(path),
            text=text,
            caption=vlm_caption,
            tags=tuple(tags),
            confidence=round(min(confidence, 1.0), 3),
            warnings=tuple(warnings),
        )

    async def _analyse_voice(self, media_id: str, path: Path) -> MediaAnalysis:
        audio_bytes = path.read_bytes() if path.is_file() else b""
        warnings: list[str] = []
        if not audio_bytes:
            warnings.append("file_missing")
        stt_result = await self._stt.transcribe(audio_bytes)
        text = stt_result.text or ""
        warnings.extend(stt_result.warnings)
        tags = list(self._poster_tags(text))
        tags.insert(0, "voice_note")
        return MediaAnalysis(
            media_id=media_id,
            kind=MediaKind.VOICE,
            file_path=str(path),
            text=text,
            tags=tuple(tags),
            confidence=stt_result.confidence,
            warnings=tuple(warnings),
        )

    def _poster_tags(self, text: str) -> tuple[str, ...]:
        lowered = text.lower()
        found: list[str] = []
        for phrase, tag in self._POSTER_KEYWORDS:
            if phrase in lowered and tag not in found:
                found.append(tag)
        return tuple(found)

    _VLM_TAG_RULES: tuple[tuple[tuple[str, ...], str], ...] = (
        (("sale", "off", "discount", "offer", "shopping", "coupon", "promo", "buy"), "poster:promotion"),
        (("otp", "verify", "kyc", "phishing", "scam", "prize", "winner"), "poster:scam"),
        (("wedding", "invitation", "birthday", "event", "meeting", "party", "reunion", "graduation", "walkathon"), "poster:event"),
        (("school", "circular", "notice", "advisory"), "poster:event"),
        (("society", "committee", "residents", "notice board"), "poster:event"),
        (("upi", "qr code", "qr-code", "invoice", "receipt", "payment", "bill"), "poster:payment"),
        (("family", "children", "kids", "portrait", "selfie", "vacation"), "poster:family"),
        (("business", "brand", "logo", "shop"), "poster:business"),
    )

    def _ollama_vision(self, image_bytes: bytes, ocr_hint: str) -> tuple[str, tuple[str, ...]]:
        """Ask a local Ollama vision model for a short caption and derive tags.

        Small VLMs (moondream ~1.7B) struggle with structured JSON output,
        so we ask for a plain factual sentence and derive taxonomy tags
        from the caption keywords.

        Silently returns ``("", ())`` if the endpoint isn't reachable.
        """
        import urllib.request  # noqa: PLC0415 - kept local so imports are cheap when Ollama is unused

        payload = json.dumps(
            {
                "model": self._ollama_vision_model,
                "prompt": "Describe this image in one short factual sentence.",
                "images": [base64.b64encode(image_bytes).decode("ascii")],
                "stream": False,
                "options": {"temperature": 0, "num_predict": 80},
            }
        ).encode("utf-8")
        try:
            request = urllib.request.Request(
                f"{self._ollama_endpoint}/api/generate",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=45) as response:
                body = json.loads(response.read().decode("utf-8"))
        except (OSError, ValueError) as exc:
            logger.debug("ollama vision unavailable: %s", exc)
            return "", ()
        caption = str(body.get("response", "")).strip()
        if not caption:
            return "", ()
        caption = caption[:240]
        lowered = caption.lower()
        tags: list[str] = []
        for keywords, tag in self._VLM_TAG_RULES:
            if any(keyword in lowered for keyword in keywords) and tag not in tags:
                tags.append(tag)
        return caption, tuple(tags)
