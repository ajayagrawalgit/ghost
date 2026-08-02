"""Safe PDF text extraction with a deterministic byte fallback."""

import re


class PDFParser:
    def parse(self, content: bytes) -> tuple[int | None, str, list[str]]:
        if not content.startswith(b"%PDF"):
            return None, "", ["invalid_pdf"]
        pages = len(re.findall(rb"/Type\s*/Page\b", content)) or None
        fragments = re.findall(rb"\(([^()]*)\)\s*Tj", content)
        text = " ".join(piece.decode("latin-1", errors="ignore") for piece in fragments).strip()
        return pages, text, ([] if text else ["pdf_text_unavailable"])
