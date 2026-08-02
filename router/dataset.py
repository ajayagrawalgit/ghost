"""Dataset loader + lookup indexes.

One :class:`Dataset` instance owns every CSV as an indexed structure so the
pipeline can resolve any joined context in O(1) or O(k) with ``k`` = number
of relevant historical messages.

Design notes
------------
* Loading tolerates missing files: e.g. a user might not have a business
  history row, or ``sample_messages.csv`` may be absent for the real test
  set. Missing files produce empty indexes with warnings.
* Loading tolerates extra columns and empty cells (see ``schema._CsvRow``).
* Historical messages are pre-sorted by ``created_at`` descending so the
  retrieval layer can slice top-k without re-sorting per query.
"""

from __future__ import annotations

import csv
import logging
from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from router.schema import (
    BusinessRow,
    DailySummaryRow,
    GroupMemberRow,
    GroupRow,
    ImageRow,
    MessageEventRow,
    MessageHistoryRow,
    MessageRow,
    SampleMessageRow,
    UserBusinessHistoryRow,
    UserRow,
    VoiceRow,
)

logger = logging.getLogger("router.dataset")


def _iter_csv_rows(path: Path) -> Iterator[dict[str, str]]:
    """Yield dict rows from a UTF-8 CSV. Missing files yield nothing."""
    if not path.is_file():
        logger.warning("dataset file missing path=%s", path)
        return
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            yield {(key or ""): (value or "") for key, value in row.items()}


def _parse_dnd_window(value: str) -> tuple[str, str]:
    """Split a ``HH:MM-HH:MM`` DND window into start/end.

    Real dataset uses this compact format. Returns empty strings when the
    input is not recognisable.
    """
    if not value:
        return "", ""
    text = value.strip()
    for sep in ("-", "\u2013", "to", "TO"):
        if sep in text:
            left, right = text.split(sep, 1)
            return left.strip(), right.strip()
    return "", ""


def _parse_created_at(value: str) -> datetime | None:
    """Parse a timestamp string. Return ``None`` on failure.

    Accepts ISO-8601 with or without timezone, and the common ``%Y-%m-%d
    %H:%M:%S`` style.
    """
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                return datetime.strptime(value, fmt)
            except ValueError:
                continue
    return None


