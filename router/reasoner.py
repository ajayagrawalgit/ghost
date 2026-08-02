"""Natural-language reason generator.

Turns the deterministic decision + supporting signals into a short,
human-readable sentence a judge (or an end user) can understand.

Design rules:

* Prefer plain English. No score dumps unless there's nothing else.
* Prefer nouns and verbs the user can verify against the raw message.
* Cite up to two supporting historical messages by role (dismissed X
  similar posters, reported the same sender previously).
* Cap at ~240 chars — keeps the CSV cell readable.
"""

from __future__ import annotations

from router.classifier import ClassificationResult
from router.enums import ConversationType, MessageType, RouterAction
from router.features import FeatureBundle
from router.policy import PolicyDecision
from router.safety import SafetyReport

_MAX_LEN = 240


def _channel(bundle: FeatureBundle) -> str:
    if bundle.conversation_type is ConversationType.PERSONAL:
        return "personal chat"
    if bundle.conversation_type is ConversationType.GROUP:
        gtype = bundle.group.group_type.lower() or "group"
        base = f"{gtype} group" if gtype != "group" else "group"
        if bundle.group.is_muted:
            base = f"muted {base}"
        return base
    if bundle.conversation_type is ConversationType.BUSINESS:
        biz = bundle.business
        state = "verified " if biz.verified else "unverified "
        rel = "with an active relationship" if biz.has_relationship else "with no prior relationship"
        return f"{state}business account {rel}"
    return "channel"


def _history_note(bundle: FeatureBundle) -> str:
    history = bundle.history
    hints: list[str] = []
    if history.reported_similar_count:
        hints.append(f"user reported {history.reported_similar_count} similar message(s)")
    if history.ignored_similar_count >= 3:
        hints.append(f"user dismissed {history.ignored_similar_count} similar in the past")
    if history.replied_similar_count:
        hints.append(f"user replied to {history.replied_similar_count} similar before")
    if not hints and history.similar_message_ids:
        hints.append(f"cited {len(history.similar_message_ids)} similar past message(s)")
    return "; ".join(hints)


def _content_note(bundle: FeatureBundle, msg_type: MessageType) -> str:
    msg = bundle.message_features
    if msg_type is MessageType.SCAM:
        reasons: list[str] = []
        if msg.risk_signals:
            reasons.append(f"risk phrases {list(msg.risk_signals)[:2]}")
        if msg.url_risk.score >= 0.3:
            reasons.append(f"risky link ({', '.join(list(msg.url_risk.reasons)[:2])})")
        if msg.forwarded_many:
            reasons.append(f"forwarded {msg.forwarded_count}×")
        return "; ".join(reasons) or "matches scam patterns"
    if msg_type is MessageType.URGENT:
        parts = [f"urgency word '{tok}'" for tok in msg.urgency_signals[:2]]
        if msg.mentions_user:
            parts.insert(0, "directly @mentions the user")
        if msg.deadlines:
            parts.append(f"deadline '{msg.deadlines[0]}'")
        return "; ".join(parts) or "explicit urgency signals"
    if msg_type is MessageType.PAYMENT:
        parts: list[str] = []
        if msg.money_amounts:
            parts.append(f"money mentioned ({msg.money_amounts[0]})")
        if msg.payment_signals:
            parts.append(f"payment intent '{msg.payment_signals[0]}'")
        if msg.deadlines:
            parts.append(f"deadline '{msg.deadlines[0]}'")
        return "; ".join(parts) or "payment intent detected"
    if msg_type is MessageType.EVENT:
        parts = [f"event keyword '{tok}'" for tok in msg.event_signals[:2]]
        if msg.deadlines:
            parts.append(f"time '{msg.deadlines[0]}'")
        return "; ".join(parts) or "event announcement"
    if msg_type is MessageType.PROMOTION:
        return "; ".join(f"promo keyword '{tok}'" for tok in msg.promo_signals[:2]) or "promotional content"
    if msg_type is MessageType.BUSINESS_UPDATE:
        return "order/delivery/payment update from a business you transact with"
    if msg_type is MessageType.GREETING:
        return "; ".join(f"'{tok}'" for tok in msg.greeting_signals[:2]) or "greeting"
    if msg_type is MessageType.FORWARD:
        return f"forwarded {msg.forwarded_count}× — likely broadcast"
    if msg_type is MessageType.SPAM:
        return "repetitive / unwanted content pattern"
    if msg_type is MessageType.PERSONAL:
        return "personal message"
    return ""


def _action_verb(action: RouterAction) -> str:
    if action is RouterAction.NOTIFY:
        return "Notify now"
    if action is RouterAction.DIGEST:
        return "Batch into digest"
    return "Mute"


def generate(
    bundle: FeatureBundle,
    safety: SafetyReport,
    classification: ClassificationResult,
    decision: PolicyDecision,
) -> str:
    """Return a short human-readable reason for the decision."""

    channel = _channel(bundle)
    content = _content_note(bundle, classification.message_type)
    history = _history_note(bundle)
    verb = _action_verb(decision.action)

    parts: list[str] = []
    parts.append(f"{verb} — {classification.message_type.value} from {channel}")
    if content:
        parts.append(content)
    if decision.action is RouterAction.MUTE and safety.scam_score >= 0.4:
        parts.append(f"scam risk {safety.scam_score:.2f}")
    if bundle.is_in_quiet_hours and decision.action is RouterAction.DIGEST:
        parts.append("user in quiet hours")
    if bundle.daily_load >= 40 and decision.action is RouterAction.DIGEST:
        parts.append(f"user already got {int(bundle.daily_load)} notifications today")
    if bundle.group.is_muted and bundle.message_features.mentions_user:
        parts.append("muted group but user is @mentioned")
    if history:
        parts.append(history)
    if "escalate_business_update" in decision.fired_rules:
        parts.append("actionable update from a business you transact with")
    if "escalate_payment_trusted" in decision.fired_rules:
        parts.append("trusted-channel payment ask with same-day deadline")

    reason = ". ".join(parts).replace("..", ".")
    if len(reason) > _MAX_LEN:
        reason = reason[: _MAX_LEN - 1] + "…"
    return reason
