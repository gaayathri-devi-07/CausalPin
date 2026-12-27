"""Render the concise Round 2 design source as an evaluator-ready PDF."""

from __future__ import annotations

import re
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer


ROOT = Path(__file__).resolve().parent
NAVY = colors.HexColor("#111B34")
TEAL = colors.HexColor("#087F8C")
INK = colors.HexColor("#263247")
MUTED = colors.HexColor("#607087")


def decorate(canvas, doc):
    width, height = A4
    canvas.saveState()
    canvas.setFillColor(NAVY)
    canvas.rect(0, height - 24 * mm, width, 24 * mm, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 10)
    canvas.drawString(20 * mm, height - 15 * mm, "CAUSALPIN")
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(width - 20 * mm, height - 15 * mm, "SHAASTRA 2027  /  ROUND 2")
    canvas.setStrokeColor(colors.HexColor("#D6E0E8"))
    canvas.line(20 * mm, 17 * mm, width - 20 * mm, 17 * mm)
    canvas.setFillColor(MUTED)
    canvas.setFont("Helvetica", 8)
    canvas.drawString(20 * mm, 11 * mm, "Technical design  |  Evidence to decision")
    canvas.drawRightString(width - 20 * mm, 11 * mm, f"{doc.page}")
    canvas.restoreState()


def inline(text: str) -> str:
    value = escape(text).replace("→", "-&gt;")
    value = re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", value)
    value = re.sub(r"`([^`]+)`", r'<font name="Courier" color="#087F8C">\1</font>', value)
    return value


def main() -> None:
    source = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    sections: list[tuple[str, list[str]]] = []
    current_title = ""
    current_lines: list[str] = []
    for line in source.splitlines():
        if line.startswith("# "):
            continue
        if line.startswith("## "):
            if current_title:
                sections.append((current_title, [item.strip() for item in "\n".join(current_lines).split("\n\n") if item.strip()]))
            current_title = line[3:].strip()
            current_lines = []
        else:
            current_lines.append(line)
    if current_title:
        sections.append((current_title, [item.strip() for item in "\n".join(current_lines).split("\n\n") if item.strip()]))

    title = ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=24, leading=29, textColor=NAVY, spaceAfter=8)
    subtitle = ParagraphStyle("subtitle", fontName="Helvetica", fontSize=11, leading=16, textColor=MUTED, spaceAfter=16)
    heading = ParagraphStyle("heading", fontName="Helvetica-Bold", fontSize=13, leading=17, textColor=TEAL, spaceBefore=13, spaceAfter=6, keepWithNext=True)
    body = ParagraphStyle("body", fontName="Helvetica", fontSize=9.3, leading=14.3, textColor=INK, spaceAfter=9, alignment=TA_LEFT)

    story = [Spacer(1, 4 * mm), Paragraph("Evidence to decision", title), Paragraph("A read-only incident intelligence system with a terminal human approval gate", subtitle), HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CDD9E3")), Spacer(1, 3 * mm)]
    for section_title, paragraphs in sections:
        story.append(Paragraph(inline(section_title), heading))
        for paragraph in paragraphs:
            story.append(Paragraph(inline(" ".join(paragraph.splitlines())), body))
    output = ROOT / "technical-design.pdf"
    doc = SimpleDocTemplate(
        str(output), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
        topMargin=31 * mm, bottomMargin=23 * mm,
        title="CausalPin Round 2 Technical Design", author="CausalPin",
    )
    doc.build(story, onFirstPage=decorate, onLaterPages=decorate)
    print(output)


if __name__ == "__main__":
    main()
