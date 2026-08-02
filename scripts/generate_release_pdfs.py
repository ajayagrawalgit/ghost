"""Generate compact, offline release handouts from the source-controlled docs."""

from __future__ import annotations

from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "release"

DOCUMENTS = {
    "README.pdf": ("Ghost Release Overview", "README.md"),
    "Architecture.pdf": ("Ghost Architecture", "docs/ARCHITECTURE.md"),
    "Demo.pdf": ("Ghost Demo Script", "docs/DEMO_SCRIPT.md"),
    "Ghost Overview.pdf": ("Ghost Product Overview", "docs/AI_JUDGE_GUIDE.md"),
    "Evaluation Report.pdf": ("Ghost Evaluation Workflow", "docs/JUDGE_REPORT.md"),
}


def text_blocks(source: str) -> list[str]:
    return [line.strip() for line in source.splitlines() if line.strip() and not line.startswith("```")]


def build(title: str, source: Path, target: Path) -> None:
    styles = getSampleStyleSheet()
    heading = ParagraphStyle(
        "GhostHeading", parent=styles["Title"], textColor=HexColor("#0C8C82"), fontName="Helvetica-Bold"
    )
    body = ParagraphStyle("GhostBody", parent=styles["BodyText"], leading=15, spaceAfter=7)
    document = SimpleDocTemplate(
        str(target),
        pagesize=letter,
        rightMargin=0.7 * inch,
        leftMargin=0.7 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title=title,
        author="Ghost Runtime",
    )
    story = [Paragraph(title, heading), Spacer(1, 12)]
    for line in text_blocks(source.read_text(encoding="utf-8")):
        if line.startswith("#"):
            story.append(
                Paragraph(
                    line.lstrip("# "),
                    ParagraphStyle("Section", parent=styles["Heading2"], textColor=HexColor("#27313A")),
                )
            )
        elif line.startswith("-"):
            story.append(Paragraph("• " + line[1:].strip(), body))
        else:
            story.append(Paragraph(line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"), body))
    document.build(story)


def main() -> None:
    RELEASE.mkdir(exist_ok=True)
    for filename, (title, relative_source) in DOCUMENTS.items():
        build(title, ROOT / relative_source, RELEASE / filename)


if __name__ == "__main__":
    main()
