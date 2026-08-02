"""Historical evidence retrieval.

Given an incoming message + dataset, pick the top-k historical messages
that best support the routing decision. Rankings combine:

* **Scope match** — same (user, sender), (user, group), or (user, business)
  channel gets a boost.
* **Lexical overlap** — Jaccard over normalized token sets.
* **Reaction weight** — historical messages the user *reported* or *muted*
  matter for scam/spam decisions; ones they *replied* to matter for
  personal urgency.

Output goes into :class:`~router.features.HistoricalFeatures` and, on the
final row, is projected to the ``evidence_message_ids`` column.

Everything here is deterministic and offline. No embeddings; no LLM.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

from router.dataset import Dataset
from router.features import HistoricalFeatures
from router.schema import MessageHistoryRow, MessageRow

_TOKEN = re.compile(r"[A-Za-z0-9]{3,}")
_STOPWORDS: frozenset[str] = frozenset(
    {
        "the",
        "and",
        "for",
        "you",
        "your",
        "are",
        "with",
        "this",
        "that",
        "have",
        "has",
        "was",
        "will",
        "from",
        "but",
        "not",
        "our",
        "out",
        "any",
        "one",
        "get",
        "got",
        "https",
        "http",
        "www",
        "com",
        "org",
        "net",
    }
)


def _tokens(text: str) -> set[str]:
    return {word.lower() for word in _TOKEN.findall(text) if word.lower() not in _STOPWORDS}


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    intersection = len(left & right)
    if intersection == 0:
        return 0.0
    return intersection / len(left | right)


@dataclass(frozen=True)
class RankedHistory:
    row: MessageHistoryRow
    similarity: float
    scope_boost: float
    reactions: Counter[str]

    @property
    def score(self) -> float:
        return round(self.similarity + self.scope_boost, 5)


class HistoryRetriever:
    """Rank historical rows for the current message."""

    def __init__(self, dataset: Dataset, max_candidates: int = 200, top_k: int = 3) -> None:
        self._dataset = dataset
        self._max_candidates = max_candidates
        self._top_k = top_k

    def retrieve(self, message: MessageRow) -> HistoricalFeatures:
        current_tokens = _tokens(message.message_text)
        current_media = bool(message.media_id)
        current_conv = message.conversation_type
        candidates = self._candidates(message)

        ranked: list[RankedHistory] = []
        for row, scope_boost in candidates:
            similarity = _jaccard(current_tokens, _tokens(row.message_text))
            # Media-type match boost: promotion posters look similar to
            # historical promotion posters even when text overlap is thin.
            structural_boost = 0.0
            if current_media and bool(row.media_id) and message.media_type == row.media_type:
                structural_boost += 0.10
            if current_conv and current_conv == row.conversation_type:
                structural_boost += 0.05
            if similarity == 0.0 and scope_boost == 0.0 and structural_boost == 0.0:
                continue
            reactions = Counter(event.event_type.lower() for event in self._dataset.events_for_message(row.message_id))
            ranked.append(
                RankedHistory(
                    row=row,
                    similarity=round(similarity + structural_boost, 5),
                    scope_boost=round(scope_boost, 5),
                    reactions=reactions,
                )
            )

        # Deterministic sort: by score DESC, then similarity DESC, then created_at DESC (already sorted), then id ASC.
        ranked.sort(key=lambda item: (item.score, item.similarity, item.row.message_id), reverse=True)
        top = ranked[: self._top_k]
        return HistoricalFeatures(
            similar_message_ids=tuple(item.row.message_id for item in top),
            repetition_score=round(min(1.0, sum(item.similarity for item in top) / max(len(top), 1)), 4),
            ignored_similar_count=sum(item.reactions.get("dismissed", 0) for item in ranked),
            replied_similar_count=sum(item.reactions.get("replied", 0) for item in ranked),
            reported_similar_count=sum(
                item.reactions.get("reported", 0) + item.reactions.get("muted", 0) for item in ranked
            ),
            top_similarity=round(top[0].similarity, 4) if top else 0.0,
        )

    def evidence_ids(self, message: MessageRow) -> tuple[str, ...]:
        """Convenience shortcut used by ``pipeline`` when we only want ids."""
        return self.retrieve(message).similar_message_ids

    # ------------------------------------------------------------------

    def _candidates(self, message: MessageRow) -> list[tuple[MessageHistoryRow, float]]:
        seen: dict[str, tuple[MessageHistoryRow, float]] = {}

        def _add(rows: Iterable[MessageHistoryRow], boost: float) -> None:
            for row in rows:
                existing = seen.get(row.message_id)
                if existing is None or existing[1] < boost:
                    seen[row.message_id] = (row, boost)

        if message.user_id and message.sender_user_id:
            _add(self._dataset.history_for_user_from_sender(message.user_id, message.sender_user_id), 0.35)
        if message.user_id and message.group_id:
            _add(self._dataset.history_for_user_in_group(message.user_id, message.group_id), 0.30)
        if message.user_id and message.business_id:
            _add(self._dataset.history_for_user_from_business(message.user_id, message.business_id), 0.30)
        if message.user_id:
            _add(self._dataset.history_for_user(message.user_id, limit=self._max_candidates), 0.0)

        return list(seen.values())[: self._max_candidates]
