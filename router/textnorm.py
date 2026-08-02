"""Text normalization for WhatsApp-style messages.

Real WhatsApp text is noisy: emojis, ALL-CAPS shouting, unicode fancy
punctuation, "Forwarded" system prefixes, zero-width joiners, and heavy
mixing of English + Hindi (Hinglish). This module produces a
:class:`NormalizedText` from the raw ``message_text`` (or combined text
including OCR/STT output) that downstream feature-extraction can rely on.

Deterministic and offline. No LLM dependency.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Emoji taxonomy
# ---------------------------------------------------------------------------

_EMOJI_TAGS: tuple[tuple[str, str], ...] = (
    # urgency / alarm
    ("🚨", "emoji:urgent"),
    ("⚠️", "emoji:urgent"),
    ("⚠", "emoji:urgent"),
    ("‼️", "emoji:urgent"),
    ("‼", "emoji:urgent"),
    ("❗", "emoji:urgent"),
    ("❕", "emoji:urgent"),
    ("🆘", "emoji:urgent"),
    # payment / money
    ("💰", "emoji:payment"),
    ("💸", "emoji:payment"),
    ("💵", "emoji:payment"),
    ("💴", "emoji:payment"),
    ("💶", "emoji:payment"),
    ("💷", "emoji:payment"),
    ("🏧", "emoji:payment"),
    ("💳", "emoji:payment"),
    ("🧾", "emoji:payment"),
    ("₹", "emoji:money_symbol"),
    # events / celebrations
    ("🎉", "emoji:event"),
    ("🎊", "emoji:event"),
    ("🎂", "emoji:event"),
    ("🎁", "emoji:event"),  # also can be scam bait; classifier decides
    ("💐", "emoji:event"),
    ("💒", "emoji:event"),
    ("👰", "emoji:event"),
    ("🤵", "emoji:event"),
    ("🥳", "emoji:event"),
    ("🪔", "emoji:event"),  # Diwali diya
    # greetings
    ("🙏", "emoji:greeting"),
    ("👋", "emoji:greeting"),
    ("🌅", "emoji:greeting"),
    ("🌞", "emoji:greeting"),
    ("🌙", "emoji:greeting"),
    ("🌛", "emoji:greeting"),
    ("😴", "emoji:greeting"),
    # promotion / advertising
    ("🔥", "emoji:promotion"),
    ("💯", "emoji:promotion"),
    ("🛒", "emoji:promotion"),
    ("🏷️", "emoji:promotion"),
    ("🏷", "emoji:promotion"),
    ("🛍️", "emoji:promotion"),
    ("🛍", "emoji:promotion"),
    # scam signals
    ("🏆", "emoji:scam_bait"),
    ("💎", "emoji:scam_bait"),
    ("🎰", "emoji:scam_bait"),
    ("🤑", "emoji:scam_bait"),
    # personal / affection
    ("❤️", "emoji:personal"),
    ("❤", "emoji:personal"),
    ("💕", "emoji:personal"),
    ("💖", "emoji:personal"),
    ("😘", "emoji:personal"),
    ("😍", "emoji:personal"),
    # forward markers (rare but seen in some clients)
    ("↪️", "emoji:forward"),
    ("↩️", "emoji:forward"),
)

# Any character in these Unicode ranges is treated as "an emoji" for
# heuristic purposes (percentage-of-emoji signal).
_EMOJI_RANGES: tuple[tuple[int, int], ...] = (
    (0x1F300, 0x1F6FF),
    (0x1F900, 0x1F9FF),
    (0x2600, 0x27BF),
    (0x1FA70, 0x1FAFF),
    (0x1F1E6, 0x1F1FF),
)


def _is_emoji_char(ch: str) -> bool:
    if not ch:
        return False
    codepoint = ord(ch)
    return any(low <= codepoint <= high for low, high in _EMOJI_RANGES)


# ---------------------------------------------------------------------------
# Forwarded-prefix detection
# ---------------------------------------------------------------------------

_FORWARDED_PREFIXES: tuple[str, ...] = (
    "forwarded",
    "forwarded many times",
    "fwd:",
    "fw:",
    "बहुत बार फ़ॉरवर्ड",   # Hindi "forwarded many times"
    "फ़ॉरवर्ड किया गया",   # Hindi "forwarded"
    "आगे बढ़ाया गया",       # Hindi "forwarded"
)

_FORWARDED_RE = re.compile(
    r"^\s*(?:>+\s*)?(?:\*+)?(?:" + "|".join(re.escape(prefix) for prefix in _FORWARDED_PREFIXES) + r")\b[:.]?\s*",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Unicode / whitespace cleanup
# ---------------------------------------------------------------------------

_ZERO_WIDTH = re.compile(r"[\u200B-\u200F\u202A-\u202E\u2060-\u206F\uFEFF]")
_MULTI_WS = re.compile(r"\s+")
_URL_STRIP = re.compile(r"https?://\S+", re.IGNORECASE)

_FANCY_PUNCT: dict[str, str] = {
    "\u2018": "'",
    "\u2019": "'",
    "\u201A": ",",
    "\u201C": '"',
    "\u201D": '"',
    "\u2013": "-",
    "\u2014": "-",
    "\u2026": "...",
    "\u00A0": " ",
    "\u2022": "*",
}


@dataclass(frozen=True)
class NormalizedText:
    """Cleaned text plus lightweight structural signals."""

    original: str
    normalized: str
    lowered: str
    emoji_tags: tuple[str, ...] = field(default_factory=tuple)
    is_forwarded_marker: bool = False
    all_caps: bool = False
    emoji_density: float = 0.0
    exclamation_count: int = 0
    question_count: int = 0


def _strip_forwarded_prefix(text: str) -> tuple[str, bool]:
    match = _FORWARDED_RE.match(text)
    if not match:
        return text, False
    return text[match.end():], True


def _fold_fancy(text: str) -> str:
    return "".join(_FANCY_PUNCT.get(ch, ch) for ch in text)


def _collect_emoji_tags(text: str) -> tuple[tuple[str, ...], int]:
    """Return (unique tags in first-appearance order, total emoji-char count)."""
    tags: list[str] = []
    seen: set[str] = set()
    for glyph, tag in _EMOJI_TAGS:
        if glyph in text and tag not in seen:
            tags.append(tag)
            seen.add(tag)
    emoji_char_count = sum(1 for ch in text if _is_emoji_char(ch))
    return tuple(tags), emoji_char_count


def _all_caps(text: str) -> bool:
    letters = [ch for ch in text if ch.isalpha()]
    if len(letters) < 8:
        return False
    return sum(1 for ch in letters if ch.isupper()) / len(letters) >= 0.85


def normalize(text: str) -> NormalizedText:
    """Return a normalized view of ``text`` with cheap structural signals."""

    if not text:
        return NormalizedText(original="", normalized="", lowered="")

    stripped = _ZERO_WIDTH.sub("", text)
    stripped = unicodedata.normalize("NFKC", stripped)
    stripped = _fold_fancy(stripped)
    stripped, was_forwarded = _strip_forwarded_prefix(stripped)
    stripped = _MULTI_WS.sub(" ", stripped).strip()

    emoji_tags, emoji_char_count = _collect_emoji_tags(stripped)
    letters_only = [ch for ch in stripped if not ch.isspace()]
    density = round(emoji_char_count / max(len(letters_only), 1), 3) if letters_only else 0.0
    return NormalizedText(
        original=text,
        normalized=stripped,
        lowered=stripped.lower(),
        emoji_tags=emoji_tags,
        is_forwarded_marker=was_forwarded,
        all_caps=_all_caps(stripped),
        emoji_density=density,
        exclamation_count=stripped.count("!"),
        question_count=stripped.count("?"),
    )


def strip_urls(text: str) -> str:
    """Return ``text`` with all URLs removed. Useful for token-based similarity."""
    return _URL_STRIP.sub("", text)
