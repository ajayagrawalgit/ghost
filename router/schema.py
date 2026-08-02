"""Typed row models for the 12 dataset CSVs.

Every model is *lenient*: unknown columns are ignored, missing string columns
default to empty strings, missing numeric columns default to sensible zeros.

The models accept both the **real** HackerRank column names (via pydantic
``AliasChoices``) and the older test-fixture column names, so unit tests and
the production dataset both load without translation.
"""

from __future__ import annotations

from typing import Any

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator


def _stripped(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _to_int(value: Any) -> int:
    try:
        return int(float(str(value or 0).strip() or 0))
    except (ValueError, TypeError):
        return 0


def _to_float(value: Any) -> float:
    try:
        return float(str(value or 0).strip() or 0)
    except (ValueError, TypeError):
        return 0.0


class _CsvRow(BaseModel):
    """Base for CSV row models. Ignore unknown columns, coerce to str."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)


class MessageRow(_CsvRow):
    """One row of ``dataset/messages.csv`` — the input we must route."""

    message_id: str
    user_id: str = ""
    conversation_type: str = ""
    group_id: str = ""
    business_id: str = ""
    sender_user_id: str = ""
    created_at: str = ""
    message_text: str = ""
    media_type: str = ""
    media_id: str = ""
    forwarded_count: int = 0

    @field_validator("forwarded_count", mode="before")
    @classmethod
    def _fwd(cls, value: Any) -> int:
        return _to_int(value)

    @field_validator(
        "message_id",
        "user_id",
        "conversation_type",
        "group_id",
        "business_id",
        "sender_user_id",
        "created_at",
        "message_text",
        "media_type",
        "media_id",
        mode="before",
    )
    @classmethod
    def _strip(cls, value: Any) -> str:
        return _stripped(value)


class UserRow(_CsvRow):
    """One row of ``dataset/users.csv``.

    Real HackerRank columns:
    ``user_id, do_not_disturb_window, messages_opened_30d,
    messages_replied_30d, notifications_dismissed_30d, messages_reported_30d``.
    """

    user_id: str
    do_not_disturb_window: str = Field(
        default="",
        validation_alias=AliasChoices("do_not_disturb_window", "dnd_window", "quiet_hours"),
    )
    quiet_hours_start: str = ""
    quiet_hours_end: str = ""
    dnd_active: str = ""
    timezone: str = ""
    recent_opens: float = Field(
        default=0.0,
        validation_alias=AliasChoices("recent_opens", "messages_opened_30d"),
    )
    recent_replies: float = Field(
        default=0.0,
        validation_alias=AliasChoices("recent_replies", "messages_replied_30d"),
    )
    recent_dismissals: float = Field(
        default=0.0,
        validation_alias=AliasChoices("recent_dismissals", "notifications_dismissed_30d"),
    )
    recent_reports: float = Field(
        default=0.0,
        validation_alias=AliasChoices("recent_reports", "messages_reported_30d"),
    )
    recent_mutes: float = 0.0
    notifications_per_day: float = 0.0
    preferred_language: str = "en"
    persona: str = ""

    @field_validator(
        "recent_opens",
        "recent_replies",
        "recent_dismissals",
        "recent_reports",
        "recent_mutes",
        "notifications_per_day",
        mode="before",
    )
    @classmethod
    def _num(cls, value: Any) -> float:
        return _to_float(value)


class GroupRow(_CsvRow):
    """One row of ``dataset/groups.csv``.

    Real columns: ``group_id, group_name, group_type, member_count,
    admin_count, created_at, messages_30d``.
    """

    group_id: str
    group_name: str = ""
    group_type: str = ""
    size: int = Field(
        default=0,
        validation_alias=AliasChoices("size", "member_count"),
    )
    admin_count: int = 0
    admin_user_ids: str = ""
    is_broadcast: str = ""
    recent_activity: float = Field(
        default=0.0,
        validation_alias=AliasChoices("recent_activity", "messages_30d"),
    )
    created_at: str = ""

    @field_validator("size", "admin_count", mode="before")
    @classmethod
    def _int(cls, value: Any) -> int:
        return _to_int(value)

    @field_validator("recent_activity", mode="before")
    @classmethod
    def _activity(cls, value: Any) -> float:
        return _to_float(value)


class GroupMemberRow(_CsvRow):
    """One row of ``dataset/group_members.csv``.

    Real columns: ``group_id, user_id, role, joined_at, messages_sent_30d,
    messages_read_30d, replies_sent_30d, notifications_dismissed_30d,
    group_muted_by_user``.
    """

    user_id: str
    group_id: str
    role: str = ""
    is_muted: str = Field(
        default="",
        validation_alias=AliasChoices("is_muted", "group_muted_by_user"),
    )
    messages_sent_30d: float = 0.0
    recent_reads: float = Field(
        default=0.0,
        validation_alias=AliasChoices("recent_reads", "messages_read_30d"),
    )
    recent_replies: float = Field(
        default=0.0,
        validation_alias=AliasChoices("recent_replies", "replies_sent_30d"),
    )
    recent_dismissals: float = Field(
        default=0.0,
        validation_alias=AliasChoices("recent_dismissals", "notifications_dismissed_30d"),
    )
    recent_mentions: float = 0.0
    joined_at: str = ""

    @field_validator(
        "messages_sent_30d",
        "recent_reads",
        "recent_replies",
        "recent_dismissals",
        "recent_mentions",
        mode="before",
    )
    @classmethod
    def _num(cls, value: Any) -> float:
        return _to_float(value)


class BusinessRow(_CsvRow):
    """One row of ``dataset/business_accounts.csv``.

    Real columns: ``business_id, display_name, brand_name, category, verified,
    official_domain, domain_used_by_sender, account_age_days, messages_sent_30d,
    user_reports_30d, domain_used_by_sender_age_days``.
    """

    business_id: str
    display_name: str = ""
    brand: str = Field(
        default="",
        validation_alias=AliasChoices("brand", "brand_name"),
    )
    verified: str = ""
    domain: str = Field(
        default="",
        validation_alias=AliasChoices("domain", "official_domain"),
    )
    domain_used_by_sender: str = ""
    domain_used_by_sender_age_days: float = 0.0
    category: str = ""
    account_age_days: float = 0.0
    messages_sent_30d: float = 0.0
    reports_count: float = Field(
        default=0.0,
        validation_alias=AliasChoices("reports_count", "user_reports_30d"),
    )

    @field_validator(
        "account_age_days",
        "reports_count",
        "messages_sent_30d",
        "domain_used_by_sender_age_days",
        mode="before",
    )
    @classmethod
    def _num(cls, value: Any) -> float:
        return _to_float(value)


class UserBusinessHistoryRow(_CsvRow):
    """One row of ``dataset/user_business_history.csv``.

    Real columns: ``user_id, business_id, why_user_knows_account,
    last_activity_at, allows_promotions, promotions_opted_out_at,
    activity_count_180d, messages_opened_30d, messages_dismissed_30d,
    messages_replied_30d, last_reply_at``.
    """

    user_id: str
    business_id: str
    why_user_knows_account: str = ""
    last_activity_at: str = ""
    allows_promotions: str = ""
    promotions_opted_out_at: str = ""
    activity_count_180d: float = 0.0
    messages_opened_30d: float = 0.0
    messages_dismissed_30d: float = 0.0
    messages_replied_30d: float = 0.0
    last_reply_at: str = ""

    orders: float = 0.0
    bookings: float = 0.0
    payments: float = 0.0
    opt_in: str = ""
    opt_out: str = ""
    last_interaction: str = Field(
        default="",
        validation_alias=AliasChoices("last_interaction", "last_activity_at"),
    )

    @field_validator(
        "orders",
        "bookings",
        "payments",
        "activity_count_180d",
        "messages_opened_30d",
        "messages_dismissed_30d",
        "messages_replied_30d",
        mode="before",
    )
    @classmethod
    def _num(cls, value: Any) -> float:
        return _to_float(value)


class MessageHistoryRow(_CsvRow):
    """One row of ``dataset/message_history.csv``.

    Represents an old message the user has already received.
    """

    message_id: str
    user_id: str = ""
    conversation_type: str = ""
    group_id: str = ""
    business_id: str = ""
    sender_user_id: str = ""
    created_at: str = ""
    message_text: str = ""
    media_type: str = ""
    media_id: str = ""
    forwarded_count: int = 0

    @field_validator("forwarded_count", mode="before")
    @classmethod
    def _fwd(cls, value: Any) -> int:
        return _to_int(value)


class MessageEventRow(_CsvRow):
    """One row of ``dataset/message_events.csv``.

    Real columns: ``user_id, message_id, message_opened, message_replied,
    reaction_time_minutes, notification_dismissed, muted_after_message,
    message_reported``.

    We also expose an ``event_type`` derived at load-time in the dataset
    loader for backward compatibility.
    """

    message_id: str
    user_id: str = ""
    message_opened: int = 0
    message_replied: int = 0
    reaction_time_minutes: float = 0.0
    notification_dismissed: int = 0
    muted_after_message: int = 0
    message_reported: int = 0

    event_type: str = ""
    event_time: str = ""

    @field_validator(
        "message_opened",
        "message_replied",
        "notification_dismissed",
        "muted_after_message",
        "message_reported",
        mode="before",
    )
    @classmethod
    def _bool(cls, value: Any) -> int:
        return _to_int(value)

    @field_validator("reaction_time_minutes", mode="before")
    @classmethod
    def _num(cls, value: Any) -> float:
        return _to_float(value)


class ImageRow(_CsvRow):
    image_id: str
    file_path: str = ""


class VoiceRow(_CsvRow):
    voice_id: str = Field(
        default="",
        validation_alias=AliasChoices("voice_id", "voice_note_id"),
    )
    file_path: str = ""


class DailySummaryRow(_CsvRow):
    """One row of ``dataset/daily_notification_summary.csv``.

    Real columns: ``user_id, date, notifications_sent, notifications_dismissed``.
    """

    user_id: str
    date: str = ""
    notifications_sent: float = 0.0
    notifications_opened: float = 0.0
    notifications_dismissed: float = 0.0

    @field_validator(
        "notifications_sent",
        "notifications_opened",
        "notifications_dismissed",
        mode="before",
    )
    @classmethod
    def _num(cls, value: Any) -> float:
        return _to_float(value)


class SampleMessageRow(_CsvRow):
    """One row of ``dataset/sample_messages.csv``.

    Real dataset ships the full message columns *plus* the label columns.
    """

    message_id: str
    user_id: str = ""
    conversation_type: str = ""
    group_id: str = ""
    business_id: str = ""
    sender_user_id: str = ""
    created_at: str = ""
    message_text: str = ""
    media_type: str = ""
    media_id: str = ""
    forwarded_count: int = 0

    action: str = ""
    message_type: str = ""
    reason: str = ""
    confidence: float = 0.0
    evidence_message_ids: str = ""

    @field_validator("confidence", mode="before")
    @classmethod
    def _num(cls, value: Any) -> float:
        return _to_float(value)

    @field_validator("forwarded_count", mode="before")
    @classmethod
    def _fwd(cls, value: Any) -> int:
        return _to_int(value)


class OutputRow(BaseModel):
    """One row of the produced ``output.csv``."""

    model_config = ConfigDict(frozen=True)

    message_id: str
    action: str
    message_type: str
    reason: str
    confidence: float = Field(ge=0.0, le=1.0)
    evidence_message_ids: str


OUTPUT_COLUMNS: tuple[str, ...] = (
    "message_id",
    "action",
    "message_type",
    "reason",
    "confidence",
    "evidence_message_ids",
)
