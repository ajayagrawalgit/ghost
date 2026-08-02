from datetime import UTC, datetime

from backend.context_intelligence.service import ContextIntelligenceService
from backend.media.models import LanguageInfo, MessageType, UnifiedMessage
from evidence.models import EvidenceGraph


def test_parent_school_relevance() -> None:
    message = UnifiedMessage(message_id="x", conversation_id="x", sender_id="teacher", receiver_id="parent", timestamp=datetime.now(UTC), message_type=MessageType.TEXT, language=LanguageInfo(code="en", confidence=1), normalized_text="School notice tomorrow")
    result = ContextIntelligenceService().evaluate(message, EvidenceGraph())
    assert result.personal_relevance == 0.99
