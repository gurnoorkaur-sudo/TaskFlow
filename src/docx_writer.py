"""Minimal, dependency-free DOCX writer used by the capstone report builder.

The project deliberately avoids ``python-docx`` so the submission installs with
only the data-visualisation dependencies. A DOCX file is a ZIP package of XML
parts, and this module writes the small subset needed for a report: headings,
paragraphs, bullet lists, tables, images and a page-numbered footer.
"""

from __future__ import annotations

import struct
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Sequence
from xml.sax.saxutils import escape

NS_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_PIC = "http://schemas.openxmlformats.org/drawingml/2006/picture"

CONTENT_WIDTH_TWIPS = 9000
EMU_PER_INCH = 914400


def _run(
    text: str,
    *,
    bold: bool = False,
    italic: bool = False,
    size: int | None = None,
    color: str | None = None,
) -> str:
    props: list[str] = []
    if bold:
        props.append("<w:b/>")
    if italic:
        props.append("<w:i/>")
    if color:
        props.append(f'<w:color w:val="{color}"/>')
    if size:
        props.append(f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>')
    rpr = f"<w:rPr>{''.join(props)}</w:rPr>" if props else ""
    return f'<w:r>{rpr}<w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def _paragraph(
    runs: str,
    *,
    style: str | None = None,
    align: str | None = None,
    keep_next: bool = False,
) -> str:
    props: list[str] = []
    if style:
        props.append(f'<w:pStyle w:val="{style}"/>')
    if keep_next:
        props.append("<w:keepNext/>")
    if align:
        props.append(f'<w:jc w:val="{align}"/>')
    ppr = f"<w:pPr>{''.join(props)}</w:pPr>" if props else ""
    return f"<w:p>{ppr}{runs}</w:p>"


def png_dimensions(path: Path) -> tuple[int, int]:
    """Read width/height from a PNG IHDR chunk."""
    with path.open("rb") as handle:
        header = handle.read(24)
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path} is not a PNG file")
    width, height = struct.unpack(">II", header[16:24])
    return width, height


