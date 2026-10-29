"""Write CV layout blocks as DOCX or PDF.

Both outputs are plain and ATS-friendly: text only, no tables, columns or images.
The look: one column, centred header, a thin rule under each section heading,
and an entry's dates flush right on its title line.
"""

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor
from fpdf import FPDF

from job_scout.cv_layout import Block

# Fonts with Polish letters that are usually already installed: (regular, bold).
SYSTEM_FONTS = [
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
]
DOCX_FONT = "Arial"

CENTRED = {"name", "headline", "contact"}
GREY = {"contact", "note"}
INK_RGB = (0, 0, 0)
GREY_RGB = (85, 85, 85)
RULE_RGB = (170, 170, 170)
DATE_SIZE = 9.5  # pt, for the dates at the right of an entry

# kind: (font size in pt, bold, space before in pt, space after in pt)
DOCX_STYLE = {
    "name": (20, True, 0, 0),
    "headline": (12, False, 0, 2),
    "contact": (9, False, 0, 0),
    "heading": (11, True, 12, 4),
    "entry": (11, True, 6, 0),
    "paragraph": (10.5, False, 0, 0),
    "bullet": (10.5, False, 0, 0),
    "note": (7.5, False, 18, 0),
}

# kind: (font size in pt, bold, line height in mm, space before in mm)
PDF_STYLE = {
    "name": (20, True, 9, 0),
    "headline": (12, False, 6, 0),
    "contact": (9, False, 5, 0.5),
    "heading": (11, True, 6, 5),
    "entry": (11, True, 6, 2),
    "paragraph": (10.5, False, 5, 0),
    "bullet": (10.5, False, 5, 0.5),
    "note": (7.5, False, 3.5, 6),
}


def find_font() -> tuple[Path, Path] | None:
    for regular, bold in SYSTEM_FONTS:
        if Path(regular).exists() and Path(bold).exists():
            return Path(regular), Path(bold)
    return None


def _split_dates(block: Block) -> tuple[str, str]:
    """An entry's dates follow its last ' | ' (see cv_layout); other blocks have none."""
    if block.kind == "entry" and " | " in block.text:
        name, _, dates = block.text.rpartition(" | ")
        return name, dates
    return block.text, ""


def to_docx(blocks: list[Block], path: Path) -> None:
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    section.left_margin = section.right_margin = Mm(18)
    section.top_margin = section.bottom_margin = Mm(15)
    text_width = section.page_width - section.left_margin - section.right_margin
    for block in blocks:
        size, bold, before, after = DOCX_STYLE[block.kind]
        if block.kind == "heading":
            paragraph = doc.add_heading(level=1)
            _bottom_rule(paragraph)
        elif block.kind == "bullet":
            paragraph = doc.add_paragraph(style="List Bullet")
        else:
            paragraph = doc.add_paragraph()
        paragraph.paragraph_format.space_before = Pt(before)
        paragraph.paragraph_format.space_after = Pt(after)
        if block.kind in CENTRED:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        text, dates = _split_dates(block)
        _docx_run(paragraph, text, size, bold, GREY_RGB if block.kind in GREY else INK_RGB)
        if block.kind == "heading":
            paragraph.runs[0].font.all_caps = True
        if dates:
            paragraph.paragraph_format.tab_stops.add_tab_stop(text_width, WD_TAB_ALIGNMENT.RIGHT)
            _docx_run(paragraph, "\t" + dates, DATE_SIZE, False, GREY_RGB)
    doc.save(path)


def _docx_run(paragraph, text: str, size: float, bold: bool, rgb: tuple[int, int, int]) -> None:
    run = paragraph.add_run(text)
    run.font.name = DOCX_FONT
    run.font.size = Pt(size)
    run.font.color.rgb = RGBColor(*rgb)
    run.bold = bold


def _bottom_rule(paragraph) -> None:
    """A thin line under the paragraph. Called before any other paragraph setting,
    so the border lands ahead of spacing and alignment, the order Word expects."""
    bottom = OxmlElement("w:bottom")
    color = "".join(f"{c:02X}" for c in RULE_RGB)
    for key, value in {"val": "single", "sz": "4", "space": "1", "color": color}.items():
        bottom.set(qn(f"w:{key}"), value)
    border = OxmlElement("w:pBdr")
    border.append(bottom)
    paragraph._p.get_or_add_pPr().append(border)


def to_pdf(blocks: list[Block], path: Path, font: tuple[Path, Path]) -> None:
    pdf = FPDF(format="A4")
    pdf.set_margins(18, 15)
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_font("body", "", str(font[0]))
    pdf.add_font("body", "B", str(font[1]))
    pdf.set_draw_color(*RULE_RGB)
    pdf.add_page()
    for block in blocks:
        size, bold, height, space = PDF_STYLE[block.kind]
        pdf.ln(space)
        text, dates = _split_dates(block)
        width = 0  # up to the right margin
        if dates:
            if pdf.will_page_break(height):
                pdf.add_page()
            y = pdf.get_y()
            pdf.set_font("body", "", DATE_SIZE)
            pdf.set_text_color(*GREY_RGB)
            pdf.cell(0, height, dates, align="R")
            width = pdf.epw - pdf.get_string_width(dates) - 4
            pdf.set_xy(pdf.l_margin, y)
        pdf.set_font("body", "B" if bold else "", size)
        pdf.set_text_color(*(GREY_RGB if block.kind in GREY else INK_RGB))
        if block.kind == "heading":
            text = text.upper()
        if block.kind == "bullet":
            pdf.set_x(pdf.l_margin + 3)
            pdf.cell(4, height, "•")  # wrapped lines stay indented under the text
        align = "C" if block.kind in CENTRED else "L"
        pdf.multi_cell(width, height, text, align=align, new_x="LMARGIN", new_y="NEXT")
        if block.kind == "heading":
            left, right = pdf.l_margin + pdf.c_margin, pdf.w - pdf.r_margin - pdf.c_margin  # flush with the text
            pdf.line(left, pdf.get_y(), right, pdf.get_y())
            pdf.ln(2)
    pdf.output(str(path))
