"""Text normalization that preserves wording while removing transport noise."""

import re
import unicodedata


class TextNormalizer:
    """Normalize Unicode, whitespace, repeated punctuation, and repeated emoji."""

    _ZERO_WIDTH = re.compile("[\\u200b-\\u200f\\ufeff]")
    _WHITESPACE = re.compile(r"[ \t]+")
    _PUNCTUATION = re.compile(r"([!?.,])\1{2,}")
    _EMOJI = re.compile(r"([^\w\s.!?,])\1{2,}", re.UNICODE)

    def normalize(self, text: str) -> str:
        value = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
        value = self._ZERO_WIDTH.sub("", value)
        value = "\n".join(self._WHITESPACE.sub(" ", line).strip() for line in value.split("\n"))
        value = self._PUNCTUATION.sub(r"\1\1", value)
        value = self._EMOJI.sub(r"\1\1", value)
        return value.strip()
