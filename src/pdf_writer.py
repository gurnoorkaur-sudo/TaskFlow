"""Minimal-colour PDF renderer for the capstone report.

The report content is rendered from the same block list that produces Markdown
and DOCX. This writer deliberately uses only black and white in the content:
no coloured text, no coloured backgrounds, no coloured rules. Evidence images
are converted to grayscale so nothing in the PDF uses colour.
"""

from __future__ import annotations

import html
import io
import re
from pathlib import Path
from typing import Iterable, Sequence

from PIL import Image as PilImage

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    KeepTogether,
    PageBreak,
    PageTemplate,
    Paragraph,
    Preformatted,
    Spacer,
    Table,
    TableStyle,
)

# Content is strictly black on white: no colour, no gray fills in the text.
INK = colors.black
MUTED = colors.black
RULE = colors.black
WASH = colors.white

TRANSLATIONS = {
    "\u2014": "-",
    "\u2013": "-",
    "\u2192": "->",
    "\u2191": "^",
    "\u2193": "v",
    "\u2713": "OK",
    "\u2717": "X",
    "\u2022": "-",
    "\u201c": '"',
    "\u201d": '"',
    "\u2018": "'",
    "\u2019": "'",
    "\u2265": ">=",
    "\u2264": "<=",
    "\u00a0": " ",
}

INLINE_CODE = re.compile(r"`([^`]+)`")
BOLD = re.compile(r"\*\*([^*]+)\*\*")


def plain(text: object) -> str:
    """Convert report text to a printer-safe Latin-1 string."""
    value = str(text)
    for source, target in TRANSLATIONS.items():
        value = value.replace(source, target)
    return value.encode("latin-1", errors="replace").decode("latin-1")


def markup(text: object) -> str:
    """Escape text and translate the small Markdown subset used in reports."""
    value = html.escape(plain(text), quote=False)

    def code(match: re.Match[str]) -> str:
        return f'<font name="Courier">{match.group(1)}</font>'

    def bold(match: re.Match[str]) -> str:
        return f"<b>{match.group(1)}</b>"

    return BOLD.sub(bold, INLINE_CODE.sub(code, value))


