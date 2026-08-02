"""Deterministic mock OCR engine."""

from backend.media.ocr.base import IOCREngine, OCRResult


class MockOCR(IOCREngine):
    """Returns deterministic OCR text based on input hash."""

    @property
    def name(self) -> str:
        return "mock_ocr"

    async def extract_text(self, image_bytes: bytes) -> OCRResult:
        if not image_bytes:
            return OCRResult(text="", confidence=0.0, warnings=["empty_image"])

        # Deterministic stub text for known test fixtures
        if b"GHOST_TEST_POSTER" in image_bytes:
            return OCRResult(text="School Science Fair Tomorrow 9 AM", confidence=0.85)

        if b"GHOST_TEST_QR" in image_bytes:
            return OCRResult(text="", confidence=0.0)

        if b"GHOST_TEST_CARD" in image_bytes:
            return OCRResult(text="Jane Doe | Acme Corp | jane@acme.com | +1-555-0100", confidence=0.9)

        return OCRResult(text="", confidence=0.0, warnings=["no_text_detected"])
