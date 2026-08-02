"""Small deterministic language detector with optional dependency-free heuristics."""

from backend.media.models import LanguageInfo


class LanguageDetector:
    """Detect common scripts without network calls or model downloads."""

    def detect(self, text: str) -> LanguageInfo:
        stripped = text.strip()
        if not stripped:
            return LanguageInfo(code="unknown", confidence=0.0)
        if any("\u0900" <= char <= "\u097f" for char in stripped):
            return LanguageInfo(code="hi", confidence=0.85)
        if any("\u0600" <= char <= "\u06ff" for char in stripped):
            return LanguageInfo(code="ar", confidence=0.85)
        if any("\u4e00" <= char <= "\u9fff" for char in stripped):
            return LanguageInfo(code="zh", confidence=0.85)
        if all(ord(char) < 128 for char in stripped):
            return LanguageInfo(code="en", confidence=0.55)
        return LanguageInfo(code="unknown", confidence=0.0)
