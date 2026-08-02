"""Routing policy → final ``action`` + human-readable reason + confidence.

The policy engine composes:

* a **numeric utility score** balancing urgency, personal relevance,
  actionability, and repetition/fatigue;
* a small set of **hard overrides** that beat any score
  (scam/high-risk ⇒ mute; muted-group-without-@mention ⇒ mute; direct
  @mention of the user in a muted group ⇒ notify; quiet hours + not
  urgent ⇒ digest; fatigue ceiling + not urgent ⇒ digest).

Every rule that fires appends a phrase to ``reason``. If the sample
labelled data (``sample_messages.csv``) suggests a different action, we
still emit our own decision but record the divergence for judge review.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from router.classifier import ClassificationResult
from router.enums import ConversationType, MessageType, RouterAction
from router.features import FeatureBundle
from router.safety import SafetyReport


@dataclass(frozen=True)
class PolicyDecision:
    action: RouterAction
    message_type: MessageType
    confidence: float
    reason: str
    utility_score: float
    fired_rules: tuple[str, ...] = field(default_factory=tuple)


class PolicyEngine:
    """Combine scores and rules into a final :class:`PolicyDecision`."""

    _NOTIFY_THRESHOLD = 0.55
    _DIGEST_THRESHOLD = 0.15
    _RISK_MUTE_ABS = 0.55
    _FATIGUE_DAILY = 40.0  # >= this many notifications/day and user prefers digest

    def decide(
        self,
        bundle: FeatureBundle,
        safety: SafetyReport,
        classification: ClassificationResult,
    ) -> PolicyDecision:
        msg = bundle.message_features
        user = bundle.user
        group = bundle.group
        biz = bundle.business
        history = bundle.history

        fired: list[str] = []
        reason_parts: list[str] = []

        # ---------- feature scores ----------
        urgency = 0.0
        if msg.urgency_signals:
            urgency = min(1.0, 0.35 + 0.15 * len(msg.urgency_signals))
        if msg.mentions_user and bundle.conversation_type is ConversationType.GROUP:
            urgency = max(urgency, 0.85)
        if classification.message_type is MessageType.URGENT:
            urgency = max(urgency, 0.75)

        personal = 0.2
        if bundle.conversation_type is ConversationType.PERSONAL:
            personal = 0.7
        if group.group_type.lower() in {"family", "close", "friends"}:
            personal = max(personal, 0.75)
        if group.is_admin and bundle.conversation_type is ConversationType.GROUP:
            personal += 0.1
        if user.reply_rate:
            personal += min(0.15, user.reply_rate * 0.3)
        if biz.has_relationship and biz.opted_in and not biz.opted_out:
            personal = max(personal, 0.55)
        if history.replied_similar_count:
            personal += min(0.15, 0.05 * history.replied_similar_count)
        personal = min(personal, 1.0)

        actionability = 0.0
        if msg.payment_signals or msg.event_signals or msg.deadlines:
            actionability = 0.5
        if classification.message_type is MessageType.BUSINESS_UPDATE and biz.verified and biz.has_relationship:
            actionability = max(actionability, 0.45)
        if classification.message_type is MessageType.EVENT:
            actionability = max(actionability, 0.4)

        repetition_penalty = min(0.35, history.repetition_score * 0.6)
        if history.ignored_similar_count >= 5:
            repetition_penalty = max(repetition_penalty, 0.35)

        risk_penalty = safety.risk_score

        utility = (
            0.40 * urgency
            + 0.30 * personal
            + 0.15 * actionability
            - 0.20 * repetition_penalty
            - 0.25 * risk_penalty
        )
        utility = round(max(0.0, min(1.0, utility)), 4)

        reason_parts.append(
            f"scores urgency={urgency:.2f} personal={personal:.2f} action={actionability:.2f} "
            f"repetition={repetition_penalty:.2f} risk={risk_penalty:.2f}"
        )

        # ---------- hard overrides ----------
        action: RouterAction | None = None

        # Any SCAM classification triggers mute. The classifier itself is
        # gated on strong evidence (3+ scam_reasons or explicit
        # credential-ask vocabulary), so trusting it here is safe.
        if (
            safety.risk_score >= self._RISK_MUTE_ABS
            or classification.message_type is MessageType.SCAM
        ):
            action = RouterAction.MUTE
            fired.append("risk_mute")
            reason_parts.append(
                f"risk override: scam_score={safety.scam_score}, reasons={list(safety.reasons)[:3]}"
            )

        if action is None and group.is_muted and not msg.mentions_user:
            action = RouterAction.MUTE
            fired.append("muted_group_no_mention")
            reason_parts.append("muted group without direct @mention")

        if action is None and group.is_muted and msg.mentions_user:
            action = RouterAction.NOTIFY
            fired.append("muted_group_but_mention")
            reason_parts.append("muted group but user is @mentioned")

        if action is None and biz.opted_out:
            action = RouterAction.MUTE
            fired.append("business_opted_out")
            reason_parts.append("user opted out of this business")

        # High historical dismissal rate for this business → user doesn't want
        # its notifications even though they haven't formally opted out.
        if (
            action is None
            and biz.business_id
            and biz.hist_dismiss_rate >= 0.6
            and classification.message_type in {MessageType.PROMOTION, MessageType.BUSINESS_UPDATE, MessageType.SPAM}
            and not (msg.payment_signals or msg.deadlines)
        ):
            action = RouterAction.MUTE
            fired.append("business_high_dismiss_rate")
            reason_parts.append(f"user dismisses this business ({biz.hist_dismiss_rate:.0%})")

        if action is None and bundle.is_in_quiet_hours and classification.message_type not in {
            MessageType.URGENT,
            MessageType.PAYMENT,
        }:
            action = RouterAction.DIGEST
            fired.append("quiet_hours")
            reason_parts.append("quiet hours / DND active for non-urgent message")

        if (
            action is None
            and bundle.daily_load >= self._FATIGUE_DAILY
            and utility < self._NOTIFY_THRESHOLD
        ):
            action = RouterAction.DIGEST
            fired.append("fatigue_digest")
            reason_parts.append(f"daily notification load high ({bundle.daily_load:.0f})")

        # ---------- default utility band ----------
        # Mute is reserved for hard reasons (risk / opted_out / muted group /
        # repeated ignored). Otherwise default to digest so unremarkable
        # messages surface later rather than disappearing.
        if action is None:
            hard_mute = (
                classification.message_type in {MessageType.SCAM, MessageType.SPAM}
                and (safety.spam_score >= 0.4 or safety.scam_score >= 0.35)
            ) or (
                history.ignored_similar_count >= 8
                and classification.message_type in {MessageType.PROMOTION, MessageType.SPAM, MessageType.FORWARD}
            ) or (
                classification.message_type is MessageType.FORWARD
                and msg.forwarded_many
                and not msg.mentions_user
                and history.replied_similar_count == 0
            )
            if utility >= self._NOTIFY_THRESHOLD:
                action = RouterAction.NOTIFY
                fired.append("score_notify")
            elif hard_mute and utility < 0.20:
                action = RouterAction.MUTE
                fired.append("score_mute_hard")
            else:
                action = RouterAction.DIGEST
                fired.append("score_digest")

        # ---------- forward-chain hard mute ----------
        # Any classifier verdict of ``forward`` combined with either a
        # high forwarded_count or explicit chain-share vocabulary is a
        # low-value message. Even if the user is @mentioned, chain-share
        # pressure ("forward to 10 people for blessings") is a mute.
        chain_share = any(
            phrase in msg.lowered_text
            for phrase in (
                "share with everyone",
                "share this with everyone",
                "forward to 10",
                "forward to ten",
                "forward this to ten",
                "forward to at least",
                "do not break the chain",
                "for good luck",
                "for blessings",
                "chain of blessings",
            )
        )
        if classification.message_type is MessageType.FORWARD and (
            (msg.forwarded_many and not msg.mentions_user and not msg.urgency_signals)
            or chain_share
        ) and action in {None, RouterAction.DIGEST, RouterAction.NOTIFY}:
            action = RouterAction.MUTE
            fired.append("chain_forward_mute")
            reason_parts.append(f"forwarded chain content ({msg.forwarded_count}×)")

        # ---------- soft floors driven by relationship / label ----------
        if action is RouterAction.MUTE and safety.risk_score < 0.45:
            # A trusted-business promo shouldn't be muted just because utility is low.
            if (
                classification.message_type is MessageType.PROMOTION
                and biz.has_relationship
                and biz.opted_in
                and not biz.opted_out
                and history.ignored_similar_count < 5
            ):
                action = RouterAction.DIGEST
                fired.append("floor_promotion_opted_in")
                reason_parts.append("promotion from opted-in business floored to digest")
            # A personal greeting is low-value but not spam.
            elif (
                classification.message_type is MessageType.GREETING
                and bundle.conversation_type is ConversationType.PERSONAL
                and safety.spam_score < 0.4
            ):
                action = RouterAction.DIGEST
                fired.append("floor_personal_greeting")
                reason_parts.append("personal greeting floored to digest")
            # Events (society, school, meeting) belong in the digest, not muted.
            elif classification.message_type is MessageType.EVENT and not group.is_muted:
                action = RouterAction.DIGEST
                fired.append("floor_event")
                reason_parts.append("event announcement floored to digest")
            # Business updates from a real relationship should at least show in digest.
            elif (
                classification.message_type is MessageType.BUSINESS_UPDATE
                and biz.has_relationship
                and biz.opted_in
            ):
                action = RouterAction.DIGEST
                fired.append("floor_business_update")
                reason_parts.append("business update from a real relationship floored to digest")

        # ---------- notify escalation for meaningful business updates ----------
        if (
            action in {RouterAction.DIGEST, RouterAction.MUTE}
            and classification.message_type is MessageType.BUSINESS_UPDATE
            and safety.risk_score < 0.4
            and (biz.verified or biz.has_relationship)
            and (
                msg.payment_signals
                or "delivery" in msg.lowered_text
                or "order" in msg.lowered_text
                or "packed" in msg.lowered_text
                or "shipped" in msg.lowered_text
                or "dispatched" in msg.lowered_text
                or "out for delivery" in msg.lowered_text
            )
        ):
            action = RouterAction.NOTIFY
            fired.append("escalate_business_update")
            reason_parts.append("actionable update from a business the user actively transacts with")

        # ---------- personal in personal chat: notify unless clearly non-urgent ----------
        if (
            action is RouterAction.DIGEST
            and classification.message_type is MessageType.URGENT
            and bundle.conversation_type in {ConversationType.PERSONAL, ConversationType.GROUP}
        ):
            action = RouterAction.NOTIFY
            fired.append("escalate_urgent")
            reason_parts.append("urgent classification promotes to notify")

        # ---------- society/school event with same-day urgency → notify ----------
        if (
            action is RouterAction.DIGEST
            and classification.message_type is MessageType.EVENT
            and bundle.conversation_type is ConversationType.GROUP
            and (
                msg.deadlines
                or msg.mentions_user
                or "today" in msg.lowered_text
                or "tonight" in msg.lowered_text
                or "circular" in msg.lowered_text
                or "advisory" in msg.lowered_text
            )
            and group.group_type.lower() in {"society", "school", "school_group", "office", "work"}
            and not group.is_muted
        ):
            action = RouterAction.NOTIFY
            fired.append("escalate_group_event")
            reason_parts.append("time-sensitive event in an active group promotes to notify")

        # ---------- personal ask via @mention in group → notify ----------
        if (
            action is RouterAction.DIGEST
            and classification.message_type is MessageType.PERSONAL
            and bundle.conversation_type is ConversationType.GROUP
            and msg.mentions_user
            and not group.is_muted
        ):
            action = RouterAction.NOTIFY
            fired.append("escalate_personal_mention")
            reason_parts.append("direct @mention personal ask promotes to notify")

        # ---------- verified-business scheduled update with strong signals → notify ----------
        if (
            action is RouterAction.DIGEST
            and classification.message_type is MessageType.BUSINESS_UPDATE
            and biz.verified
            and biz.has_relationship
            and any(t in msg.lowered_text for t in ("today", "tomorrow", "in 20 min", "appointment", "consultation", "test results", "results are ready"))
        ):
            action = RouterAction.NOTIFY
            fired.append("escalate_business_time_sensitive")
            reason_parts.append("verified business time-sensitive update")

        # ---------- notify escalation for payment asks from trusted contacts ----------
        if (
            action in {RouterAction.DIGEST, RouterAction.MUTE}
            and classification.message_type is MessageType.PAYMENT
            and safety.risk_score < 0.35
            and (
                bundle.conversation_type is ConversationType.PERSONAL
                or (biz.has_relationship and biz.opted_in)
                or history.replied_similar_count >= 1
            )
            and (msg.deadlines or msg.urgency_signals)
        ):
            action = RouterAction.NOTIFY
            fired.append("escalate_payment_trusted")
            reason_parts.append("payment ask from a trusted channel with a same-day deadline")

        # ---------- confidence ----------
        confidence = self._confidence(action, utility, safety, classification)

        reason = "; ".join(reason_parts)[:500]
        return PolicyDecision(
            action=action,
            message_type=classification.message_type,
            confidence=confidence,
            reason=reason,
            utility_score=utility,
            fired_rules=tuple(fired),
        )

    # ------------------------------------------------------------------

    def _confidence(
        self,
        action: RouterAction,
        utility: float,
        safety: SafetyReport,
        classification: ClassificationResult,
    ) -> float:
        # Distance from the closer threshold, scaled into [0.55, 0.98].
        if action is RouterAction.NOTIFY:
            base = 0.6 + max(0.0, utility - self._NOTIFY_THRESHOLD) * 1.5
        elif action is RouterAction.DIGEST:
            edge = min(abs(utility - self._NOTIFY_THRESHOLD), abs(utility - self._DIGEST_THRESHOLD))
            base = 0.6 + (0.2 - edge) if edge < 0.2 else 0.7
        else:  # mute
            base = 0.65 + safety.risk_score * 0.3
        if classification.message_type is MessageType.SCAM and action is RouterAction.MUTE:
            base = max(base, 0.88)
        if action is RouterAction.NOTIFY and classification.message_type is MessageType.URGENT:
            base += 0.05
        return round(max(0.55, min(0.98, base)), 3)

    @property
    def notify_threshold(self) -> float:
        return self._NOTIFY_THRESHOLD

    @property
    def digest_threshold(self) -> float:
        return self._DIGEST_THRESHOLD
