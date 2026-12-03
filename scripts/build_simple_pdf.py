"""Generate a simple, black-and-white TaskFlow capstone PDF.

Plain text, no colour, no chart images; screenshots are pasted in as evidence.
Cover page: centred title + subtitle, details in a bottom-left box.
Output: docs/REPORT.pdf
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

sys.path.insert(0, r"C:\Users\HP\OneDrive\Documents\Default Project\TaskFlow")

from reportlab.lib import colors  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.units import inch  # noqa: E402
from reportlab.pdfgen.canvas import Canvas  # noqa: E402

from pypdf import PdfReader, PdfWriter  # noqa: E402

from src.config import SCREENSHOTS_DIR  # noqa: E402
from src.pdf_writer import PdfBuilder  # noqa: E402

ROOT = Path(r"C:\Users\HP\OneDrive\Documents\Default Project\TaskFlow")
OUT = ROOT / "docs" / "REPORT.pdf"

NAME = "Gurnoor Kaur"
ROLL_NO = "2601060069"
COURSE = "BCA (AI & DS)"
SEMESTER = "1"
REPO_URL = "https://github.com/gurnoorkaur-sudo/TaskFlow"
GITHUB_PROFILE_URL = "https://github.com/gurnoorkaur-sudo/gurnoorkaur-sudo"
DATE = "3rd December 2026"

SCREENSHOTS = [
    ("dashboard_overview.png", "Streamlit Overview tab."),
    ("dashboard_analytics.png", "Streamlit Analytics tab."),
    ("cli_tasks.png", "CLI task search and table."),
    ("cli_focus_today.png", "CLI Focus Today."),
    ("cli_task_details.png", "CLI task details."),
    ("cli_analytics.png", "CLI productivity analysis."),
    ("cli_charts.png", "CLI chart generation output."),
]

COVER_DETAILS = [
    f"NAME: {NAME}",
    f"ROLL NO: {ROLL_NO}",
    f"COURSE: {COURSE}",
    f"SEMESTER: {SEMESTER}",
    f"REPOSITORY URL: {REPO_URL}",
    f"GITHUB PROFILE URL: {GITHUB_PROFILE_URL}",
    f"DATE: {DATE}",
]


def cover_pdf_bytes() -> bytes:
    """Simple black-and-white cover page."""
    buf = io.BytesIO()
    page_w, page_h = A4
    c = Canvas(buf, pagesize=A4)
    c.setFillColor(colors.black)

    # Centred title, then subtitle in a smaller font.
    c.setFont("Helvetica-Bold", 40)
    c.drawCentredString(page_w / 2, page_h * 0.74, "TaskFlow")
    c.setFont("Helvetica", 18)  # smaller than TaskFlow
    c.drawCentredString(page_w / 2, page_h * 0.74 - 30, "Python Capstone Project")

    # Bottom-left box with details.
    left = 0.8 * inch
    bottom = 0.8 * inch
    box_w = page_w - 2 * left
    box_h = 0.22 * inch * len(COVER_DETAILS) + 0.24 * inch
    c.setStrokeColor(colors.black)
    c.setLineWidth(1)
    c.rect(left, bottom, box_w, box_h, stroke=1, fill=0)
    c.setFont("Helvetica", 9.5)
    line_y = bottom + box_h - 0.18 * inch
    for line in COVER_DETAILS:
        c.drawString(left + 0.1 * inch, line_y, line)
        line_y -= 0.22 * inch

    c.showPage()
    c.save()
    buf.seek(0)
    return buf.getvalue()


def main() -> None:
    b = PdfBuilder(
        "TaskFlow",
        author=NAME,
        subject="Python capstone",
        footer="TaskFlow",
    )

    b.heading("Project", 1)
    b.paragraph(
        "One Python application for tracking tasks and seeing productivity. "
        "Terminal menu and web dashboard share the same code and the same "
        "data/tasks.json file."
    )
    b.bullets(
        [
            "Name: TaskFlow",
            f"Student: {NAME}",
            f"Roll no: {ROLL_NO}",
            f"Course: {COURSE}",
            f"Semester: {SEMESTER}",
            "Type: BCA Semester 1 Python capstone",
            "Storage: JSON file, with CSV export",
            "Analysis: Pandas metrics",
            "Charts: generated PNGs",
        ]
    )

    b.heading("Phase 1 - Design", 1)
    b.paragraph(
        "Plan first. Task fields, categories, priority rules, storage method "
        "and output format are written down."
    )
    b.bullets(
        [
            "Task fields: id, title, category, priority, status, dates, effort, tags, notes.",
            "Categories: Study, Work, Personal, Health, Finance, Chores.",
            "Priority: Low, Medium, High, Critical; overdue work escalates.",
            "Storage: data/tasks.json; backups; corrupt-file recovery.",
        ]
    )

    b.heading("Phase 2 - Task management and file storage", 1)
    b.paragraph(
        "Add, update, delete, search, filter, sort, display and save tasks. "
        "Input is validated. Records are saved to JSON; tasks.csv can be exported."
    )
    b.bullets(
        [
            "Add a task.",
            "View tasks.",
            "Search and filter.",
            "Update a task.",
            "Complete a task.",
            "Delete a task.",
            "Focus today (top 5).",
        ]
    )

    b.heading("Phase 3 - Productivity analysis and visualization", 1)
    b.paragraph(
        "Pandas reads the stored tasks and produces summaries: completion rate, "
        "overdue count, on-time rate, effort accuracy, streaks, weekly trend, "
        "category and priority breakdowns, plus written insights."
    )
    b.paragraph(
        "The app generates chart PNGs (status mix, weekly trend, category, "
        "priority) into artifacts/plots/. In this PDF, screenshots are shown "
        "instead of chart images."
    )

    b.heading("Phase 4 - Testing and exception handling", 1)
    b.paragraph(
        "pytest suite with valid, invalid and boundary inputs. 115 tests pass. "
        "Errors are handled: bad input rejected, bad choice ignored, missing "
        "task id rejected, corrupt JSON restored, disk-write failure rolled back."
    )
    b.paragraph("Run: python -m pytest -q")

    b.heading("Phase 5 - Final report and demonstration", 1)
    b.paragraph(
        "This PDF, README, Markdown report, Word report, screenshots and "
        "output traces. One working application."
    )
    b.bullets(
        [
            "Run CLI: python app.py",
            "Run dashboard: streamlit run dashboard.py",
            "Sample data: python scripts/generate_seed.py --reset",
            "Rebuild reports: python scripts/build_report.py",
        ]
    )

    b.heading("Screenshots", 1)
    n = 0
    for name, caption in SCREENSHOTS:
        src = SCREENSHOTS_DIR / name
        if src.exists():
            n += 1
            b.image(src, width_inches=6.0, caption=f"{n}. {caption}")

    b.heading("Summary", 1)
    b.paragraph(
        "TaskFlow is one Python application that manages tasks, saves them in "
        "JSON, analyses productivity with Pandas, generates charts, is tested, "
        "and documents everything. Built simply, no extra fluff."
    )

    rest_path = ROOT / "docs" / ".report_body.pdf"
    b.save(rest_path)

    writer = PdfWriter()
    cover_reader = PdfReader(io.BytesIO(cover_pdf_bytes()))
    for page in cover_reader.pages:
        writer.add_page(page)
    rest_reader = PdfReader(str(rest_path))
    for page in rest_reader.pages:
        writer.add_page(page)

    with open(OUT, "wb") as fh:
        writer.write(fh)

    try:
        rest_path.unlink()
    except OSError:
        pass

    print("wrote", OUT, OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
