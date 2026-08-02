"""OCR engine implementations."""

from backend.media.ocr.base import IOCREngine, OCRResult
from backend.media.ocr.factory import OCRFactory

__all__ = ["IOCREngine", "OCRFactory", "OCRResult"]
