"""Classify media by declared MIME type and filename."""

from backend.media.models import MessageType


class InputDetector:
    def detect(self, mime_type: str | None, filename: str | None) -> MessageType:
        value = (mime_type or "").lower()
        name = (filename or "").lower()
        if value.startswith("image/"):
            return MessageType.IMAGE
        if value.startswith("audio/") or name.endswith((".ogg", ".opus", ".wav", ".mp3", ".m4a")):
            return MessageType.VOICE
        if value == "application/pdf" or name.endswith(".pdf"):
            return MessageType.DOCUMENT
        if value in {"text/vcard", "text/x-vcard"} or name.endswith(".vcf"):
            return MessageType.CONTACT
        return MessageType.UNKNOWN