class DocxBuilder:
    def __init__(self, title: str, author: str = "Gurnoor Kaur", subject: str = "") -> None:
        self.title = title
        self.author = author
        self.subject = subject
        self.blocks: list[str] = []
        self.images: list[Path] = []
        self._drawing_id = 0

    # -- content ------------------------------------------------------------
    def heading(self, text: str, level: int = 1) -> None:
        level = max(1, min(3, level))
        self.blocks.append(_paragraph(_run(text), style=f"Heading{level}", keep_next=True))

    def title_page(self, subtitle: str, lines: Sequence[str]) -> None:
        self.blocks.append(_paragraph(_run(self.title), style="Title"))
        self.blocks.append(_paragraph(_run(subtitle, italic=True, size=26, color="44546A"), align="center"))
        self.blocks.append(_paragraph("", style="Normal"))
        for line in lines:
            self.blocks.append(_paragraph(_run(line, size=22), align="center"))
        self.blocks.append(
            _paragraph(_run("=" * 40, color="3454D1", size=20), align="center")
        )
        self.page_break()

    def paragraph(self, text: str, *, bold: bool = False, italic: bool = False) -> None:
        self.blocks.append(_paragraph(_run(text, bold=bold, italic=italic)))

    def bullets(self, items: Iterable[str]) -> None:
        for item in items:
            runs = _run(str(item))
            paragraph = (
                "<w:p><w:pPr><w:pStyle w:val=\"ListParagraph\"/>"
                "<w:numPr><w:ilvl w:val=\"0\"/><w:numId w:val=\"1\"/></w:numPr>"
                f"</w:pPr>{runs}</w:p>"
            )
            self.blocks.append(paragraph)

    def table(
        self,
        headers: Sequence[str],
        rows: Iterable[Sequence[object]],
        *,
        widths: Sequence[float] | None = None,
    ) -> None:
        headers = list(headers)
        column_count = max(1, len(headers))
        if widths is None:
            widths = [1.0] * column_count
        weights = list(widths)[:column_count]
        if len(weights) < column_count:
            weights += [1.0] * (column_count - len(weights))
        total_weight = sum(weights) or 1.0
        column_widths = [int(CONTENT_WIDTH_TWIPS * weight / total_weight) for weight in weights]

        border = (
            '<w:tblBorders>'
            '<w:top w:val="single" w:sz="4" w:space="0" w:color="BFC7D5"/>'
            '<w:left w:val="single" w:sz="4" w:space="0" w:color="BFC7D5"/>'
            '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="BFC7D5"/>'
            '<w:right w:val="single" w:sz="4" w:space="0" w:color="BFC7D5"/>'
            '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="D9E1EC"/>'
            '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="D9E1EC"/>'
            "</w:tblBorders>"
        )
        xml = [
            "<w:tbl>",
            "<w:tblPr>",
            f'<w:tblW w:w="{CONTENT_WIDTH_TWIPS}" w:type="dxa"/>',
            '<w:tblLayout w:type="fixed"/>',
            border,
            '<w:tblCellMar><w:top w:w="50" w:type="dxa"/><w:left w:w="80" w:type="dxa"/>'
            '<w:bottom w:w="50" w:type="dxa"/><w:right w:w="80" w:type="dxa"/></w:tblCellMar>',
            "</w:tblPr>",
            "<w:tblGrid>",
        ]
        xml += [f'<w:gridCol w:w="{width}"/>' for width in column_widths]
        xml.append("</w:tblGrid>")

        def cell(text: object, width: int, *, header: bool = False) -> str:
            shading = '<w:shd w:val="clear" w:color="auto" w:fill="DCE6F1"/>' if header else ""
            runs = _run(str(text), bold=header, size=18)
            return (
                f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>{shading}'
                '<w:vAlign w:val="center"/></w:tcPr>'
                f"{_paragraph(runs, style='TableText')}</w:tc>"
            )

        header_cells = "".join(
            cell(header, column_widths[index], header=True) for index, header in enumerate(headers)
        )
        xml.append(f"<w:tr><w:trPr><w:tblHeader/></w:trPr>{header_cells}</w:tr>")

        for row in rows:
            values = list(row)[:column_count]
            values += [""] * (column_count - len(values))
            cells = "".join(cell(value, column_widths[index]) for index, value in enumerate(values))
            xml.append(f"<w:tr>{cells}</w:tr>")
        xml.append("</w:tbl>")
        # Word requires an empty paragraph between consecutive tables.
        self.blocks.append("".join(xml))
        self.blocks.append(_paragraph(""))

    def image(self, path: Path | str, width_inches: float = 6.1, caption: str | None = None) -> None:
        source = Path(path)
        if not source.exists():
            raise FileNotFoundError(f"Report image not found: {source}")
        self.images.append(source)
        image_index = len(self.images)
        relationship_id = f"rId{3 + image_index}"
        drawing_id = self._drawing_id + 1
        self._drawing_id = drawing_id

        pixel_width, pixel_height = png_dimensions(source)
        width_emu = int(width_inches * EMU_PER_INCH)
        height_emu = int(width_emu * pixel_height / pixel_width)
        maximum_height = int(7.0 * EMU_PER_INCH)
        if height_emu > maximum_height:
            height_emu = maximum_height
            width_emu = int(height_emu * pixel_width / pixel_height)

        drawing = f"""
<w:r><w:drawing>
<wp:inline distT="0" distB="0" distL="0" distR="0">
<wp:extent cx="{width_emu}" cy="{height_emu}"/>
<wp:docPr id="{drawing_id}" name="Picture {drawing_id}" descr="{escape(source.name)}"/>
<a:graphic><a:graphicData uri="{NS_PIC}">
<pic:pic>
<pic:nvPicPr><pic:cNvPr id="{drawing_id}" name="{escape(source.name)}"/><pic:cNvPicPr/></pic:nvPicPr>
<pic:blipFill><a:blip r:embed="{relationship_id}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>
<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{width_emu}" cy="{height_emu}"/></a:xfrm>
<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>
</pic:pic>
</a:graphicData></a:graphic>
</wp:inline>
</w:drawing></w:r>"""
        self.blocks.append(_paragraph(drawing, align="center", keep_next=bool(caption)))
        if caption:
            self.blocks.append(_paragraph(_run(caption, italic=True, size=18, color="667085"), style="Caption"))

    def code_block(self, text: str) -> None:
        """Append a monospaced, lightly shaded block (terminal traces, examples)."""
        lines = str(text).rstrip().splitlines() or [""]
        for line in lines:
            escaped = escape(line) if line else " "
            runs = (
                '<w:r><w:rPr><w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/>'
                '<w:sz w:val="15"/><w:szCs w:val="15"/></w:rPr>'
                f'<w:t xml:space="preserve">{escaped}</w:t></w:r>'
            )
            self.blocks.append(_paragraph(runs, style="CodeBlock"))

    def page_break(self) -> None:
        self.blocks.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')

    def spacer(self) -> None:
        self.blocks.append(_paragraph(""))

    # -- package ------------------------------------------------------------
    def document_xml(self) -> str:
        sect = (
            "<w:sectPr>"
            '<w:footerReference w:type="default" r:id="rId3"/>'
            '<w:pgSz w:w="11906" w:h="16838"/>'
            '<w:pgMar w:top="1418" w:right="1418" w:bottom="1418" w:left="1418" '
            'w:header="720" w:footer="720" w:gutter="0"/>'
            "</w:sectPr>"
        )
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<w:document xmlns:w="{NS_W}" xmlns:r="{NS_R}" xmlns:wp="{NS_WP}" '
            f'xmlns:a="{NS_A}" xmlns:pic="{NS_PIC}">'
            "<w:body>"
            + "".join(self.blocks)
            + sect
            + "</w:body></w:document>"
        )

    def save(self, path: Path | str) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        document = self.document_xml()

        styles = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="{NS_W}">
