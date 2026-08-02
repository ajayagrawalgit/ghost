"""Orchestrates perception only; it never makes notification decisions."""

import hashlib
import json
import time
from datetime import UTC, datetime
from typing import Any

from backend.media.language import LanguageDetector
from backend.media.metadata import MediaMetadataExtractor
from backend.media.models import ContactInfo, LocationInfo, MessageType, ProcessingReport, UnifiedMessage
from backend.media.normalizer import TextNormalizer
from backend.media.ocr import IOCREngine, OCRFactory
from backend.media.parser import InputDetector, PDFParser
from backend.media.speech import ISTTEngine, STTFactory


class MediaUnderstandingEngine:
    """Convert one incoming payload into a deterministic :class:`UnifiedMessage`."""

    def __init__(
        self,
        ocr_engine: IOCREngine | None = None,
        stt_engine: ISTTEngine | None = None,
        normalizer: TextNormalizer | None = None,
        language_detector: LanguageDetector | None = None,
        metadata_extractor: MediaMetadataExtractor | None = None,
    ) -> None:
        self._ocr = ocr_engine or OCRFactory.default()
        self._stt = stt_engine or STTFactory.default()
        self._normalizer = normalizer or TextNormalizer()
        self._language = language_detector or LanguageDetector()
        self._metadata = metadata_extractor or MediaMetadataExtractor()
        self._detector = InputDetector()
        self._pdf = PDFParser()

    async def parse(
        self,
        *,
        content: bytes = b"",
        text: str = "",
        filename: str | None = None,
        mime_type: str | None = None,
        message_id: str | None = None,
        conversation_id: str = "",
        sender_id: str = "",
        receiver_id: str = "",
        group_id: str | None = None,
        business_id: str | None = None,
        timestamp: datetime | None = None,
        location: LocationInfo | None = None,
        contact: ContactInfo | None = None,
        sticker_metadata: dict[str, Any] | None = None,
    ) -> UnifiedMessage:
        """Parse input safely. Any media failure is represented as a report warning."""
        started = time.perf_counter()
        reports: list[ProcessingReport] = []
        detected = MessageType.TEXT if text and not content else self._detector.detect(mime_type, filename)
        metadata_started = time.perf_counter()
        metadata = self._metadata.extract(content, filename, mime_type)
        reports.append(self._report("metadata", metadata_started, []))
        ocr_text, speech_text, pdf_pages, parser_text = "", "", None, ""
        if detected is MessageType.IMAGE:
            ocr_started = time.perf_counter()
            ocr_result = await self._ocr.extract_text(content)
            ocr_text = ocr_result.text
            reports.append(self._report(self._ocr.name, ocr_started, ocr_result.warnings, ocr_result.confidence))
        elif detected is MessageType.VOICE:
            stt_started = time.perf_counter()
            stt_result = await self._stt.transcribe(content)
            speech_text = stt_result.text
            reports.append(self._report(self._stt.name, stt_started, stt_result.warnings, stt_result.confidence))
        elif detected is MessageType.DOCUMENT:
            document_started = time.perf_counter()
            pdf_pages, parser_text, warnings = self._pdf.parse(content)
            reports.append(self._report("pdf_parser", document_started, warnings, 1.0 if parser_text else 0.0))
        elif detected is MessageType.CONTACT and contact is None:
            contact = self._contact_from_vcard(content.decode("utf-8", errors="ignore"))
        if sticker_metadata:
            metadata = metadata.model_copy(update={"extra": {**metadata.extra, "sticker": sticker_metadata}})
        combined = "\n".join(value for value in (text, parser_text, ocr_text, speech_text) if value)
        normalized_started = time.perf_counter()
        normalized = self._normalizer.normalize(combined)
        reports.append(self._report("normalizer", normalized_started, []))
        language = self._language.detect(normalized)
        effective_timestamp = timestamp or datetime(1970, 1, 1, tzinfo=UTC)
        deterministic_id = (
            message_id
            or hashlib.sha256(
                f"{conversation_id}|{sender_id}|{effective_timestamp.isoformat()}|{normalized}".encode()
            ).hexdigest()[:32]
        )
        image = metadata.image_analysis
        voice = metadata.voice_analysis
        draft = UnifiedMessage(
            message_id=deterministic_id,
            conversation_id=conversation_id,
            sender_id=sender_id,
            receiver_id=receiver_id,
            group_id=group_id,
            business_id=business_id,
            timestamp=effective_timestamp,
            message_type=detected,
            language=language,
            original_text=text,
            normalized_text=normalized,
            ocr_text=ocr_text,
            speech_text=speech_text,
            combined_text=combined,
            media_path=filename,
            mime_type=metadata.mime_type,
            duration=voice.duration_seconds if voice else None,
            image_width=image.width if image else None,
            image_height=image.height if image else None,
            pdf_pages=pdf_pages,
            location=location,
            contact=contact,
            metadata=metadata,
            processing_reports=reports,
            processing_time_ms=round((time.perf_counter() - started) * 1000, 3),
        )
        return draft.model_copy(update={"checksum": self._checksum(draft)})

    @staticmethod
    def _report(processor: str, started: float, warnings: list[str], confidence: float = 1.0) -> ProcessingReport:
        return ProcessingReport(
            processor=processor,
            duration_ms=round((time.perf_counter() - started) * 1000, 3),
            warnings=warnings,
            confidence=confidence,
        )

    @staticmethod
    def _checksum(message: UnifiedMessage) -> str:
        payload = message.model_dump(mode="json", exclude={"checksum", "processing_reports", "processing_time_ms"})
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    @staticmethod
    def _contact_from_vcard(value: str) -> ContactInfo:
        fields = {line.split(":", 1)[0].upper(): line.split(":", 1)[1] for line in value.splitlines() if ":" in line}
        return ContactInfo(
            name=fields.get("FN", ""),
            phone=fields.get("TEL"),
            email=fields.get("EMAIL"),
            organization=fields.get("ORG"),
        )
