"""Enumerations that mirror the brief's allowed values exactly.

The strings on the right-hand side of ``=`` are the canonical labels the
scorer expects in ``output.csv`` and must never be renamed.
"""

from __future__ import annotations

from enum import Enum


class RouterAction(str, Enum):
    """Final routing decision written to ``output.csv:action``."""

    NOTIFY = "notify"
    DIGEST = "digest"
    MUTE = "mute"


class MessageType(str, Enum):
    """Best-fit message category written to ``output.csv:message_type``."""

    PERSONAL = "personal"
    URGENT = "urgent"
    EVENT = "event"
    PAYMENT = "payment"
    BUSINESS_UPDATE = "business_update"
    PROMOTION = "promotion"
    GREETING = "greeting"
    FORWARD = "forward"
    SPAM = "spam"
    SCAM = "scam"
    UNKNOWN = "unknown"


class ConversationType(str, Enum):
    """Values allowed in ``messages.csv:conversation_type``."""

    PERSONAL = "personal"
    GROUP = "group"
    BUSINESS = "business"


class MediaKind(str, Enum):
    """Values allowed in ``messages.csv:media_type``."""

    NONE = ""
    IMAGE = "image"
    VOICE = "voice"
