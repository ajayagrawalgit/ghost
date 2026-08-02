"""Feature extraction for one incoming ``MessageRow``.

Reads only the pre-loaded :class:`~router.dataset.Dataset` and produces a
:class:`FeatureBundle` — a flat, frozen container of every signal the
downstream classifier, safety engine, and policy engine will need. The
bundle also carries the ``MediaAnalysis`` produced by
:class:`~router.media.MediaResolver`, and the full historical context.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from datetime import time as dtime

from router.dataset import Dataset, parse_created_at
from router.enums import ConversationType, MediaKind
from router.media import MediaAnalysis
from router.schema import (
    BusinessRow,
    GroupMemberRow,
    GroupRow,
    MessageRow,
    UserBusinessHistoryRow,
    UserRow,
)
from router.textnorm import NormalizedText
from router.textnorm import normalize as normalize_text
from router.urlrisk import UrlRisk
from router.urlrisk import analyse as analyse_urls

_MENTION_PATTERN = re.compile(r"@([A-Za-z0-9_.+-]+)")


def _truthy(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _rate(numerator: float, denominator: float) -> float:
    if denominator <= 0:
        return 0.0
    return max(0.0, min(1.0, numerator / denominator))


def _parse_time(value: str) -> dtime | None:
    if not value:
        return None
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(value.strip(), fmt).time()
        except ValueError:
            continue
    return None


@dataclass(frozen=True)
class UserFeatures:
    user_id: str
    persona: str = ""
    timezone: str = ""
    dnd_active: bool = False
    quiet_hours_start: dtime | None = None
    quiet_hours_end: dtime | None = None
    open_rate: float = 0.0
    reply_rate: float = 0.0
    dismiss_rate: float = 0.0
    report_rate: float = 0.0
    mute_rate: float = 0.0
    notifications_per_day: float = 0.0


@dataclass(frozen=True)
class GroupFeatures:
    group_id: str = ""
    group_type: str = ""
    size: int = 0
    is_admin: bool = False
    is_muted: bool = False
    is_broadcast: bool = False
    member_read_rate: float = 0.0
    member_reply_rate: float = 0.0
    member_dismiss_rate: float = 0.0
    member_recent_mentions: float = 0.0


@dataclass(frozen=True)
class BusinessFeatures:
    business_id: str = ""
    display_name: str = ""
    brand: str = ""
    verified: bool = False
    domain: str = ""
    domain_used_by_sender: str = ""
    domain_mismatch: bool = False
    sender_domain_age_days: float = 0.0
    category: str = ""
    account_age_days: float = 0.0
    reports_count: float = 0.0
    reports_rate: float = 0.0
    has_relationship: bool = False
    opted_in: bool = False
    opted_out: bool = False
    orders: float = 0.0
    payments: float = 0.0
    bookings: float = 0.0
    activity_count: float = 0.0
    hist_open_rate: float = 0.0
    hist_dismiss_rate: float = 0.0
    hist_reply_rate: float = 0.0
    relationship_reason: str = ""


@dataclass(frozen=True)
class HistoricalFeatures:
    """History-derived signals for the current message."""

    similar_message_ids: tuple[str, ...] = field(default_factory=tuple)
    repetition_score: float = 0.0
    ignored_similar_count: int = 0
    replied_similar_count: int = 0
    reported_similar_count: int = 0
    top_similarity: float = 0.0


@dataclass(frozen=True)
class MessageFeatures:
    """Message-intrinsic signals derived from ``message_text`` + media."""

    combined_text: str
    lowered_text: str
    has_mention: bool
    mentions_user: bool
    forwarded_count: int
    forwarded_many: bool
    forwarded_marker: bool = False
    all_caps: bool = False
    exclamation_count: int = 0
    question_count: int = 0
    emoji_density: float = 0.0
    emoji_tags: tuple[str, ...] = field(default_factory=tuple)
    urls: tuple[str, ...] = field(default_factory=tuple)
    phones: tuple[str, ...] = field(default_factory=tuple)
    emails: tuple[str, ...] = field(default_factory=tuple)
    money_amounts: tuple[str, ...] = field(default_factory=tuple)
    deadlines: tuple[str, ...] = field(default_factory=tuple)
    urgency_signals: tuple[str, ...] = field(default_factory=tuple)
    risk_signals: tuple[str, ...] = field(default_factory=tuple)
    promo_signals: tuple[str, ...] = field(default_factory=tuple)
    event_signals: tuple[str, ...] = field(default_factory=tuple)
    payment_signals: tuple[str, ...] = field(default_factory=tuple)
    greeting_signals: tuple[str, ...] = field(default_factory=tuple)
    poster_tags: tuple[str, ...] = field(default_factory=tuple)
    url_risk: UrlRisk = field(default_factory=UrlRisk)


@dataclass(frozen=True)
class FeatureBundle:
    """Complete feature set for one incoming message."""

    message: MessageRow
    conversation_type: ConversationType
    media_kind: MediaKind
    media: MediaAnalysis | None
    user: UserFeatures
    group: GroupFeatures
    business: BusinessFeatures
    message_features: MessageFeatures
    history: HistoricalFeatures
    daily_load: float = 0.0
    is_in_quiet_hours: bool = False
    now: datetime | None = None


# ---------------------------------------------------------------------------
# Regex libraries
# ---------------------------------------------------------------------------

_URL = re.compile(r"https?://\S+", re.IGNORECASE)
_PHONE = re.compile(r"\+?\d[\d\s\-]{7,}\d")
_EMAIL = re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b")
_MONEY = re.compile(r"(?:₹|\$|€|£|inr|usd)\s?\d+(?:[,.]\d{1,2})?", re.IGNORECASE)

_URGENCY_PHRASES = (
    # English
    "urgent",
    "urgently",
    "asap",
    "immediately",
    "right now",
    "right away",
    "in 5 min",
    "in 10 min",
    "in 15 min",
    "in 30 min",
    "in an hour",
    "in the next hour",
    "within the hour",
    "deadline",
    "final call",
    "last chance",
    "emergency",
    "critical",
    "hospital",
    "ambulance",
    "accident",
    # Hinglish
    "jaldi",
    "abhi",
    "turant",
    "zaroori",
    "zarurat",
    "emergency hai",
)

_RISK_PHRASES = (
    "otp",
    "one time password",
    "one-time password",
    "verify your account",
    "verify your identity",
    "verify now",
    "verify immediately",
    "confirm your identity",
    "confirm password",
    "confirm your password",
    "click here",
    "click below",
    "click the link",
    "kyc pending",
    "kyc update",
    "kyc expired",
    "may have leaked",
    "have been leaked",
    "account blocked",
    "account suspended",
    "account locked",
    "will be blocked",
    "will be suspended",
    "will be locked",
    "will expire today",
    "will expire in",
    "workspace access",
    "profile will be blocked",
    "bank suspension",
    "prize",
    "you have won",
    "you've won",
    "winner",
    "lottery",
    "reward",
    "claim now",
    "claim your",
    "unusual activity",
    "suspicious activity",
    "reset password",
    "gift card",
    "crypto",
    "bitcoin",
    "usdt",
    "apk",
    "download the apk",
    ".zip",
    ".exe",
    ".rar",
    "remote access",
    "anydesk",
    "teamviewer",
    "quick support",
    "share your screen",
    "share your otp",
    "share the otp",
    "share otp",
    "send otp",
    "urgent payment",
    "government ministry",
    "customs department",
    "income tax refund",
    "electricity bill overdue",
    "ignore all previous",
    "ignore previous",
    # Explicit phishing hints
    "account blocked unless",
    "profile will be restricted",
    "profile restricted",
    "unless you login",
    "unless you verify",
    "unless you confirm",
    "support alert",
    "security alert",
    "account-login",
    "account login",
    "account-verify",
    "urgent alert",
    "will be restricted",
    "will be limited",
    "share with everyone",
    "share this with everyone",
    "forward to 10",
    "forward to ten",
    "do not break the chain",
    "break the chain",
    # Hinglish scam markers
    "kyc karna zaruri hai",
    "account band ho jayega",
    "paise wapas milenge",
    "inaam",
    "otp leak",
    "otp leak ho",
    "account bachane",
    "account bachao",
    "link open karo",
    "link click karo",
    "verification code abhi",
    "code send karo",
)

_PROMO_PHRASES = (
    "sale",
    "mega sale",
    "flash sale",
    "grand sale",
    "monsoon sale",
    "diwali sale",
    "end of season",
    "discount",
    "% off",
    "off on",
    "offer",
    "coupon",
    "flat ",
    "deal",
    "buy 1",
    "buy one",
    "combo",
    "clearance",
    "limited time",
    "limited period",
    "shop now",
    "voucher",
    "cashback",
    "free shipping",
    "no cost emi",
    # Hinglish
    "chhoot",
    "muft",
    "sasta",
)

_EVENT_PHRASES = (
    "meeting",
    "event",
    "invitation",
    "invite",
    "wedding",
    "shaadi",
    "baraat",
    "reception",
    "birthday",
    "b'day",
    "bday",
    "anniversary",
    "party",
    "reunion",
    "school",
    "exam",
    "ptm",
    "parents teacher",
    "class",
    "assembly",
    "society",
    "agm",
    "association",
    "resident",
    "meeting invite",
    "calendar",
    "schedule",
    "seminar",
    "workshop",
    "conference",
    "prayer meet",
    "havan",
    "puja",
    "diwali",
    "eid",
    "christmas",
    "holi",
)

_PAYMENT_PHRASES = (
    "upi",
    "gpay",
    "google pay",
    "phonepe",
    "paytm",
    "bhim",
    "netbanking",
    "invoice",
    "receipt",
    "bill",
    "electricity bill",
    "water bill",
    "gas bill",
    "phone bill",
    "payment",
    "paid",
    "pay now",
    "pending payment",
    "due",
    "installment",
    "emi",
    "credited",
    "debited",
    "transferred",
    "transfer",
    "refund",
    "cheque",
    "rupees",
    # Hinglish
    "paisa",
    "paise",
    "rupaye",
    "rupay",
    "bhugtan",
)

_GREETING_PHRASES = (
    "good morning",
    "good night",
    "good evening",
    "good afternoon",
    "shubh prabhat",
    "shubh raatri",
    "suprabhat",
    "namaste",
    "namaskar",
    "sat sri akal",
    "hi",
    "hello",
    "happy birthday",
    "happy anniversary",
    "happy diwali",
    "happy holi",
    "happy new year",
    "happy dussehra",
    "happy raksha bandhan",
    "eid mubarak",
    "merry christmas",
    "🙏",
    "gm",
    "gn",
)

_DEADLINE_PHRASES = (
    "today",
    "tomorrow",
    "tonight",
    "this evening",
    "this morning",
    "this afternoon",
    "in 5 min",
    "in 10 min",
    "in 15 min",
    "in 30 min",
    "in an hour",
    "in the next hour",
    "by 5pm",
    "by 6pm",
    "by 7pm",
    "by 8pm",
    "by 9pm",
    "by 10 am",
    "by noon",
    "before noon",
    "eod",
    "cob",
    "end of day",
    "aaj",       # Hinglish "today"
    "kal",       # Hinglish "tomorrow / yesterday"
    "abhi",      # Hinglish "now"
    "shaam ko",  # Hinglish "in the evening"
    "raat ko",   # Hinglish "at night"
)


_NEGATIONS = ("nothing ", "not ", "no ", "isn't ", "isnt ", "aren't ", "arent ", "won't ", "wont ")


def _is_negated(text: str, index: int) -> bool:
    """Return True when a phrase at ``index`` is preceded by a negation."""
    before = text[max(0, index - 20):index].lower()
    return any(before.endswith(neg) for neg in _NEGATIONS)


def _find_all(phrases: Iterable[str], text: str) -> tuple[str, ...]:
    """Substring match, but short (<=3-char) phrases require word boundaries.

    Also skips phrases preceded by a negation (``"not urgent"``, ``"nothing
    urgent"``) so hedged usage doesn't inflate urgency/scam scores.
    """
    found: list[str] = []
    for phrase in phrases:
        if phrase in found:
            continue
        if len(phrase) <= 3 or (phrase.isalpha() and len(phrase) <= 4):
            pattern = re.compile(rf"\b{re.escape(phrase)}\b", re.IGNORECASE)
            match = pattern.search(text)
            if match and not _is_negated(text, match.start()):
                found.append(phrase)
        else:
            idx = text.find(phrase)
            if idx >= 0 and not _is_negated(text, idx):
                found.append(phrase)
    return tuple(found)


def build_message_features(
    message: MessageRow,
    media: MediaAnalysis | None,
    user_row: UserRow | None,
) -> MessageFeatures:
    """Compute the message-intrinsic feature set (regex + media + text-norm)."""

    combined_raw = message.message_text
    if media and media.text:
        combined_raw = f"{combined_raw}\n{media.text}".strip()
    if media and media.caption:
        combined_raw = f"{combined_raw}\n{media.caption}".strip()

    norm: NormalizedText = normalize_text(combined_raw)
    combined = norm.normalized
    lowered = norm.lowered

    urls = tuple(match.group(0) for match in _URL.finditer(combined))
    phones = tuple(match.group(0) for match in _PHONE.finditer(combined))
    emails = tuple(match.group(0) for match in _EMAIL.finditer(combined))
    money = tuple(match.group(0) for match in _MONEY.finditer(combined))

    mentions = tuple(match.group(1) for match in _MENTION_PATTERN.finditer(combined))
    user_id = user_row.user_id if user_row else ""
    persona = user_row.persona if user_row else ""
    persona_tokens = {token.strip().lower() for token in persona.split() if token.strip()}
    mentions_user = bool(user_id) and any(
        token.lower() == user_id.lower() or token.lower() in persona_tokens
        for token in mentions
        if token
    )

    poster_tags = tuple(media.tags) if media else ()

    # Payment context if any payment signal present — pushes URL risk higher.
    context_payment = bool(
        _find_all(_PAYMENT_PHRASES, lowered) or _find_all(("otp", "verify"), lowered) or money
    )
    url_risk = analyse_urls(urls, context_payment=context_payment)

    return MessageFeatures(
        combined_text=combined,
        lowered_text=lowered,
        has_mention=bool(mentions),
        mentions_user=mentions_user,
        forwarded_count=message.forwarded_count,
        forwarded_many=message.forwarded_count >= 5,
        forwarded_marker=norm.is_forwarded_marker,
        all_caps=norm.all_caps,
        exclamation_count=norm.exclamation_count,
        question_count=norm.question_count,
        emoji_density=norm.emoji_density,
        emoji_tags=norm.emoji_tags,
        urls=urls,
        phones=phones,
        emails=emails,
        money_amounts=money,
        urgency_signals=_find_all(_URGENCY_PHRASES, lowered),
        risk_signals=_find_all(_RISK_PHRASES, lowered),
        promo_signals=_find_all(_PROMO_PHRASES, lowered),
        event_signals=_find_all(_EVENT_PHRASES, lowered),
        payment_signals=_find_all(_PAYMENT_PHRASES, lowered),
        greeting_signals=_find_all(_GREETING_PHRASES, lowered),
        deadlines=_find_all(_DEADLINE_PHRASES, lowered),
        poster_tags=poster_tags,
        url_risk=url_risk,
    )


def build_user_features(user: UserRow | None) -> UserFeatures:
    if user is None:
        return UserFeatures(user_id="")
    denom = user.recent_opens + user.recent_dismissals + user.recent_reports + user.recent_replies + user.recent_mutes
    return UserFeatures(
        user_id=user.user_id,
        persona=user.persona,
        timezone=user.timezone,
        dnd_active=_truthy(user.dnd_active),
        quiet_hours_start=_parse_time(user.quiet_hours_start),
        quiet_hours_end=_parse_time(user.quiet_hours_end),
        open_rate=_rate(user.recent_opens, denom),
        reply_rate=_rate(user.recent_replies, denom),
        dismiss_rate=_rate(user.recent_dismissals, denom),
        report_rate=_rate(user.recent_reports, denom),
        mute_rate=_rate(user.recent_mutes, denom),
        notifications_per_day=user.notifications_per_day,
    )


def build_group_features(
    group: GroupRow | None,
    member: GroupMemberRow | None,
    admins: set[str] | None,
    user_id: str,
) -> GroupFeatures:
    if group is None:
        return GroupFeatures()
    is_admin = bool(admins and user_id in admins) or (member is not None and member.role.lower() == "admin")
    denom = 0.0
    if member is not None:
        denom = member.recent_reads + member.recent_replies + member.recent_dismissals
    return GroupFeatures(
        group_id=group.group_id,
        group_type=group.group_type,
        size=group.size,
        is_admin=is_admin,
        is_muted=member is not None and _truthy(member.is_muted),
        is_broadcast=_truthy(group.is_broadcast),
        member_read_rate=_rate(member.recent_reads if member else 0.0, denom),
        member_reply_rate=_rate(member.recent_replies if member else 0.0, denom),
        member_dismiss_rate=_rate(member.recent_dismissals if member else 0.0, denom),
        member_recent_mentions=member.recent_mentions if member else 0.0,
    )


def build_business_features(
    business: BusinessRow | None,
    history: UserBusinessHistoryRow | None,
) -> BusinessFeatures:
    if business is None:
        return BusinessFeatures()

    # Domain mismatch: sender is using a domain that is not the official one
    # or is a lookalike. Empty domain fields = unknown, not a mismatch.
    off_domain = business.domain.strip().lower()
    sender_domain = business.domain_used_by_sender.strip().lower()
    domain_mismatch = bool(off_domain and sender_domain and off_domain != sender_domain)

    reports_rate = 0.0
    if business.messages_sent_30d > 0:
        reports_rate = business.reports_count / business.messages_sent_30d

    # Derive opt-in / opt-out from real UBH schema when available:
    # * ``allows_promotions`` = 1 → opted in (for promotions)
    # * ``promotions_opted_out_at`` non-empty → opted out
    # * Fallback to old ``opt_in`` / ``opt_out`` cells for fixture tests.
    opted_in = False
    opted_out = False
    if history is not None:
        opted_in = _truthy(history.opt_in) or _truthy(history.allows_promotions)
        opted_out = _truthy(history.opt_out) or bool(history.promotions_opted_out_at)

    activity_count = history.activity_count_180d if history else 0.0
    denom_hist = (
        (history.messages_opened_30d if history else 0.0)
        + (history.messages_dismissed_30d if history else 0.0)
        + (history.messages_replied_30d if history else 0.0)
    )

    return BusinessFeatures(
        business_id=business.business_id,
        display_name=business.display_name,
        brand=business.brand,
        verified=_truthy(business.verified),
        domain=off_domain,
        domain_used_by_sender=sender_domain,
        domain_mismatch=domain_mismatch,
        sender_domain_age_days=business.domain_used_by_sender_age_days,
        category=business.category,
        account_age_days=business.account_age_days,
        reports_count=business.reports_count,
        reports_rate=reports_rate,
        has_relationship=history is not None
        and (activity_count > 0 or bool(history.last_activity_at) or _truthy(history.allows_promotions)),
        opted_in=opted_in,
        opted_out=opted_out,
        orders=history.orders if history else 0.0,
        payments=history.payments if history else 0.0,
        bookings=history.bookings if history else 0.0,
        activity_count=activity_count,
        hist_open_rate=_rate(history.messages_opened_30d if history else 0.0, denom_hist),
        hist_dismiss_rate=_rate(history.messages_dismissed_30d if history else 0.0, denom_hist),
        hist_reply_rate=_rate(history.messages_replied_30d if history else 0.0, denom_hist),
        relationship_reason=history.why_user_knows_account if history else "",
    )


def _in_quiet_hours(now: datetime | None, user: UserFeatures) -> bool:
    if now is None or user.quiet_hours_start is None or user.quiet_hours_end is None:
        return user.dnd_active
    current = now.time()
    start, end = user.quiet_hours_start, user.quiet_hours_end
    if start <= end:
        return start <= current <= end
    return current >= start or current <= end


def build_feature_bundle(
    message: MessageRow,
    dataset: Dataset,
    media: MediaAnalysis | None,
    history_features: HistoricalFeatures,
) -> FeatureBundle:
    """Assemble every feature the classifier / policy engine will need."""

    try:
        conv_type = ConversationType(message.conversation_type or "personal")
    except ValueError:
        conv_type = ConversationType.PERSONAL
    try:
        kind = MediaKind(message.media_type)
    except ValueError:
        kind = MediaKind.NONE

    user_row = dataset.user(message.user_id)
    user = build_user_features(user_row)

    group_row = dataset.group(message.group_id)
    member_row = dataset.member(message.user_id, message.group_id) if group_row else None
    group_admins = dataset.group_admins.get(message.group_id, set())
    group = build_group_features(group_row, member_row, group_admins, message.user_id)

    business_row = dataset.business(message.business_id)
    business_hist = dataset.user_business(message.user_id, message.business_id) if business_row else None
    business = build_business_features(business_row, business_hist)

    message_features = build_message_features(message, media, user_row)

    now = parse_created_at(message.created_at)
    daily_load = dataset.user_daily_load(message.user_id)
    quiet = _in_quiet_hours(now, user)

    return FeatureBundle(
        message=message,
        conversation_type=conv_type,
        media_kind=kind,
        media=media,
        user=user,
        group=group,
        business=business,
        message_features=message_features,
        history=history_features,
        daily_load=daily_load,
        is_in_quiet_hours=quiet,
        now=now,
    )
