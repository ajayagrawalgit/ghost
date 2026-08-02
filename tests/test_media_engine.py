"""Tests for the perception-only Media Understanding Engine."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.media.normalizer import TextNormalizer
from backend.media.ocr.mock import MockOCR
from backend.media.services import MediaUnderstandingEngine
from backend.media.speech.mock import MockSTT


@pytest.mark.asyncio
async def test_checksum_is_deterministic() -> None:
    engine = MediaUnderstandingEngine(ocr_engine=MockOCR(), stt_engine=MockSTT())
    arguments = {
        "text": "Hello!!!\r\n\r\nWorld\u200b",
        "message_id": "message-1",
        "conversation_id": "conversation-1",
        "sender_id": "sender-1",
        "receiver_id": "receiver-1",
        "timestamp": datetime(2026, 1, 1, tzinfo=UTC),
    }
    first, second = await engine.parse(**arguments), await engine.parse(**arguments)
    assert first.normalized_text == "Hello!!\n\nWorld"
    assert first.checksum == second.checksum


@pytest.mark.asyncio
async def test_ocr_and_stt_fallbacks_never_raise() -> None:
    engine = MediaUnderstandingEngine(ocr_engine=MockOCR(), stt_engine=MockSTT())
    image = await engine.parse(content=b"", filename="missing.png", mime_type="image/png")
    voice = await engine.parse(content=b"", filename="missing.ogg", mime_type="audio/ogg")
    assert image.ocr_text == ""
    assert "empty_image" in image.processing_reports[-2].warnings
    assert voice.speech_text == ""
    assert "empty_audio" in voice.processing_reports[-2].warnings


def test_normalizer_preserves_semantic_words() -> None:
    assert TextNormalizer().normalize("  Café!!!  😀😀😀 ") == "Café!! 😀😀"


def test_media_text_api() -> None:
    client = TestClient(app)
    response = client.post("/api/v1/media/text", json={"text": "Hello world", "message_id": "api-1"})
    assert response.status_code == 200
    body = response.json()
    assert body["message_type"] == "text"
    assert len(body["checksum"]) == 64
