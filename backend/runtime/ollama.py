"""Local Ollama adapter used for non-decision evidence narration."""

from __future__ import annotations

import asyncio
import json
import logging
import os
from urllib.error import URLError
from urllib.request import Request, urlopen

from evidence.models import EvidenceGraph

logger = logging.getLogger("ghost.ollama")


class OllamaNarrationService:
    """Ask a local model for a factual summary without influencing routing."""

    def __init__(self, model: str | None = None) -> None:
        self._model = model or os.getenv("GHOST_OLLAMA_MODEL", "llama3.2")

    async def summarize_evidence(self, evidence: EvidenceGraph) -> str | None:
        """Return one factual local-model sentence, or ``None`` when unavailable."""
        prompt = (
            "Summarize these notification facts in one concise sentence. "
            "Do not recommend notify, digest, or mute. Do not invent facts.\n"
            f"Deadlines: {', '.join(evidence.deadlines) or 'none'}\n"
            f"Risk signals: {', '.join(evidence.risk_signals) or 'none'}\n"
            f"Entities: {', '.join(entity.text for entity in evidence.entities) or 'none'}"
        )
        logger.info("ollama narration started model=%s", self._model)
        try:
            summary = await asyncio.to_thread(self._generate, prompt)
        except (OSError, URLError, ValueError) as exc:
            logger.warning("ollama narration unavailable model=%s error=%s", self._model, exc)
            return None
        logger.info("ollama narration complete model=%s", self._model)
        return summary

    def _generate(self, prompt: str) -> str:
        payload = json.dumps(
            {
                "model": self._model,
                "prompt": prompt,
                "stream": False,
                "keep_alive": "5m",
                "options": {"temperature": 0, "num_predict": 60},
            }
        ).encode("utf-8")
        request = Request(
            "http://127.0.0.1:11434/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=30) as response:
            data = json.loads(response.read().decode("utf-8"))
        summary = data.get("response")
        if not isinstance(summary, str) or not summary.strip():
            raise ValueError("Ollama returned no narration")
        return summary.strip()
