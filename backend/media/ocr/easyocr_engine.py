"""EasyOCR engine with graceful fallback."""

from importlib import import_module
from importlib.util import find_spec
from io import BytesIO
from typing import Any

from backend.media.ocr.base import IOCREngine, OCRResult
from backend.media.ocr.mock import MockOCR

_EASYOCR_AVAILABLE = all(find_spec(package) is not None for package in ("easyocr", "numpy", "PIL"))


class EasyOCR(IOCREngine):
    """EasyOCR-based engine that never requires or downloads dependencies."""

    def __init__(self) -> None:
        self._fallback = MockOCR()
        self._reader: Any | None = None

    @property
    def name(self) -> str:
        return "easyocr"

    def _get_reader(self) -> Any | None:
        if not _EASYOCR_AVAILABLE:
            return None
        if self._reader is None:
            easyocr: Any = import_module("easyocr")
            self._reader = easyocr.Reader(["en"], gpu=False, verbose=False)
        return self._reader

    async def extract_text(self, image_bytes: bytes) -> OCRResult:
        if not _EASYOCR_AVAILABLE or not image_bytes:
            return await self._fallback.extract_text(image_bytes)
        try:
            image_module: Any = import_module("PIL.Image")
            numpy: Any = import_module("numpy")
            reader = self._get_reader()
            if reader is None:
                return await self._fallback.extract_text(image_bytes)
            results: list[tuple[list[list[float]], str, float]] = reader.readtext(
                numpy.array(image_module.open(BytesIO(image_bytes)))
            )
            text = " ".join(item[1] for item in results).strip()
            confidence = float(sum(item[2] for item in results) / len(results)) if results else 0.0
            return OCRResult(text=text, confidence=confidence, warnings=[] if text else ["no_text_detected"])
        except Exception as exc:
            result = await self._fallback.extract_text(image_bytes)
            return OCRResult(
                text=result.text,
                confidence=result.confidence,
                warnings=[*result.warnings, f"easyocr_error:{type(exc).__name__}"],
            )
