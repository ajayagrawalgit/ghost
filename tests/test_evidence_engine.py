"""Deterministic evidence extraction tests."""

from datetime import UTC, datetime

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.evidence.services import EvidenceExtractionEngine
from backend.media.models import LanguageInfo, MessageType, UnifiedMessage


def message() -> UnifiedMessage:
    return UnifiedMessage(
        message_id="m1",
        conversation_id="c1",
        sender_id="bank",
        receiver_id="me",
        timestamp=datetime(2026, 8, 1, tzinfo=UTC),
        message_type=MessageType.TEXT,
        language=LanguageInfo(code="en", confidence=1),
        normalized_text="Tomorrow pay invoice INV-1234 of $25. OTP required at https://bit.ly/x",
    )


def test_rule_extraction_and_checksum_are_deterministic() -> None:
    engine = EvidenceExtractionEngine()
    first, second = engine.extract(message()), engine.extract(message())
    assert first.checksum == second.checksum
    assert "otp_request" in first.risk_signals
    assert first.deadlines == ["tomorrow"]
    assert first.money == ["$25"]


def test_evidence_api_round_trip() -> None:
    client = TestClient(app)
    extracted = client.post("/api/v1/evidence/extract", json=message().model_dump(mode="json"))
    assert extracted.status_code == 200
    graph_id = extracted.json()["graph_id"]
    assert client.get(f"/api/v1/evidence/{graph_id}").status_code == 200


def test_relative_minutes_are_extracted_as_deadline() -> None:
    urgent_message = message().model_copy(
        update={"normalized_text": "Please pay the electricity bill now or the connection will be lost in next 5 mins."}
    )
    evidence = EvidenceExtractionEngine().extract(urgent_message)
    assert evidence.deadlines == ["next 5 mins"]
