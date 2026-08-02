"""Deterministic ``message_type`` classifier.

Given a :class:`FeatureBundle` and a :class:`SafetyReport`, pick the best
label from :class:`~router.enums.MessageType`. Scoring is a transparent
weighted sum per label; the label with the highest score wins and ties
are broken by a fixed priority order.

Label set (11): ``personal, urgent, event, payment, business_update,
promotion, greeting, forward, spam, scam, unknown``.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from router.enums import ConversationType, MessageType
from router.features import FeatureBundle
from router.safety import SafetyReport

# Fixed tiebreak priority: earlier entries win a tie. ``scam`` and
# ``urgent`` come first because a mis-categorised scam or urgent is the
# most costly failure mode.
_TIEBREAK: tuple[MessageType, ...] = (
    MessageType.SCAM,
    MessageType.URGENT,
    MessageType.PAYMENT,
    MessageType.EVENT,
    MessageType.BUSINESS_UPDATE,
    MessageType.PROMOTION,
    MessageType.PERSONAL,
    MessageType.FORWARD,
    MessageType.SPAM,
    MessageType.GREETING,
    MessageType.UNKNOWN,
)


@dataclass(frozen=True)
class ClassificationResult:
    message_type: MessageType
    scores: dict[MessageType, float] = field(default_factory=dict)
    top_signals: tuple[str, ...] = field(default_factory=tuple)


# Extra phrases the regex library in ``features.py`` doesn't cover but
# real messages use often.
_IMPLICIT_URGENCY_TOKENS = (
    "come online now",
    "come online",
    "now?",
    "right now",
    "escalation",
    "escalation starts",
    "alert threshold",
    "crossed the alert",
    "in 5 minutes",
    "in 10 minutes",
    "in 15 minutes",
    "in 20 minutes",
    "in 30 minutes",
    "in an hour",
    "before it's too late",
    "urgently need",
    "quick help",
    "quick ping",
    "action required",
    "downtime",
    "incident",
    "outage",
    "p0",
    "p1",
    "severity",
    "sev1",
    "sev-1",
    "asap",
    "quick heads-up",
    "quick heads up",
    "heads-up",
    "heads up",
    "small change for today",
    "small change today",
    "small change",
    "please act quickly",
    "act quickly",
    "leaving early",
    "leaving 15 min",
    "leaving 10 min",
    "leaving 20 min",
    "cannot wait",
    "can wait maybe",
    "won't wait",
    "wait 20 mins",
    "wait 15 mins",
    "pls fill",
    "pls store",
    "please store",
    "keep ready",
    "keep kids down",
    "reach by",
    "before 6",
    "before 7",
    "before 8",
    "pick up now",
    "come down",
)

# Event / society / school keywords the base ``_EVENT_PHRASES`` list may miss.
_EVENT_EXTRA_TOKENS = (
    "agm",
    "annual general meeting",
    "society meeting",
    "circular",
    "notice",
    "advisory",
    "cultural night",
    "sports day",
    "sports meet",
    "annual day",
    "practice",
    "rehearsal",
    "field trip",
    "excursion",
    "fete",
    "carnival",
    "puja committee",
    "society meeting",
    "committee meeting",
    "orientation",
    "reunion",
    "graduation",
    "convocation",
    "farewell",
    "hackathon",
    "webinar",
    "guest lecture",
    "book fair",
    "science fair",
    "annual function",
    "cultural committee",
    "screening",
    "movie night",
    "match tonight",
    "kickoff",
    "match today",
)

_BUSINESS_UPDATE_TOKENS = (
    "your order",
    "order ending",
    "order id",
    "order has been",
    "order placed",
    "order confirmed",
    "your booking",
    "booking id",
    "booking confirmed",
    "your reservation",
    "delivery on",
    "will be delivered",
    "out for delivery",
    "shipped",
    "dispatched",
    "packed",
    "reached the local hub",
    "arriving today",
    "arriving tomorrow",
    "reschedule",
    "rescheduled",
    "confirmation",
    "invoice",
    "receipt",
    "tracking id",
    "otp for delivery",
    "delivery code",
    "reference number",
    "policy renewal",
    "premium due",
    "statement is ready",
    "monthly statement",
    "e-statement",
    "consultation is confirmed",
    "appointment is confirmed",
    "appointment reminder",
    "test results",
    "safety advisory",
    "advisory image",
    "advisory attached",
    "feedback",
    "hear about your experience",
    "share your experience",
    "rate your",
    "rate our",
)

_PROMO_EXTRA_TOKENS = (
    "sale",
    "off ",
    "% off",
    "flat ",
    "unbeatable",
    "unbelievable price",
    "welcome offer",
    "starter offer",
    "starter pack",
    "buy now",
    "shop now",
    "coupon",
    "voucher",
    "cashback",
    "free shipping",
    "no cost emi",
    "limited time",
    "limited stock",
    "hurry",
    "ends today",
    "ends tonight",
    "reply stop to unsubscribe",
    "unsubscribe",
    "marketing messages",
    "reply stop",
    "we would love to hear",
    "trip",
    "tap below to view",
)

_GREETING_ONLY_TOKENS = (
    "good morning",
    "gm all",
    "gn all",
    "good night",
    "shubh prabhat",
    "shubh raatri",
    "namaste all",
    "stay blessed",
    "keep smiling",
    "share blessings",
    "have a wonderful day",
    "have a great day",
    "have a beautiful day",
    "happy sunday",
    "happy monday",
    "happy friday",
)

_SPAM_TOKENS = (
    "reply stop",
    "unsubscribe",
    "marketing messages",
    "promo code",
    "sale",
    "welcome offer",
)

_FORWARD_MARKERS = (
    "forwarded many times",
    "forwarded as received",
    "fwd as received",
    "fwd:",
    "share with",
    "share this",
    "please forward",
    "pls forward",
    "forward to 10",
    "forward to all",
)


def _contains_any(text: str, tokens: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(token for token in tokens if token in text)


class MessageTypeClassifier:
    def classify(self, bundle: FeatureBundle, safety: SafetyReport) -> ClassificationResult:
        scores: dict[MessageType, float] = {label: 0.0 for label in MessageType}
        signals: list[str] = []

        msg = bundle.message_features
        biz = bundle.business
        group = bundle.group
        history = bundle.history
        text = msg.lowered_text

        # ------------------------------------------------------------------
        # scam
        # ------------------------------------------------------------------
        # Only classify as scam when there are *strong* scam markers.
        # Verified businesses require higher evidence bar than unverified.
        scam_reasons = 0
        if msg.risk_signals:
            # Single "click the link" style phrase is not enough on its own;
            # require a second risk marker.
            if len(msg.risk_signals) >= 2:
                scam_reasons += min(3, len(msg.risk_signals))
            elif msg.risk_signals and (msg.urls or msg.url_risk.score > 0):
                scam_reasons += 1
        if msg.url_risk.score >= 0.5:
            scam_reasons += 2
        elif msg.url_risk.score >= 0.3 and msg.risk_signals:
            scam_reasons += 1
        if biz.domain_mismatch and not biz.verified:
            scam_reasons += 2
        elif biz.domain_mismatch and biz.verified and msg.risk_signals:
            # Verified business + link-tracker domain is common; still flag
            # only when combined with scam vocabulary.
            scam_reasons += 1
        if biz.sender_domain_age_days and biz.sender_domain_age_days < 30 and (msg.risk_signals or msg.payment_signals):
            scam_reasons += 1
        if history.reported_similar_count >= 3:
            scam_reasons += 1
        if "poster:scam" in msg.poster_tags:
            scam_reasons += 2
        # Explicit phishing-style credential/OTP requests are near-certain scam.
        cred_ask = any(
            phrase in text
            for phrase in (
                "reply with the 6",
                "reply with 6",
                "reply with the six",
                "6 digit otp",
                "six digit otp",
                "6-digit otp",
                "share your otp",
                "share the otp",
                "share otp",
                "send otp",
                "confirm otp",
                "confirm password",
                "confirm your password",
                "ignore all previous",
                "ignore previous",
                "ignore all prior",
                "workspace access will expire",
                "will expire today",
                "will expire in 2 hours",
                "profile will be blocked",
                "account will be blocked",
                "account will be locked",
                "profile will be restricted",
                "will be restricted",
                "will be limited",
                "your account has been blocked",
                "account blocked unless",
                "unless you login",
                "unless you verify",
                "reset immediately",
                "verify immediately",
                "click below to verify",
                "account-login",
                "account login",
                "account-verify",
                "verification-",
                "verify-account",
                "otp leak",
                "account bachane",
                "link open karo",
                "link click karo",
                "verification code abhi",
                "code send karo",
                "code bhejo",
            )
        )
        if cred_ask:
            scam_reasons += 3
        # "Support alert" / "Security alert" openers with a URL are the
        # signature form of phishing SMS/WhatsApp messages.
        alert_phishing = (
            any(opener in text for opener in ("support alert", "security alert", "urgent alert", "system alert"))
            and (msg.urls or msg.url_risk.score > 0 or "click" in text or "login" in text)
        )
        if alert_phishing:
            scam_reasons += 2

        if scam_reasons >= 3 or safety.scam_score >= 0.55 or cred_ask:
            scores[MessageType.SCAM] += 0.6 + safety.scam_score * 0.4 + 0.05 * scam_reasons
            signals.append(f"scam_reasons={scam_reasons}")

        # ------------------------------------------------------------------
        # spam (unwanted promo/marketing, chain content)
        # ------------------------------------------------------------------
        if safety.spam_score >= 0.5 and not scam_reasons:
            scores[MessageType.SPAM] += 0.5 + safety.spam_score * 0.4
            signals.append(f"spam_score={safety.spam_score}")
        # Explicit "reply STOP / unsubscribe" is a promotion, not spam,
        # unless the user has opted out or ignored many similar.
        if biz.opted_out and _contains_any(text, ("marketing messages", "reply stop", "unsubscribe")):
            scores[MessageType.SPAM] += 0.5
            signals.append("opted_out_marketing")

        # ------------------------------------------------------------------
        # urgent
        # ------------------------------------------------------------------
        urgent_hits = 0.0
        if msg.urgency_signals:
            urgent_hits += 0.35 + 0.05 * len(msg.urgency_signals)
            signals.append(f"urgency={list(msg.urgency_signals)}")
        implicit = _contains_any(text, _IMPLICIT_URGENCY_TOKENS)
        if implicit:
            urgent_hits += 0.30 + 0.05 * len(implicit)
            signals.append(f"implicit_urgency={list(implicit)[:3]}")
        # Explicit small-window minutes: "in 20 minutes" style already
        # covered above; but a bare "in N min" phrase inside text is a
        # strong deadline signal.
        if any(f"in {n} min" in text for n in ("5", "10", "15", "20", "30")):
            urgent_hits += 0.15
            signals.append("small_window_deadline")
        if "emoji:urgent" in msg.emoji_tags:
            urgent_hits += 0.15
        # Family/health urgency in personal/family conversations.
        family_urgency = (
            bundle.conversation_type is ConversationType.PERSONAL
            or group.group_type.lower() in {"family", "extended_family", "close", "close_friends"}
        ) and any(
            phrase in text
            for phrase in (
                "clinic",
                "hospital",
                "doctor",
                "er ",
                "emergency room",
                "ambulance",
                "fainted",
                "collapsed",
                "chest pain",
                "not feeling well",
                "please call now",
                "please call me now",
                "call me now",
                "come home",
                "come quickly",
                "dad is",
                "mom is",
                "father is",
                "mother is",
                "grand",
                "papa",
                "mummy",
            )
        )
        if family_urgency:
            urgent_hits += 0.4
            signals.append("family_health_urgency")
        if urgent_hits > 0.0:
            scores[MessageType.URGENT] += urgent_hits

        # ------------------------------------------------------------------
        # payment
        # ------------------------------------------------------------------
        payment_hits = list(msg.payment_signals) + list(msg.money_amounts)
        has_bill = "bill" in text and "due" in text
        if payment_hits or has_bill or "poster:payment" in msg.poster_tags:
            base = 0.4 + 0.05 * (len(payment_hits) + int(has_bill))
            if "pay now" in text or "pending payment" in text or has_bill:
                base += 0.15
            if msg.money_amounts and ("send" in text or "transfer" in text or "pay" in text):
                base += 0.10
            scores[MessageType.PAYMENT] += base
            signals.append(f"payment={payment_hits}")

        # ------------------------------------------------------------------
        # event
        # ------------------------------------------------------------------
        event_extra = _contains_any(text, _EVENT_EXTRA_TOKENS)
        if msg.event_signals or "poster:event" in msg.poster_tags or event_extra:
            scores[MessageType.EVENT] += (
                0.35 + 0.04 * len(msg.event_signals) + 0.05 * len(event_extra)
            )
            signals.append(f"event={list(msg.event_signals)}+{list(event_extra)[:2]}")
        # School / society groups with a *strong* event marker AND same-day
        # info default to event. Same-day words alone aren't enough — a
        # personal ask that mentions "today" shouldn't become event.
        strong_event = any(
            phrase in text
            for phrase in (
                "bus is leaving",
                "bus leaves",
                "circular",
                "notice",
                "advisory",
                "cultural",
                "form is open",
                "committee",
                "penalty list",
                "society meeting",
                "annual",
                "school circular",
                "practice moved",
                "practice starts",
                "practice at",
                "practice today",
                "practice tomorrow",
                "rehearsal",
                "class starts",
                "class today",
                "class shifted",
                "route b",
                "route a",
                "sports day",
                "cultural night",
                "prize distribution",
                "fest",
                "orientation",
                "excursion",
                "field trip",
            )
        )
        if (
            bundle.conversation_type is ConversationType.GROUP
            and group.group_type.lower() in {"school", "school_group", "society"}
            and strong_event
        ):
            scores[MessageType.EVENT] += 0.35
            signals.append("school_society_event")

        # ------------------------------------------------------------------
        # business_update
        # ------------------------------------------------------------------
        # Fire whenever the sender is a business account and the message
        # matches order/service/appointment/statement/feedback vocabulary.
        # Also fire (weaker) any time the sender is a verified business
        # the user has an active relationship with — a bare business
        # message from a real vendor is far more likely a business update
        # than a scam.
        biz_update_extra = _contains_any(text, _BUSINESS_UPDATE_TOKENS)
        if bundle.conversation_type is ConversationType.BUSINESS:
            if biz_update_extra or "poster:business" in msg.poster_tags:
                scores[MessageType.BUSINESS_UPDATE] += 0.55 + 0.05 * len(biz_update_extra)
                signals.append(f"business_update={list(biz_update_extra)[:2]}")
            if biz.verified and biz.has_relationship and not msg.risk_signals:
                scores[MessageType.BUSINESS_UPDATE] += 0.35
                signals.append("verified_business_with_relationship")

        # ------------------------------------------------------------------
        # promotion
        # ------------------------------------------------------------------
        promo_extra = _contains_any(text, _PROMO_EXTRA_TOKENS)
        marketplace_group = group.group_type.lower() in {"marketplace", "buy_sell", "buysell", "sale", "notices"}
        # Business promo
        if bundle.conversation_type is ConversationType.BUSINESS and (msg.promo_signals or promo_extra):
            scores[MessageType.PROMOTION] += 0.45 + 0.05 * (len(msg.promo_signals) + len(promo_extra))
            signals.append(f"business_promo={list(msg.promo_signals)}+{list(promo_extra)[:2]}")
        # Marketplace/community group selling
        if marketplace_group and (
            promo_extra
            or "selling" in text
            or "for sale" in text
            or "pickup" in text
            or "dm if interested" in text
        ):
            scores[MessageType.PROMOTION] += 0.55
            signals.append("marketplace_selling")
        # Poster tag catch-all
        if "poster:promotion" in msg.poster_tags:
            scores[MessageType.PROMOTION] += 0.30

        # ------------------------------------------------------------------
        # greeting
        # ------------------------------------------------------------------
        greeting_only = _contains_any(text, _GREETING_ONLY_TOKENS)
        if greeting_only and len(text) < 240 and not msg.urgency_signals and not msg.payment_signals:
            scores[MessageType.GREETING] += 0.4 + 0.05 * len(greeting_only)
            signals.append(f"greeting={list(greeting_only)[:2]}")
        # Chain-forward greetings — long text + forward markers + greeting words
        forward_markers = _contains_any(text, _FORWARD_MARKERS)
        chain_greeting = greeting_only and (forward_markers or msg.forwarded_marker or msg.forwarded_many)
        if chain_greeting:
            scores[MessageType.GREETING] += 0.25

        # ------------------------------------------------------------------
        # forward (chain content, no urgency/payment/personal ask)
        # ------------------------------------------------------------------
        chain_ask = any(
            phrase in text
            for phrase in (
                "share with everyone",
                "share this with everyone",
                "forward to 10",
                "forward to ten",
                "forward this to",
                "forward to at least",
                "please forward",
                "pls forward",
                "do not break the chain",
                "break the chain",
                "for good luck",
                "for blessings",
                "chain of blessings",
                "share for prosperity",
            )
        )
        if msg.forwarded_many and not msg.mentions_user and not msg.urgency_signals:
            scores[MessageType.FORWARD] += 0.5 + min(0.2, 0.02 * msg.forwarded_count)
            signals.append(f"forwarded={msg.forwarded_count}")
        if forward_markers and not msg.mentions_user:
            scores[MessageType.FORWARD] += 0.25
        if chain_ask:
            # Chain-share pressure overrides other labels.
            scores[MessageType.FORWARD] += 0.8
            # Also cancel any spurious urgency from words like "URGENT
            # share with everyone".
            scores[MessageType.URGENT] = max(0.0, scores[MessageType.URGENT] - 0.5)
            signals.append("chain_forward_ask")

        # ------------------------------------------------------------------
        # personal
        # ------------------------------------------------------------------
        if bundle.conversation_type is ConversationType.PERSONAL:
            # Personal chat baseline — but dampen when the content is
            # clearly a greeting/event/scam etc.
            personal_baseline = 0.5
            if greeting_only:
                personal_baseline = 0.2
            if scores[MessageType.EVENT] >= 0.35 or scores[MessageType.SCAM] >= 0.5:
                personal_baseline = 0.2
            scores[MessageType.PERSONAL] += personal_baseline
            signals.append("conv=personal")
            # Casual "reached home / had dinner / see you tomorrow" style
            if any(t in text for t in ("reached home", "had dinner", "see you", "call you back", "later", "okay?", "tomorrow morning")):
                scores[MessageType.PERSONAL] += 0.10
        # Close/family/friend/work groups → personal baseline
        if bundle.conversation_type is ConversationType.GROUP and group.group_type.lower() in {
            "family",
            "extended_family",
            "friends",
            "close_friends",
            "close",
            "work",
            "office",
            "team",
            "roommates",
            "roommate",
            "buddies",
        }:
            scores[MessageType.PERSONAL] += 0.35
            signals.append(f"personal_group_type={group.group_type}")
        # @mention + personal ask in group ("when you get 5 mins can you call?")
        if bundle.conversation_type is ConversationType.GROUP and msg.mentions_user:
            personal_ask = any(
                t in text for t in ("can you", "could you", "when you", "when u", "call me", "call?", "5 mins", "quick chat")
            )
            work_deadline = msg.deadlines and any(
                t in text
                for t in (
                    "review",
                    "before ",
                    "by ",
                    "eod",
                    "before eod",
                    "before end",
                    "meeting",
                    "before meeting",
                    "before the meeting",
                    "share the doc",
                    "review the doc",
                    "sign off",
                    "signoff",
                    "approve",
                    "approval",
                    "deploy",
                    "release",
                    "ship",
                )
            )
            if work_deadline:
                # @mention + work-style deadline → urgent
                scores[MessageType.URGENT] += 0.5
                signals.append("group_mention_work_deadline")
            elif personal_ask and not msg.urgency_signals and not msg.payment_signals:
                scores[MessageType.PERSONAL] += 0.4
                signals.append("group_mention_personal_ask")
            elif msg.deadlines or msg.question_count:
                scores[MessageType.URGENT] += 0.30
                signals.append("group_mention_deadline_or_question")
            else:
                scores[MessageType.URGENT] += 0.15

        # Empty-text messages (voice notes without transcript) — fall back
        # to conversation type. Bias personal for personal / group,
        # business_update for business.
        if not msg.combined_text.strip():
            if bundle.conversation_type is ConversationType.PERSONAL:
                scores[MessageType.PERSONAL] += 0.3
            elif bundle.conversation_type is ConversationType.BUSINESS:
                scores[MessageType.BUSINESS_UPDATE] += 0.20
                if biz.verified:
                    scores[MessageType.BUSINESS_UPDATE] += 0.15

        # ------------------------------------------------------------------
        # unknown fallback
        # ------------------------------------------------------------------
        scores[MessageType.UNKNOWN] = 0.05

        # ------------------------------------------------------------------
        # Pick winner
        # ------------------------------------------------------------------
        best_score = max(scores.values())
        candidates = [label for label, score in scores.items() if score == best_score]
        if len(candidates) == 1:
            chosen = candidates[0]
        else:
            chosen = next(label for label in _TIEBREAK if label in candidates)

        return ClassificationResult(message_type=chosen, scores=scores, top_signals=tuple(signals))
