"""Tests for the minimal-colour PDF report renderer."""

from __future__ import annotations

from pathlib import Path

from src.pdf_writer import PdfBuilder, markup, plain


def test_plain_replaces_unprintable_typography():
    assert plain("one \u2014 two \u2192 three \u2713") == "one - two -> three OK"


def test_markup_escapes_html_and_keeps_bold_and_code():
    rendered = markup("A & B with **bold** and `code`")
    assert "&amp;" in rendered
    assert "<b>bold</b>" in rendered
    assert "<font" in rendered


def test_pdf_builder_writes_a_complete_document(tmp_path: Path):
    target = tmp_path / "report.pdf"
    builder = PdfBuilder("TaskFlow report", author="Gurnoor Kaur")
    builder.title_page("Python Capstone Project Report", ["Gurnoor Kaur", "TaskFlow"])
    builder.heading("Overview", 1)
    builder.paragraph("Black, white and gray.")
    builder.bullets(["One", "Two"])
    builder.table(("Metric", "Value"), [("Tests", "115")], widths=(2, 1))
    builder.code_block("python app.py")
    builder.save(target)

    payload = target.read_bytes()
    assert payload.startswith(b"%PDF")
    assert payload.rstrip().endswith(b"%%EOF")
    assert target.stat().st_size > 1000
