import copy

import pytest
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from pypdf import PdfReader

from job_scout import cv_layout, cv_render, master_cv, tailored_cv
from job_scout.cv_layout import Block

from conftest import FIXTURES
from test_master_cv import EXAMPLE

CV = master_cv.load(EXAMPLE)
TAILORED = tailored_cv.load(FIXTURES / "tailored_example.json")
FONT = cv_render.find_font()
needs_font = pytest.mark.skipif(FONT is None, reason="no system font with Polish letters")

EXPECTED_BLOCKS = [
    Block("name", "First Last"),
    Block("headline", "QA Engineer"),
    Block("contact", "Gdańsk, Poland | you@example.com | +48 000 000 000"
          " | https://github.com/your-login | https://www.linkedin.com/in/your-login"),
    Block("heading", "Summary"),
    Block("paragraph", TAILORED["summary"]),
    Block("heading", "Experience"),
    Block("entry", "QA Engineer — Company Name | 2023-01 – present"),
    Block("bullet", "Designed and ran manual test cases, tracked defects in Jira."),
    Block("bullet", "Automated regression checks with Playwright and TypeScript in CI."),
    Block("entry", "Previous role (also non-IT: it shows transferable skills) — Company Name | 2020-06 – 2022-12"),
    Block("bullet", "Earlier role with transferable skills."),
    Block("heading", "Projects"),
    Block("entry", "job-scout-agent | 2026-10 – present"),
    Block("bullet", "Built a Python job-search agent: email alerts, de-duplication, scoring, daily digest."),
    Block("bullet", "Wrote its pytest suite, run in GitHub Actions on two Python versions."),
    Block("heading", "Skills"),
    Block("bullet", "Python (working)"),
    Block("bullet", "Playwright (basic)"),
    Block("note", "I hereby consent to the processing of my personal data for the purposes of the recruitment"
          " process in accordance with Regulation (EU) 2016/679 of the European Parliament and of the"
          " Council of 27 April 2016 (GDPR)."),
]


def test_layout_of_example():
    assert cv_layout.build(TAILORED, CV) == EXPECTED_BLOCKS


def test_entry_heading_is_repeated_when_facts_are_not_adjacent():
    tailored = copy.deepcopy(TAILORED)
    tailored["sections"] = [{"title": "Experience", "bullets": [
        {"text": "a", "fact_id": "job-1-1"},
        {"text": "b", "fact_id": "job-2-1"},
        {"text": "c", "fact_id": "job-1-2"},
    ]}]
    entries = [b.text for b in cv_layout.build(tailored, CV) if b.kind == "entry"]
    assert [e.split(" | ")[0].split(" — ")[0] for e in entries] == [
        "QA Engineer", "Previous role (also non-IT: it shows transferable skills)", "QA Engineer"
    ]


def test_optional_person_fields_and_clause_can_be_missing():
    cv = copy.deepcopy(CV)
    cv["person"] = {"name": "Anna Nowak", "email": "anna@example.org"}
    del cv["consent_clause"]
    blocks = cv_layout.build(TAILORED, cv)
    assert blocks[:2] == [Block("name", "Anna Nowak"), Block("contact", "anna@example.org")]
    assert blocks[-1].kind != "note"


def test_docx_has_every_block_in_order(tmp_path):
    path = tmp_path / "cv.docx"
    cv_render.to_docx(EXPECTED_BLOCKS, path)
    doc = Document(path)
    # An entry's dates sit after a tab, flush right.
    expected = [b.text.replace(" | ", "\t") if b.kind == "entry" else b.text for b in EXPECTED_BLOCKS]
    assert [p.text for p in doc.paragraphs] == expected
    assert doc.tables == []
    assert doc.paragraphs[3].style.name == "Heading 1"
    assert doc.paragraphs[3].runs[0].font.all_caps
    assert doc.paragraphs[4].alignment is None  # body text stays left-aligned
    assert doc.paragraphs[0].alignment == WD_ALIGN_PARAGRAPH.CENTER
    assert doc.paragraphs[7].style.name == "List Bullet"


def test_docx_entry_without_dates_has_no_tab(tmp_path):
    path = tmp_path / "cv.docx"
    cv_render.to_docx([Block("entry", "job-scout-agent")], path)
    assert Document(path).paragraphs[0].text == "job-scout-agent"


@needs_font
def test_pdf_contains_text_with_polish_letters(tmp_path):
    path = tmp_path / "cv.pdf"
    cv_render.to_pdf(cv_layout.build(TAILORED, CV), path, FONT)
    text = PdfReader(path).pages[0].extract_text()
    assert "First Last" in text
    assert "SUMMARY" in text  # section headings are printed in capitals
    assert "2023-01 – present" in text
    assert "Gdańsk" in text  # names keep their Polish letters in the English CV
    assert "I hereby consent" in text


@needs_font
def test_long_cv_continues_on_next_page(tmp_path):
    blocks = [Block("bullet", f"Achievement number {i} with enough words to wrap onto a second line of text.")
              for i in range(120)]
    path = tmp_path / "cv.pdf"
    cv_render.to_pdf(blocks, path, FONT)
    assert len(PdfReader(path).pages) > 1


def test_find_font_returns_existing_files_or_none():
    assert FONT is None or (FONT[0].exists() and FONT[1].exists())
