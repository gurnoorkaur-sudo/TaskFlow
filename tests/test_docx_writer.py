"""Tests for the dependency-free DOCX report writer."""

from __future__ import annotations

import base64
import zipfile
from xml.etree import ElementTree

import pytest

from src.docx_writer import DocxBuilder, png_dimensions

ONE_PIXEL_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII="
)


def test_docx_package_is_valid_and_complete(tmp_path):
    image = tmp_path / "pixel.png"
    image.write_bytes(ONE_PIXEL_PNG)

    builder = DocxBuilder("Test report", author="Author", subject="Subject")
    builder.heading("1. Introduction")
    builder.paragraph("Hello DOCX")
    builder.bullets(["First point", "Second point"])
    builder.table(("Metric", "Value"), [("Tasks", 60), ("Rate", "72%")])
    builder.image(image, width_inches=1.0, caption="Figure 1")
    target = builder.save(tmp_path / "report.docx")

    with zipfile.ZipFile(target) as archive:
        names = set(archive.namelist())
        assert "word/document.xml" in names
        assert "word/styles.xml" in names
        assert "word/numbering.xml" in names
        assert "word/footer1.xml" in names
        assert "word/media/image1.png" in names
        assert "word/_rels/document.xml.rels" in names
        for part in (
            "[Content_Types].xml",
            "_rels/.rels",
            "word/document.xml",
            "word/styles.xml",
            "word/numbering.xml",
            "word/footer1.xml",
            "word/_rels/document.xml.rels",
            "docProps/core.xml",
            "docProps/app.xml",
        ):
            ElementTree.fromstring(archive.read(part))
        document = archive.read("word/document.xml").decode("utf-8")
        assert "Hello DOCX" in document
        assert 'r:embed="rId4"' in document
        assert "<w:tbl>" in document


def test_png_dimensions_reads_header(tmp_path):
    image = tmp_path / "pixel.png"
    image.write_bytes(ONE_PIXEL_PNG)
    assert png_dimensions(image) == (1, 1)


def test_png_dimensions_rejects_non_png(tmp_path):
    not_png = tmp_path / "file.txt"
    not_png.write_text("hello", encoding="utf-8")
    with pytest.raises(ValueError):
        png_dimensions(not_png)


def test_missing_image_raises(tmp_path):
    builder = DocxBuilder("Test")
    with pytest.raises(FileNotFoundError):
        builder.image(tmp_path / "missing.png")
