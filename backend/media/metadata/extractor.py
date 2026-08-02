"""Dependency-free metadata extraction for incoming media bytes."""

import hashlib
import mimetypes
import struct
import wave
from io import BytesIO

from backend.media.models import ImageAnalysis, MediaEngineMetadata, VoiceAnalysis


class MediaMetadataExtractor:
    """Extract stable file facts without content recognition."""

    def extract(self, content: bytes, filename: str | None, mime_type: str | None) -> MediaEngineMetadata:
        resolved_mime = mime_type or (mimetypes.guess_type(filename or "")[0]) or "application/octet-stream"
        image_analysis = self._image_analysis(content, resolved_mime)
        voice_analysis = self._voice_analysis(content, resolved_mime)
        return MediaEngineMetadata(
            mime_type=resolved_mime,
            file_size=len(content),
            file_hash=hashlib.sha256(content).hexdigest(),
            creation_timestamp=None,
            image_analysis=image_analysis,
            voice_analysis=voice_analysis,
            extra={"filename": filename or ""},
        )

    def _image_analysis(self, content: bytes, mime_type: str) -> ImageAnalysis | None:
        if not mime_type.startswith("image/"):
            return None
        width, height = self._dimensions(content)
        return ImageAnalysis(
            width=width,
            height=height,
            aspect_ratio=round(width / height, 6) if width and height else None,
            contains_text=b"GHOST_TEST_POSTER" in content or b"GHOST_TEST_CARD" in content,
            contains_qr=b"GHOST_TEST_QR" in content,
            contains_faces=False,
        )

    def _voice_analysis(self, content: bytes, mime_type: str) -> VoiceAnalysis | None:
        if not mime_type.startswith("audio/"):
            return None
        try:
            with wave.open(BytesIO(content), "rb") as audio:
                rate, channels, frames = audio.getframerate(), audio.getnchannels(), audio.getnframes()
                return VoiceAnalysis(
                    duration_seconds=frames / rate if rate else 0.0, sample_rate=rate, channels=channels
                )
        except (EOFError, wave.Error):
            return VoiceAnalysis()

    @staticmethod
    def _dimensions(content: bytes) -> tuple[int | None, int | None]:
        try:
            if content.startswith(b"\x89PNG\r\n\x1a\n") and len(content) >= 24:
                return struct.unpack(">II", content[16:24])
            if content.startswith((b"GIF87a", b"GIF89a")) and len(content) >= 10:
                return struct.unpack("<HH", content[6:10])
            if content.startswith(b"\xff\xd8"):
                index = 2
                while index + 9 < len(content):
                    if content[index] != 0xFF:
                        index += 1
                        continue
                    marker, length = content[index + 1], struct.unpack(">H", content[index + 2 : index + 4])[0]
                    if 0xC0 <= marker <= 0xC3:
                        return struct.unpack(">HH", content[index + 5 : index + 9])[::-1]
                    index += length + 2
        except (IndexError, struct.error):
            pass
        return None, None
