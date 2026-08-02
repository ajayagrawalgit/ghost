"""Deterministic rule-based extraction of an immutable EvidenceGraph."""

import hashlib
import json
import re
from datetime import datetime, timedelta
from typing import ClassVar

from backend.media.models import UnifiedMessage
from evidence.models import (
    ActionItem,
    EntityType,
    EvidenceEdge,
    EvidenceGraph,
    EvidenceNode,
    IntentType,
    NamedEntity,
    TemporalFact,
)


class EvidenceExtractionEngine:
    """Extract observable facts only; no notification or trust decisions are made."""

    _EMAIL = re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b")
    _PHONE = re.compile(r"\+?\d[\d -]{7,}\d")
    _URL = re.compile(r"https?://[^\s]+", re.IGNORECASE)
    _MONEY = re.compile(r"(?:₹|\$|€|£)\s?\d+(?:[,.]\d{1,2})?")
    _INVOICE = re.compile(r"\b(?:invoice|order|tracking)[ -]?#?([A-Z0-9-]{4,})\b", re.IGNORECASE)
    _RISK: ClassVar[dict[str, str]] = {
        "otp": "otp_request",
        "password": "password_request",
        "gift card": "gift_card",
        "crypto": "crypto",
        "apk": "apk_download",
        "remote access": "remote_access",
        "prize": "prize_claim",
        "urgent payment": "urgent_payment",
        "bank account": "bank_account",
        "investment": "investment_promise",
    }
    _INTENTS: ClassVar[dict[str, IntentType]] = {
        "reminder": IntentType.REMINDER,
        "pay": IntentType.PAYMENT,
        "meeting": IntentType.MEETING,
        "school": IntentType.SCHOOL,
        "doctor": IntentType.MEDICAL,
        "hospital": IntentType.MEDICAL,
        "emergency": IntentType.EMERGENCY,
        "sale": IntentType.PROMOTION,
        "discount": IntentType.PROMOTION,
        "delivery": IntentType.DELIVERY,
        "otp": IntentType.OTP,
        "verify": IntentType.VERIFICATION,
        "wedding": IntentType.SOCIAL,
        "birthday": IntentType.SOCIAL,
    }
    _ACTIONS = re.compile(r"\b(pay|bring|attend|reply|confirm|submit|join|pick up)\b[^.!?\n]*", re.IGNORECASE)
    _RELATIVE_MINUTES = re.compile(r"\b(?:in|next)\s+(\d{1,3})\s*(?:m|min|mins|minute|minutes)\b", re.IGNORECASE)

    def extract(self, message: UnifiedMessage) -> EvidenceGraph:
        text = message.normalized_text or message.combined_text
        entities = self._entities(text)
        temporals = self._temporals(text, message.timestamp)
        intents = self._intents(text)
        risks = self._signals(text, self._RISK)
        business = self._signals(
            text,
            {
                key: key
                for key in ("invoice", "receipt", "offer", "discount", "coupon", "subscription", "renewal", "refund")
            },
        )
        social = self._signals(
            text,
            {
                key: key
                for key in (
                    "congratulations",
                    "birthday",
                    "wedding",
                    "funeral",
                    "exam",
                    "festival",
                    "holiday",
                    "school event",
                )
            },
        )
        nodes = [
            EvidenceNode(
                id=f"entity:{index}",
                label=item.text,
                node_type=item.entity_type.value,
                metadata={"source": text, "method": "rule", "confidence": str(item.confidence)},
            )
            for index, item in enumerate(entities)
        ]
        sender = EvidenceNode(
            id="sender",
            label=message.sender_id or "unknown",
            node_type="sender",
            metadata={"source": "message", "method": "metadata"},
        )
        nodes.insert(0, sender)
        edges = [
            EvidenceEdge(source_id="sender", target_id=node.id, relation="MENTIONS", weight=entity.confidence)
            for node, entity in zip(nodes[1:], entities, strict=True)
        ]
        actions = [
            ActionItem(text=match.group(0).strip(), deadline=temporals[0] if temporals else None, confidence=0.8)
            for match in self._ACTIONS.finditer(text)
        ]
        graph = EvidenceGraph(
            execution_id=message.conversation_id,
            message_id=message.message_id,
            created_at=message.timestamp,
            entities=entities,
            nodes=nodes,
            edges=edges,
            relationships=edges,
            deadlines=[item.original_text for item in temporals],
            events=[item.original_text for item in temporals],
            money_amounts=[item.text for item in entities if item.entity_type is EntityType.MONEY],
            money=[item.text for item in entities if item.entity_type is EntityType.MONEY],
            contacts=[item.text for item in entities if item.entity_type in {EntityType.EMAIL, EntityType.PHONE}],
            intent=intents or [IntentType.UNKNOWN],
            risk_signals=risks,
            business_signals=business,
            social_signals=social,
            action_items=actions,
            confidence=round(sum(item.confidence for item in entities) / len(entities), 3) if entities else 0.0,
            warnings=["empty_graph"] if not entities and not actions else [],
            extraction_metadata={
                "method": "deterministic_rules",
                "source_text_checksum": hashlib.sha256(text.encode()).hexdigest(),
            },
        )
        checksum = self._checksum(graph)
        return graph.model_copy(update={"graph_id": checksum[:32], "checksum": checksum})

    def _entities(self, text: str) -> list[NamedEntity]:
        found: list[NamedEntity] = []
        for pattern, kind in (
            (self._EMAIL, EntityType.EMAIL),
            (self._PHONE, EntityType.PHONE),
            (self._URL, EntityType.URL),
            (self._MONEY, EntityType.MONEY),
        ):
            found.extend(
                NamedEntity(text=match.group(0), entity_type=kind, confidence=0.95) for match in pattern.finditer(text)
            )
        for match in self._INVOICE.finditer(text):
            label = match.group(0).lower()
            kind = (
                EntityType.INVOICE
                if label.startswith("invoice")
                else EntityType.ORDER if label.startswith("order") else EntityType.TRACKING
            )
            found.append(NamedEntity(text=match.group(0), entity_type=kind, confidence=0.9))
        return list({(item.entity_type, item.text): item for item in found}.values())

    @staticmethod
    def _signals(text: str, rules: dict[str, str]) -> list[str]:
        lowered = text.lower()
        return [value for phrase, value in rules.items() if phrase in lowered]

    def _intents(self, text: str) -> list[IntentType]:
        lowered = text.lower()
        return list(dict.fromkeys(intent for phrase, intent in self._INTENTS.items() if phrase in lowered))

    @classmethod
    def _temporals(cls, text: str, timestamp: datetime) -> list[TemporalFact]:
        base = timestamp
        lowered = text.lower()
        results: list[TemporalFact] = []
        if "tomorrow" in lowered:
            results.append(TemporalFact(original_text="tomorrow", resolved_at=base + timedelta(days=1), confidence=0.9))
        if "today" in lowered:
            results.append(TemporalFact(original_text="today", resolved_at=base, confidence=0.9))
        for match in cls._RELATIVE_MINUTES.finditer(text):
            minutes = int(match.group(1))
            results.append(
                TemporalFact(
                    original_text=match.group(0).lower(),
                    resolved_at=base + timedelta(minutes=minutes),
                    confidence=0.95,
                )
            )
        return results

    @staticmethod
    def _checksum(graph: EvidenceGraph) -> str:
        payload = graph.model_dump(mode="json", exclude={"graph_id", "checksum"})
        return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
