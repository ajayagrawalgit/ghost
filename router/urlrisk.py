"""Deterministic URL / domain risk analysis.

Given the URLs pulled out of a message, produce a risk score in ``[0, 1]``
and a short list of reasons. No network calls; all rules are lexical.

Signals:

* Punycode ``xn--`` domains (homograph attacks).
* Known URL shorteners (bit.ly, tinyurl, t.co, ...) — mild boost only.
* Suspicious TLDs (``.zip``, ``.top``, ``.click``, ``.work``, ``.xyz``,
  ``.support``, ``.rest``, ``.country``, ``.info`` for financial context).
* IP-address URLs (``http://1.2.3.4/...``).
* Deep sub-domains (>3 dots before public TLD).
* Non-HTTPS URL when asking for money/OTP.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urlparse

_SHORTENERS: frozenset[str] = frozenset(
    {
        "bit.ly",
        "tinyurl.com",
        "t.co",
        "goo.gl",
        "ow.ly",
        "buff.ly",
        "rebrand.ly",
        "cutt.ly",
        "is.gd",
        "shorturl.at",
        "rb.gy",
        "lnkd.in",
    }
)

_SUSPICIOUS_TLDS: frozenset[str] = frozenset(
    {
        "zip",
        "top",
        "click",
        "work",
        "xyz",
        "country",
        "loan",
        "gq",
        "tk",
        "ml",
        "cf",
        "ga",
        "rest",
        "support",
        "cam",
        "review",
        "quest",
        "beauty",
        "mom",
        "vip",
    }
)

_IP_HOST = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}$")


@dataclass(frozen=True)
class UrlRisk:
    score: float = 0.0
    reasons: tuple[str, ...] = field(default_factory=tuple)
    domains: tuple[str, ...] = field(default_factory=tuple)
    has_https: bool = True


def _tld(host: str) -> str:
    parts = host.rsplit(".", 1)
    return parts[-1].lower() if len(parts) == 2 else ""


def analyse(urls: tuple[str, ...], *, context_payment: bool = False) -> UrlRisk:
    """Return an :class:`UrlRisk` for a set of URLs."""

    if not urls:
        return UrlRisk()

    reasons: list[str] = []
    score = 0.0
    domains: list[str] = []
    all_https = True

    for raw in urls:
        try:
            parsed = urlparse(raw)
        except ValueError:
            reasons.append(f"unparseable_url:{raw[:40]}")
            score += 0.1
            continue

        host = (parsed.hostname or "").lower()
        if not host:
            continue
        domains.append(host)

        if parsed.scheme.lower() != "https":
            all_https = False

        if host.startswith("xn--") or ".xn--" in host:
            score += 0.35
            reasons.append(f"punycode_domain:{host}")

        if _IP_HOST.match(host):
            score += 0.35
            reasons.append(f"ip_url:{host}")

        if host in _SHORTENERS:
            score += 0.1
            reasons.append(f"url_shortener:{host}")

        tld = _tld(host)
        if tld in _SUSPICIOUS_TLDS:
            score += 0.25
            reasons.append(f"suspicious_tld:.{tld}")

        # deep subdomain e.g. secure-login.paytrn.co.xyz
        if host.count(".") >= 3:
            score += 0.1
            reasons.append(f"deep_subdomain:{host}")

        # login/verify keyword in host or path
        low_url = raw.lower()
        if any(token in low_url for token in ("login", "verify", "secure", "kyc", "otp", "signin")):
            score += 0.1
            reasons.append("credential_bait_in_url")

    if context_payment and not all_https:
        score += 0.2
        reasons.append("payment_context_over_http")

    return UrlRisk(
        score=round(min(score, 1.0), 3),
        reasons=tuple(reasons),
        domains=tuple(domains),
        has_https=all_https,
    )
