"""Optional LLM tiebreaker for the message-type classifier.

When the top-1 and top-2 message-type scores are within a narrow margin
we optionally ask a local Ollama model to pick the best label. The
adapter is:

* **Offline-tolerant** — if Ollama isn't reachable, we return ``None``
  and the deterministic classifier decides. There is no crash and no
  network dependency in the default execution path.
* **Cached** — every prompt/response pair is memoised on disk under
  ``<dataset>/.router_cache/llm/`` keyed by a stable hash of the prompt.
  Re-runs after the first successful call are network-free.
* **Constrained** — the LLM is only allowed to *pick from the top-K
  candidates the classifier already scored*. It never introduces new
  labels, and its answer is only accepted if it matches one of them.

This preserves the "LLMs describe evidence; deterministic code decides"
guarantee: the LLM's output is validated against a closed set produced
by the deterministic scorer.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
from pathlib import Path

from router.classifier import ClassificationResult
from router.enums import MessageType
from router.features import FeatureBundle

logger = logging.getLogger("router.llm_disambig")


class LLMDisambiguator:
    """Small wrapper around ``/api/generate`` on a local Ollama instance."""

    def __init__(
        self,
        cache_dir: Path,
        *,
        model: str | None = None,
        endpoint: str | None = None,
        margin: float = 0.10,
        timeout_seconds: float = 8.0,
    ) -> None:
        self._cache = Path(cache_dir) / "llm"
        self._cache.mkdir(parents=True, exist_ok=True)
        self._model = model or os.getenv("GHOST_OLLAMA_MODEL", "llama3.2")
        self._endpoint = endpoint or os.getenv("GHOST_OLLAMA_ENDPOINT", "http://127.0.0.1:11434")
        self._margin = margin
        self._timeout = timeout_seconds

    # ------------------------------------------------------------------

    def maybe_relabel(
        self,
        bundle: FeatureBundle,
        classification: ClassificationResult,
    ) -> MessageType | None:
        """Return a refined label, or ``None`` if the classifier can decide alone.

        The refinement is only attempted when the top-2 score margin is
        below ``self._margin``. If Ollama is unreachable we return
        ``None`` so the deterministic classifier's pick is kept.
        """
        sorted_scores = sorted(classification.scores.items(), key=lambda kv: kv[1], reverse=True)
        if len(sorted_scores) < 2:
            return None
        top, runner_up = sorted_scores[0], sorted_scores[1]
        margin = top[1] - runner_up[1]
        if margin >= self._margin:
            return None

        candidates = [label for label, _ in sorted_scores[:3]]
        prompt = self._build_prompt(bundle, candidates)
        cache_key = self._key(prompt)
        cached = self._cache_read(cache_key)
        if cached is not None:
            return self._parse_label(cached, candidates)

        response = self._call_ollama(prompt)
        if response is None:
            return None
        self._cache_write(cache_key, response)
        return self._parse_label(response, candidates)

    # ------------------------------------------------------------------

    def _key(self, prompt: str) -> str:
        return hashlib.sha256(prompt.encode("utf-8")).hexdigest()

    def _cache_read(self, key: str) -> str | None:
        path = self._cache / f"{key}.txt"
        if not path.is_file():
            return None
        try:
            return path.read_text(encoding="utf-8")
        except OSError:
            return None

    def _cache_write(self, key: str, value: str) -> None:
        try:
            (self._cache / f"{key}.txt").write_text(value, encoding="utf-8")
        except OSError as exc:
            logger.warning("cache write failed key=%s error=%s", key, exc)

    def _build_prompt(self, bundle: FeatureBundle, candidates: list[MessageType]) -> str:
        msg = bundle.message_features
        allowed = ", ".join(label.value for label in candidates)
        text = msg.combined_text[:500].replace("\n", " ").strip()
        return (
            "You are labelling one WhatsApp message. Pick exactly one label "
            f"from this closed set: [{allowed}].\n"
            "Do not invent labels. Answer with just the label, no punctuation.\n\n"
            f"Message: {text!r}\n"
            f"Conversation type: {bundle.conversation_type.value}\n"
            f"Sender kind: {'business' if bundle.business.business_id else 'user'}\n"
            f"Signals present: urgency={list(msg.urgency_signals)[:2]} "
            f"payment={list(msg.payment_signals)[:2]} "
            f"event={list(msg.event_signals)[:2]} "
            f"promo={list(msg.promo_signals)[:2]} "
            f"risk={list(msg.risk_signals)[:2]} "
            f"forwarded_count={msg.forwarded_count}\n"
            "Answer:"
        )

    def _call_ollama(self, prompt: str) -> str | None:
        import urllib.request  # noqa: PLC0415 - lazy-loaded

        payload = json.dumps(
            {
                "model": self._model,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0, "num_predict": 20},
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            f"{self._endpoint}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                body = json.loads(response.read().decode("utf-8"))
        except (OSError, ValueError, TimeoutError):
            return None
        text = str(body.get("response", "")).strip()
        return text or None

    def _parse_label(self, raw: str, candidates: list[MessageType]) -> MessageType | None:
        token = raw.strip().lower().splitlines()[0].strip(".,'\" ")
        for candidate in candidates:
            if candidate.value == token:
                return candidate
        # fall back to the first candidate whose value appears anywhere in the answer
        for candidate in candidates:
            if candidate.value in raw.lower():
                return candidate
        return None