@dataclass(frozen=True)
class Dataset:
    """Immutable snapshot of the dataset with all lookup indexes built.

    Prefer ``Dataset.load(base_dir)``. Direct construction is only used in
    tests that stitch handcrafted rows together.
    """

    base_dir: Path
    messages: list[MessageRow]
    users: dict[str, UserRow]
    groups: dict[str, GroupRow]
    group_admins: dict[str, set[str]]
    members: dict[tuple[str, str], GroupMemberRow]
    businesses: dict[str, BusinessRow]
    user_business_history: dict[tuple[str, str], UserBusinessHistoryRow]
    images: dict[str, ImageRow]
    voices: dict[str, VoiceRow]
    daily_summary: dict[tuple[str, str], DailySummaryRow]
    daily_summary_by_user: dict[str, list[DailySummaryRow]]
    sample_messages: dict[str, SampleMessageRow]

    _history_all: list[MessageHistoryRow] = field(default_factory=list)
    _history_by_user: dict[str, list[MessageHistoryRow]] = field(default_factory=dict)
    _history_by_group: dict[str, list[MessageHistoryRow]] = field(default_factory=dict)
    _history_by_sender: dict[str, list[MessageHistoryRow]] = field(default_factory=dict)
    _history_by_business: dict[str, list[MessageHistoryRow]] = field(default_factory=dict)
    _history_by_id: dict[str, MessageHistoryRow] = field(default_factory=dict)
    _events_by_message: dict[str, list[MessageEventRow]] = field(default_factory=dict)
    _events_by_user: dict[str, list[MessageEventRow]] = field(default_factory=dict)

    # ------------------------------------------------------------------
    # Convenience lookups
    # ------------------------------------------------------------------

    def user(self, user_id: str) -> UserRow | None:
        return self.users.get(user_id)

    def group(self, group_id: str) -> GroupRow | None:
        if not group_id:
            return None
        return self.groups.get(group_id)

    def business(self, business_id: str) -> BusinessRow | None:
        if not business_id:
            return None
        return self.businesses.get(business_id)

    def member(self, user_id: str, group_id: str) -> GroupMemberRow | None:
        if not user_id or not group_id:
            return None
        return self.members.get((user_id, group_id))

    def user_business(self, user_id: str, business_id: str) -> UserBusinessHistoryRow | None:
        if not user_id or not business_id:
            return None
        return self.user_business_history.get((user_id, business_id))

    def image(self, image_id: str) -> ImageRow | None:
        if not image_id:
            return None
        return self.images.get(image_id)

    def voice(self, voice_id: str) -> VoiceRow | None:
        if not voice_id:
            return None
        return self.voices.get(voice_id)

    def user_daily_load(self, user_id: str, date: str | None = None) -> float:
        """Return the notifications-per-day count for a user.

        If ``date`` is provided, use that specific day; else average across
        the last few available days for the user.
        """
        if date:
            row = self.daily_summary.get((user_id, date))
            return row.notifications_sent if row else 0.0
        rows = self.daily_summary_by_user.get(user_id, [])
        if not rows:
            return 0.0
        recent = rows[-min(len(rows), 7):]
        return sum(item.notifications_sent for item in recent) / max(len(recent), 1)

    # ------------------------------------------------------------------
    # Historical retrieval helpers
    # ------------------------------------------------------------------

    def history_for_user(self, user_id: str, limit: int | None = None) -> list[MessageHistoryRow]:
        rows = self._history_by_user.get(user_id, [])
        return rows if limit is None else rows[:limit]

    def history_for_user_in_group(self, user_id: str, group_id: str, limit: int | None = None) -> list[MessageHistoryRow]:
        rows = [item for item in self._history_by_group.get(group_id, []) if item.user_id == user_id]
        return rows if limit is None else rows[:limit]

    def history_for_user_from_sender(
        self, user_id: str, sender_user_id: str, limit: int | None = None
    ) -> list[MessageHistoryRow]:
        rows = [item for item in self._history_by_sender.get(sender_user_id, []) if item.user_id == user_id]
        return rows if limit is None else rows[:limit]

    def history_for_user_from_business(
        self, user_id: str, business_id: str, limit: int | None = None
    ) -> list[MessageHistoryRow]:
        rows = [item for item in self._history_by_business.get(business_id, []) if item.user_id == user_id]
        return rows if limit is None else rows[:limit]

    def history_by_id(self, message_id: str) -> MessageHistoryRow | None:
        return self._history_by_id.get(message_id)

    def events_for_message(self, message_id: str) -> list[MessageEventRow]:
        return self._events_by_message.get(message_id, [])

    def events_for_user(self, user_id: str) -> list[MessageEventRow]:
        return self._events_by_user.get(user_id, [])

    # ------------------------------------------------------------------
    # Constructor
    # ------------------------------------------------------------------

    @classmethod
    def load(cls, base_dir: Path | str) -> Dataset:
        """Load every CSV under ``base_dir`` into a :class:`Dataset`."""

        root = Path(base_dir)

        messages = [MessageRow(**row) for row in _iter_csv_rows(root / "messages.csv")]

        users_raw = [UserRow(**row) for row in _iter_csv_rows(root / "users.csv")]
        # Derive quiet_hours_start/end from ``do_not_disturb_window`` when the
        # real dataset provides a single "HH:MM-HH:MM" window.
        for user_row in users_raw:
            if user_row.do_not_disturb_window and not user_row.quiet_hours_start:
                dnd_start, dnd_end = _parse_dnd_window(user_row.do_not_disturb_window)
                if dnd_start or dnd_end:
                    object.__setattr__(user_row, "quiet_hours_start", dnd_start)
                    object.__setattr__(user_row, "quiet_hours_end", dnd_end)
        users = {item.user_id: item for item in users_raw if item.user_id}

        groups_raw = [GroupRow(**row) for row in _iter_csv_rows(root / "groups.csv")]
        groups = {item.group_id: item for item in groups_raw if item.group_id}
        group_admins: dict[str, set[str]] = {grp.group_id: set() for grp in groups_raw}
        for grp in groups_raw:
            admins = {token.strip() for token in grp.admin_user_ids.replace(",", ";").split(";") if token.strip()}
            if admins:
                group_admins[grp.group_id].update(admins)

        members_raw = [GroupMemberRow(**row) for row in _iter_csv_rows(root / "group_members.csv")]
        members = {(item.user_id, item.group_id): item for item in members_raw if item.user_id and item.group_id}
        # Real dataset encodes admin role in ``group_members.role`` — surface that.
        for member in members_raw:
            if member.role.strip().lower() == "admin" and member.user_id and member.group_id:
                group_admins.setdefault(member.group_id, set()).add(member.user_id)

        businesses_raw = [BusinessRow(**row) for row in _iter_csv_rows(root / "business_accounts.csv")]
        businesses = {item.business_id: item for item in businesses_raw if item.business_id}

        ubh_raw = [UserBusinessHistoryRow(**row) for row in _iter_csv_rows(root / "user_business_history.csv")]
        user_business_history = {
            (item.user_id, item.business_id): item for item in ubh_raw if item.user_id and item.business_id
        }

        images_raw = [ImageRow(**row) for row in _iter_csv_rows(root / "images.csv")]
        images = {item.image_id: item for item in images_raw if item.image_id}

        voices_raw = [VoiceRow(**row) for row in _iter_csv_rows(root / "voice_notes.csv")]
        voices = {item.voice_id: item for item in voices_raw if item.voice_id}

        daily_raw = [DailySummaryRow(**row) for row in _iter_csv_rows(root / "daily_notification_summary.csv")]
        daily_summary = {(item.user_id, item.date): item for item in daily_raw if item.user_id}
        daily_by_user: dict[str, list[DailySummaryRow]] = defaultdict(list)
        for row in sorted(daily_raw, key=lambda item: item.date):
            daily_by_user[row.user_id].append(row)

        samples_raw = [SampleMessageRow(**row) for row in _iter_csv_rows(root / "sample_messages.csv")]
        sample_messages = {item.message_id: item for item in samples_raw if item.message_id}

        history_raw = [MessageHistoryRow(**row) for row in _iter_csv_rows(root / "message_history.csv")]
        history_raw.sort(key=lambda item: _parse_created_at(item.created_at) or datetime.min, reverse=True)
        history_by_user: dict[str, list[MessageHistoryRow]] = defaultdict(list)
        history_by_group: dict[str, list[MessageHistoryRow]] = defaultdict(list)
        history_by_sender: dict[str, list[MessageHistoryRow]] = defaultdict(list)
        history_by_business: dict[str, list[MessageHistoryRow]] = defaultdict(list)
        history_by_id: dict[str, MessageHistoryRow] = {}
        for row in history_raw:
            history_by_id[row.message_id] = row
            if row.user_id:
                history_by_user[row.user_id].append(row)
            if row.group_id:
                history_by_group[row.group_id].append(row)
            if row.sender_user_id:
                history_by_sender[row.sender_user_id].append(row)
            if row.business_id:
                history_by_business[row.business_id].append(row)

        events_raw = [MessageEventRow(**row) for row in _iter_csv_rows(root / "message_events.csv")]
        # Derive a coarse ``event_type`` field from the boolean flag columns so
        # downstream retrieval/safety code can stay simple.
        for event in events_raw:
            if event.event_type:
                continue
            if event.message_reported:
                event.event_type = "reported"
            elif event.muted_after_message:
                event.event_type = "muted"
            elif event.notification_dismissed:
                event.event_type = "dismissed"
            elif event.message_replied:
                event.event_type = "replied"
            elif event.message_opened:
                event.event_type = "opened"
            else:
                event.event_type = "ignored"

        events_by_message: dict[str, list[MessageEventRow]] = defaultdict(list)
        events_by_user: dict[str, list[MessageEventRow]] = defaultdict(list)
        for row in events_raw:
            if row.message_id:
                events_by_message[row.message_id].append(row)
            if row.user_id:
                events_by_user[row.user_id].append(row)

        return cls(
            base_dir=root,
            messages=messages,
            users=users,
            groups=groups,
            group_admins=group_admins,
            members=members,
            businesses=businesses,
            user_business_history=user_business_history,
            images=images,
            voices=voices,
            daily_summary=daily_summary,
            daily_summary_by_user=dict(daily_by_user),
            sample_messages=sample_messages,
            _history_all=history_raw,
            _history_by_user=dict(history_by_user),
            _history_by_group=dict(history_by_group),
            _history_by_sender=dict(history_by_sender),
            _history_by_business=dict(history_by_business),
            _history_by_id=history_by_id,
            _events_by_message=dict(events_by_message),
            _events_by_user=dict(events_by_user),
        )


def parse_created_at(value: str) -> datetime | None:
    """Public helper mirroring :func:`_parse_created_at`."""
    return _parse_created_at(value)


def iter_messages(dataset: Dataset) -> Iterable[MessageRow]:
    """Iterate over every incoming message in ``messages.csv`` order."""
    return iter(dataset.messages)