<w:docDefaults>
<w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>
<w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr></w:rPrDefault>
<w:pPrDefault><w:pPr><w:spacing w:after="120" w:line="276" w:lineRule="auto"/></w:pPr></w:pPrDefault>
</w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>
<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/>
<w:next w:val="Normal"/><w:qFormat/><w:pPr><w:spacing w:before="600" w:after="240"/><w:jc w:val="center"/></w:pPr>
<w:rPr><w:b/><w:color w:val="1F3864"/><w:sz w:val="52"/><w:szCs w:val="52"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/>
<w:next w:val="Normal"/><w:qFormat/><w:pPr><w:spacing w:before="320" w:after="140"/><w:keepNext/></w:pPr>
<w:rPr><w:b/><w:color w:val="1F3864"/><w:sz w:val="32"/><w:szCs w:val="32"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/>
<w:next w:val="Normal"/><w:qFormat/><w:pPr><w:spacing w:before="240" w:after="100"/><w:keepNext/></w:pPr>
<w:rPr><w:b/><w:color w:val="2F5597"/><w:sz w:val="26"/><w:szCs w:val="26"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/><w:basedOn w:val="Normal"/>
<w:next w:val="Normal"/><w:qFormat/><w:pPr><w:spacing w:before="200" w:after="80"/><w:keepNext/></w:pPr>
<w:rPr><w:b/><w:color w:val="3454D1"/><w:sz w:val="23"/><w:szCs w:val="23"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="ListParagraph"><w:name w:val="List Paragraph"/><w:basedOn w:val="Normal"/>
<w:pPr><w:spacing w:after="60"/><w:ind w:left="720" w:hanging="360"/></w:pPr></w:style>
<w:style w:type="paragraph" w:styleId="Caption"><w:name w:val="Caption"/><w:basedOn w:val="Normal"/>
<w:pPr><w:spacing w:after="200"/><w:jc w:val="center"/></w:pPr>
<w:rPr><w:i/><w:color w:val="667085"/><w:sz w:val="18"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="TableText"><w:name w:val="Table Text"/><w:basedOn w:val="Normal"/>
<w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>
<w:rPr><w:sz w:val="18"/><w:szCs w:val="18"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="CodeBlock"><w:name w:val="Code Block"/><w:basedOn w:val="Normal"/>
<w:pPr><w:spacing w:before="0" w:after="0" w:line="220" w:lineRule="auto"/>
<w:shd w:val="clear" w:color="auto" w:fill="F4F6F9"/><w:ind w:left="120" w:right="120"/></w:pPr>
<w:rPr><w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/>
<w:sz w:val="15"/><w:szCs w:val="15"/></w:rPr></w:style>
</w:styles>"""

        numbering = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:numbering xmlns:w="{NS_W}">
<w:abstractNum w:abstractNumId="0">
<w:multiLevelType w:val="hybridMultilevel"/>
<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="\u2022"/>
<w:lvlJc w:val="left"/><w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr>
<w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/></w:rPr></w:lvl>
</w:abstractNum>
<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>
</w:numbering>"""

        footer = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:ftr xmlns:w="{NS_W}" xmlns:r="{NS_R}">