class PdfBuilder:
    """Build a black-and-white A4 PDF from the shared report blocks."""

    def __init__(self, title: str, author: str = "", subject: str = "", footer: str = "TaskFlow capstone report | Gurnoor Kaur") -> None:
        self.title = plain(title)
        self.author = plain(author)
        self.subject = plain(subject)
        self.footer = plain(footer)
        self.story: list[object] = []
        self._buffers: list[io.BytesIO] = []

        sheet = getSampleStyleSheet()
        self.styles = {
            "title": ParagraphStyle(
                "TitleGray",
                parent=sheet["Title"],
                fontName="Helvetica-Bold",
                fontSize=23,
                leading=28,
                textColor=INK,
                alignment=TA_CENTER,
                spaceAfter=18,
            ),
            "subtitle": ParagraphStyle(
                "SubtitleGray",
                parent=sheet["Normal"],
                fontName="Helvetica",
                fontSize=12,
                leading=17,
                textColor=MUTED,
                alignment=TA_CENTER,
                spaceAfter=8,
            ),
            "cover": ParagraphStyle(
                "CoverGray",
                parent=sheet["Normal"],
                fontName="Helvetica",
                fontSize=11,
                leading=18,
                textColor=INK,
                alignment=TA_CENTER,
                spaceAfter=6,
            ),
            "h1": ParagraphStyle(
                "Heading1Gray",
                parent=sheet["Heading1"],
                fontName="Helvetica-Bold",
                fontSize=16,
                leading=20,
                textColor=INK,
                spaceBefore=14,
                spaceAfter=8,
            ),
            "h2": ParagraphStyle(
                "Heading2Gray",
                parent=sheet["Heading2"],
                fontName="Helvetica-Bold",
                fontSize=13,
                leading=17,
                textColor=INK,
                spaceBefore=11,
                spaceAfter=6,
            ),
            "h3": ParagraphStyle(
                "Heading3Gray",
                parent=sheet["Heading3"],
                fontName="Helvetica-Bold",
                fontSize=11,
                leading=15,
                textColor=MUTED,
                spaceBefore=9,
                spaceAfter=5,
            ),
            "body": ParagraphStyle(
                "BodyGray",
                parent=sheet["BodyText"],
                fontName="Helvetica",
                fontSize=9.5,
                leading=14,
                textColor=INK,
                alignment=TA_LEFT,
                spaceAfter=7,
            ),
            "bullet": ParagraphStyle(
                "BulletGray",
                parent=sheet["BodyText"],
                fontName="Helvetica",
                fontSize=9.5,
                leading=14,
                textColor=INK,
                leftIndent=15,
                bulletIndent=4,
                spaceAfter=3,
            ),
            "code": ParagraphStyle(
                "CodeGray",
                parent=sheet["Code"],
                fontName="Courier",
                fontSize=7.8,
                leading=10,
                textColor=INK,
                backColor=colors.white,
                borderPadding=6,
                leftIndent=2,
                spaceAfter=8,
            ),
            "caption": ParagraphStyle(
                "CaptionGray",
                parent=sheet["BodyText"],
                fontName="Helvetica-Oblique",
                fontSize=8.5,
                leading=12,
                textColor=MUTED,
                alignment=TA_CENTER,
                spaceAfter=10,
            ),
            "cell": ParagraphStyle(
                "CellGray",
                parent=sheet["BodyText"],
                fontName="Helvetica",
                fontSize=7.8,
                leading=10,
                textColor=INK,
                spaceAfter=0,
            ),
            "cell_head": ParagraphStyle(
                "CellHeadGray",
                parent=sheet["BodyText"],
                fontName="Helvetica-Bold",
                fontSize=7.8,
                leading=10,
                textColor=INK,
                spaceAfter=0,
            ),
        }

    def simple_cover(self, title: str, subtitle: str, details: Sequence[object]) -> None:
        """Top-centre title, smaller subtitle, bottom-right details."""
        self._cover = {
            "title": plain(title),
            "subtitle": plain(subtitle),
            "details": [plain(d) for d in details],
        }
        self.story.append(Spacer(1, 1))
        self.story.append(PageBreak())

    def title_page(self, title: str, lines: Sequence[object]) -> None:
        """Render a simple black-on-white cover page."""
        self.story.append(Spacer(1, 2.2 * inch))
        self.story.append(Paragraph(markup(title), self.styles["title"]))
        for line in lines:
            self.story.append(Paragraph(markup(line), self.styles["cover"]))
        self.story.append(PageBreak())

    def heading(self, text: object, level: int = 1) -> None:
        key = "h1" if level <= 1 else "h2" if level == 2 else "h3"
        self.story.append(Paragraph(markup(text), self.styles[key]))

    def paragraph(self, text: object) -> None:
        self.story.append(Paragraph(markup(text), self.styles["body"]))

    def bullets(self, items: Iterable[object]) -> None:
        for item in items:
            self.story.append(Paragraph(markup(item), self.styles["bullet"], bulletText="-"))
        self.story.append(Spacer(1, 5))

    def table(self, headers: Sequence[object], rows: Sequence[Sequence[object]], widths: Sequence[float] | None = None) -> None:
        data = [[Paragraph(markup(cell), self.styles["cell_head"]) for cell in headers]]
        data += [[Paragraph(markup(cell), self.styles["cell"]) for cell in row] for row in rows]
        available = 6.85 * inch
        if widths:
            total = sum(widths)
            col_widths = [available * float(width) / total for width in widths]
        else:
            col_widths = [available / len(headers)] * len(headers)

        table = Table(data, colWidths=col_widths, repeatRows=1, hAlign="LEFT")
        table.setStyle(
            TableStyle(
                [
                    ("GRID", (0, 0), (-1, -1), 0.4, RULE),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        self.story.append(table)
        self.story.append(Spacer(1, 10))

    def image(self, source: Path, width_inches: float = 6.2, caption: str | None = None) -> None:
        source = Path(source)
        if not source.exists():
            return
        # Convert evidence images to grayscale so the PDF stays print friendly.
        buffer = io.BytesIO()
        with PilImage.open(source) as original:
            original.convert("L").save(buffer, format="PNG")
        buffer.seek(0)
        self._buffers.append(buffer)
        image = Image(buffer)
        width = min(float(width_inches), 6.85) * inch
        scale = width / image.imageWidth
        height = image.imageHeight * scale
        max_height = 4.7 * inch
        if height > max_height:
            scale = max_height / image.imageHeight
            width = image.imageWidth * scale
            height = max_height
        image.drawWidth = width
        image.drawHeight = height
        group: list[object] = [image]
        if caption:
            group.append(Paragraph(markup(caption), self.styles["caption"]))
        self.story.append(KeepTogether(group))

    def code_block(self, text: object) -> None:
        lines = plain(text).splitlines() or [""]
        self.story.append(Preformatted("\n".join(lines), self.styles["code"]))

    def page_break(self) -> None:
        self.story.append(PageBreak())

    def save(self, target: Path) -> Path:
        target = Path(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        doc = BaseDocTemplate(
            str(target),
            pagesize=A4,
            leftMargin=0.8 * inch,
            rightMargin=0.8 * inch,
            topMargin=0.75 * inch,
            bottomMargin=0.75 * inch,
            title=self.title,
            author=self.author,
            subject=self.subject,
        )
        frame = Frame(
            doc.leftMargin,
            doc.bottomMargin,
            doc.width,
            doc.height,
            id="body",
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
        )
        template = PageTemplate(id="grayscale", frames=[frame], onPage=self._footer)
        doc.addPageTemplates([template])
        doc.build(self.story)
        return target

    def _footer(self, canvas: Canvas, document: BaseDocTemplate) -> None:
        canvas.saveState()
        cover = getattr(self, "_cover", None)
        if document.page == 1 and cover:
            canvas.setFillColor(INK)
            page_width, page_height = document.pagesize
            center_x = document.leftMargin + document.width / 2.0
            # Title on top centre; smaller subtitle directly below it.
            canvas.setFont("Helvetica-Bold", 26)
            canvas.drawCentredString(center_x, page_height - document.topMargin + 8, cover["title"])
            canvas.setFont("Helvetica", 14)
            canvas.drawCentredString(center_x, page_height - document.topMargin - 20, cover["subtitle"])
            # Details block on bottom right.
            right_x = document.leftMargin + document.width
            lines = cover["details"]
            y = 0.55 * inch + (len(lines) - 1) * 13.0
            canvas.setFont("Helvetica", 9.5)
            for line in lines:
                canvas.drawRightString(right_x, y, line)
                y -= 13.0
            canvas.restoreState()
            return
        canvas.setStrokeColor(RULE)
        canvas.setLineWidth(0.5)
        canvas.line(document.leftMargin, 0.62 * inch, document.leftMargin + document.width, 0.62 * inch)
        canvas.setFillColor(MUTED)
        canvas.setFont("Helvetica", 7.5)
        canvas.drawString(document.leftMargin, 0.44 * inch, self.footer)
        canvas.drawRightString(document.leftMargin + document.width, 0.44 * inch, f"Page {document.page}")
        canvas.restoreState()
