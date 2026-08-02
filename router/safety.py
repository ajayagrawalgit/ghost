"""Scam / spam risk engine.

Produces a :class:`SafetyReport` from the :class:`FeatureBundle` alone.
No LLM required. Signals:

* Sender trust: business verified?, account age, historical reports.
* Spoofing: brand name in message vs the business's actual ``domain``.
* Payment risk: payment intent from an unverified sender / no
  relationship.
* Forwarded-many: ``forwarded_count >= 5`` heavily boosts scam prior.
* Content risk phrases: OTP asks, KYC, gift-card, remote-desktop, prize.
* Historical: many prior *reports*/*mutes* from the same channel.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from router.features import FeatureBundle


@dataclass(frozen=True)
class SafetyReport:
    is_safe: bool
    risk_score: float          # 0..1
    scam_score: float          # 0..1 targeting the scam label specifically
    spam_score: float          # 0..1 targeting spam / unwanted promo
    reasons: tuple[str, ...] = field(default_factory=tuple)


class SafetyEngine:
    """Score risk factors deterministically and return a report."""

    _RISK_MUTE_THRESHOLD = 0.55
    _SCAM_THRESHOLD = 0.55
    _SPAM_THRESHOLD = 0.55

    def evaluate(self, bundle: FeatureBundle) -> SafetyReport:
        reasons: list[str] = []
        scam = 0.0
        spam = 0.0

        msg = bundle.message_features
        biz = bundle.business

        if msg.risk_signals:
            # A single benign risk phrase (e.g. "click the link" in a
            # legitimate PVR feedback message) should not by itself score
            # scam highly. Require 2+ risk phrases, or 1 + risky URL.
            if len(msg.risk_signals) >= 2:
                scam += min(0.45, 0.15 * len(msg.risk_signals))
                reasons.append(f"risk_phrases={list(msg.risk_signals)}")
            elif msg.urls or msg.url_risk.score > 0:
                scam += 0.15
                reasons.append(f"risk_phrase_with_url={list(msg.risk_signals)}")

        if msg.forwarded_many or msg.forwarded_marker:
            # Forwarded many alone isn't scam — many "good morning" chains
            # are. It's spam-shaped.
            spam += 0.20
            if msg.risk_signals or msg.url_risk.score > 0:
                scam += 0.15
            reasons.append(f"forwarded_count={msg.forwarded_count}")

        if msg.urls and (msg.risk_signals or msg.payment_signals):
            scam += 0.10
            reasons.append("risky_link_with_ask")

        if msg.url_risk.score:
            scam += min(0.35, msg.url_risk.score * 0.4)
            reasons.extend(list(msg.url_risk.reasons)[:3])

        if "emoji:scam_bait" in msg.emoji_tags:
            scam += 0.1
            reasons.append("scam_bait_emoji")

        # ALL-CAPS shouting + risk signal is a scam tell.
        if msg.all_caps and (msg.risk_signals or msg.urls):
            scam += 0.05
            reasons.append("all_caps_with_risk")

        # Excessive urgency punctuation combined with risk phrases.
        if msg.exclamation_count >= 3 and msg.risk_signals:
            scam += 0.05
            reasons.append("many_exclamations_with_risk")

        if bundle.conversation_type.value == "business":
            if not biz.verified:
                # Unverified alone is a *weak* signal — many legitimate
                # small businesses are unverified. Only flag as risky
                # when combined with content signals (payment/risk).
                if msg.payment_signals or msg.risk_signals:
                    scam += 0.15
                    reasons.append("unverified_with_payment_or_risk")
            if biz.reports_count >= 10:
                scam += min(0.20, 0.02 * biz.reports_count)
                reasons.append(f"business_reports={int(biz.reports_count)}")
            if biz.reports_rate >= 0.02:
                # 2% of a business's 30-day messages being *reported* is high.
                scam += min(0.20, biz.reports_rate * 4.0)
                reasons.append(f"business_reports_rate={biz.reports_rate:.3f}")
            if biz.account_age_days and biz.account_age_days < 30:
                scam += 0.15
                reasons.append(f"business_new_account_days={int(biz.account_age_days)}")
            if biz.domain_mismatch:
                # Verified brands often use link-tracker sub-domains for
                # marketing (e.g., link.wame.pro tracking Thrillophilia).
                # Only escalate to strong scam signal when unverified OR
                # when combined with credential-ask vocabulary.
                if not biz.verified:
                    scam += 0.40
                    reasons.append(
                        f"unverified_domain_mismatch({biz.domain_used_by_sender} vs {biz.domain})"
                    )
                elif msg.risk_signals:
                    scam += 0.15
                    reasons.append(
                        f"verified_domain_mismatch_with_risk({biz.domain_used_by_sender} vs {biz.domain})"
                    )
            if biz.sender_domain_age_days and biz.sender_domain_age_days < 60 and (
                msg.risk_signals or msg.payment_signals
            ):
                scam += 0.20
                reasons.append(f"young_sender_domain_days={int(biz.sender_domain_age_days)}")
            if not biz.has_relationship and msg.payment_signals and msg.risk_signals:
                scam += 0.20
                reasons.append("payment_ask_no_relationship_with_risk")
            if biz.opted_out and msg.promo_signals:
                spam += 0.35
                reasons.append("business_opted_out_promotion")
            elif not biz.has_relationship and msg.promo_signals and not biz.verified:
                spam += 0.15
                reasons.append("cold_unverified_promotion")

        history = bundle.history
        if history.reported_similar_count >= 2:
            scam += 0.25
            reasons.append(f"user_reported_similar={history.reported_similar_count}")
        if history.ignored_similar_count >= 5 and not msg.urgency_signals:
            spam += 0.3
            reasons.append(f"user_ignored_similar={history.ignored_similar_count}")

        scam = min(scam, 1.0)
        spam = min(spam, 1.0)
        risk = max(scam, spam)
        is_safe = risk < self._RISK_MUTE_THRESHOLD
        return SafetyReport(
            is_safe=is_safe,
            risk_score=round(risk, 3),
            scam_score=round(scam, 3),
            spam_score=round(spam, 3),
            reasons=tuple(reasons),
        )

    @property
    def scam_threshold(self) -> float:
        return self._SCAM_THRESHOLD

    @property
    def spam_threshold(self) -> float:
        return self._SPAM_THRESHOLD

    @property
    def mute_threshold(self) -> float:
        return self._RISK_MUTE_THRESHOLD