<w:p><w:pPr><w:jc w:val="center"/></w:pPr>
<w:r><w:rPr><w:color w:val="808080"/><w:sz w:val="16"/></w:rPr>
<w:t xml:space="preserve">TaskFlow capstone report  |  Gurnoor Kaur  |  page </w:t></w:r>
<w:r><w:fldChar w:fldCharType="begin"/></w:r>
<w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>
<w:r><w:fldChar w:fldCharType="separate"/></w:r>
<w:r><w:t>1</w:t></w:r>
<w:r><w:fldChar w:fldCharType="end"/></w:r>
</w:p></w:ftr>"""

        content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Default Extension="png" ContentType="image/png"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>
<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>
<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>
</Types>"""

        package_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>
</Relationships>"""

        document_rels = [
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">',
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>',
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/numbering" Target="numbering.xml"/>',
            '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>',
        ]
        for index, image in enumerate(self.images, start=1):
            document_rels.append(
                f'<Relationship Id="rId{3 + index}" '
                'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
                f'Target="media/image{index}{image.suffix.lower()}"/>'
            )
        document_rels.append("</Relationships>")
        document_rels_xml = "".join(document_rels)

        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        core = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
 xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/"
 xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<dc:title>{escape(self.title)}</dc:title>
<dc:subject>{escape(self.subject)}</dc:subject>
<dc:creator>{escape(self.author)}</dc:creator>
<cp:lastModifiedBy>{escape(self.author)}</cp:lastModifiedBy>
<dcterms:created xsi:type="dcterms:W3CDTF">{timestamp}</dcterms:created>
<dcterms:modified xsi:type="dcterms:W3CDTF">{timestamp}</dcterms:modified>
</cp:coreProperties>"""

        app = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
 xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">
<Application>TaskFlow Report Builder</Application>
</Properties>"""

        with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", content_types)
            archive.writestr("_rels/.rels", package_rels)
            archive.writestr("docProps/core.xml", core)
            archive.writestr("docProps/app.xml", app)
            archive.writestr("word/document.xml", document)
            archive.writestr("word/styles.xml", styles)
            archive.writestr("word/numbering.xml", numbering)
            archive.writestr("word/footer1.xml", footer)
            archive.writestr("word/_rels/document.xml.rels", document_rels_xml)
            for index, image in enumerate(self.images, start=1):
                archive.write(image, f"word/media/image{index}{image.suffix.lower()}")
        return target
