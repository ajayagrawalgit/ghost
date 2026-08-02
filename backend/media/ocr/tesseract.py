"""Tesseract OCR engine with graceful fallback."""

from importlib import import_module
from importlib.util import find_spec
from io import BytesIO
from typing import Any

from backend.media.ocr.base import IOCREngine, OCRResult
from backend.media.ocr.mock import MockOCR

_TESSERACT_AVAILABLE = find_spec("pytesseract") is not None and find_spec("PIL") is not None


class TesseractOCR(IOCREngine):
    """Tesseract-based engine that treats unavailable local dependencies as no text."""

    def __init__(self) -> None:
        self._fallback = MockOCR()

    @property
    def name(self) -> str:
        return "tesseract"

    async def extract_text(self, image_bytes: bytes) -> OCRResult:
        if not _TESSERACT_AVAILABLE or not image_bytes:
            return await self._fallback.extract_text(image_bytes)
        try:
            pytesseract: Any = import_module("pytesseract")
            image_module: Any = import_module("PIL.Image")
            text = str(pytesseract.image_to_string(image_module.open(BytesIO(image_bytes)))).strip()
            return OCRResult(text=text, confidence=0.75 if text else 0.0, warnings=[] if text else ["no_text_detected"])
        except Exception as exc:
            result = await self._fallback.extract_text(image_bytes)
            return OCRResult(
                text=result.text,
                confidence=result.confidence,
                warnings=[*result.warnings, f"tesseract_error:{type(exc).__name__}"],
            )
