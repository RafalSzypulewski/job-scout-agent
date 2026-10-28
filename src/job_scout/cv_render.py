"""Write CV layout blocks as DOCX or PDF.

Both outputs are plain and ATS-friendly: text only, no tables, columns or images.
"""

from pathlib import Path

from docx import Document
from docx.shared import Pt
from fpdf import FPDF

from job_scout.cv_layout import Block

# Fonts with Polish letters that are usually already installed: (regular, bold).
SYSTEM_FONTS = [
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
]

# kind: (font size in pt, bold)
DOCX_STYLE = {
    "name": (20, True),
    "headline": (12, False),
    "contact": (9, False),
    "entry": (11, True),
    "paragraph": (11, False),
    "note": (8, False),
}

# kind: (font size in pt, bold, line height in mm, space before in mm)
PDF_STYLE = {
    "name": (20, True, 9, 0),
    "headline": (12, False, 6, 0),
    "contact": (9, False, 5, 0),
    "heading": (13, True, 7, 4),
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


def to_docx(blocks: list[Block], path: Path) -> None:
    doc = Document()
    for block in blocks:
        if block.kind == "heading":
            doc.add_heading(block.text, level=1)
        elif block.kind == "bullet":
            doc.add_paragraph(block.text, style="List Bullet")
        else:
            size, bold = DOCX_STYLE[block.kind]
            run = doc.add_paragraph().add_run(block.text)
            run.font.size = Pt(size)
            run.bold = bold
    doc.save(path)


def to_pdf(blocks: list[Block], path: Path, font: tuple[Path, Path]) -> None:
    pdf = FPDF(format="A4")
    pdf.set_margins(18, 15)
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_font("body", "", str(font[0]))
    pdf.add_font("body", "B", str(font[1]))
    pdf.add_page()
    for block in blocks:
        size, bold, height, space = PDF_STYLE[block.kind]
        pdf.ln(space)
        pdf.set_font("body", "B" if bold else "", size)
        if block.kind == "bullet":
            pdf.set_x(pdf.l_margin + 3)
            pdf.cell(4, height, "•")  # wrapped lines stay indented under the text
        pdf.multi_cell(0, height, block.text, align="L", new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(path))
