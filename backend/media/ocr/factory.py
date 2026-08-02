"""OCR engine factory with dependency injection support."""

from typing import ClassVar

from backend.media.ocr.base import IOCREngine
from backend.media.ocr.easyocr_engine import EasyOCR
from backend.media.ocr.mock import MockOCR
from backend.media.ocr.tesseract import TesseractOCR


class OCRFactory:
    """Creates OCR engine instances by name."""

    _ENGINES: ClassVar[dict[str, type[IOCREngine]]] = {
        "mock": MockOCR,
        "tesseract": TesseractOCR,
        "easyocr": EasyOCR,
    }

    @classmethod
    def create(cls, engine_name: str = "mock") -> IOCREngine:
        engine_cls = cls._ENGINES.get(engine_name, MockOCR)
        return engine_cls()

    @classmethod
    def available_engines(cls) -> list[str]:
        return list(cls._ENGINES.keys())

    @classmethod
    def default(cls) -> IOCREngine:
        """Return Tesseract with internal fallback chain to mock."""
        return cls.create("tesseract")
