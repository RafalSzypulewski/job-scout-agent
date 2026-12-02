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
    Block("heading", "Skills"),
    Block("paragraph", "Python, Playwright"),
    Block("heading", "Experience"),
    Block("entry", "QA Engineer — Company Name | 01/2023 – Present"),
    Block("bullet", "Designed and ran manual test cases, tracked defects in Jira."),
    Block("bullet", "Automated regression checks with Playwright and TypeScript in CI."),
    Block("entry", "Previous role (also non-IT: it shows transferable skills) — Company Name | 06/2020 – 12/2022"),
    Block("bullet", "Earlier role with transferable skills."),
    Block("heading", "Personal Projects"),
    Block("entry", "job-scout-agent | https://github.com/your-login/job-scout-agent"),
    Block("bullet", "Built a Python job-search agent: email alerts, de-duplication, scoring, daily digest."),
    Block("bullet", "Wrote its pytest suite, run in GitHub Actions on two Python versions."),
    Block("note", "I hereby consent to the processing of my personal data for the purposes of the recruitment"
          " process in accordance with Regulation (EU) 2016/679 of the European Parliament and of the"
          " Council of 27 April 2016 (GDPR)."),
]


def test_layout_of_example():
    assert cv_layout.build(TAILORED, CV) == EXPECTED_BLOCKS


def test_sections_come_from_the_master_cv_not_the_ai_titles():
    tailored = copy.deepcopy(TAILORED)
    tailored["sections"] = [
        {"title": "Projects", "bullets": [{"text": "p", "fact_id": "proj-job-scout-1"}]},
        {"title": "Whatever", "bullets": [{"text": "s", "fact_id": "skill-python"}]},
    ]
    headings = [b.text for b in cv_layout.build(tailored, CV) if b.kind == "heading"]
    assert headings == ["Summary", "Skills", "Personal Projects"]


def test_skills_are_one_comma_separated_line_of_master_cv_names():
    tailored = copy.deepcopy(TAILORED)
    tailored["sections"] = [{"title": "Skills", "bullets": [
        {"text": "Playwright (basic)", "fact_id": "skill-playwright"},
        {"text": "Python (working)", "fact_id": "skill-python"},
        {"text": "Playwright again", "fact_id": "skill-playwright"},
    ]}]
    blocks = cv_layout.build(tailored, CV)
    assert blocks[5:7] == [Block("heading", "Skills"), Block("paragraph", "Playwright, Python")]


def test_facts_of_one_entry_are_grouped_under_one_heading():
    tailored = copy.deepcopy(TAILORED)
    tailored["sections"] = [{"title": "Experience", "bullets": [
        {"text": "a", "fact_id": "job-1-1"},
        {"text": "b", "fact_id": "job-2-1"},
        {"text": "c", "fact_id": "job-1-2"},
    ]}]
    blocks = cv_layout.build(tailored, CV)
    assert [(b.kind, b.text) for b in blocks[5:]][:7] == [
        ("heading", "Experience"),
        ("entry", "QA Engineer — Company Name | 01/2023 – Present"),
        ("bullet", "a"),
        ("bullet", "c"),
        ("entry", "Previous role (also non-IT: it shows transferable skills) — Company Name | 06/2020 – 12/2022"),
        ("bullet", "b"),
        ("note", blocks[-1].text),
    ]


def test_jobs_are_printed_newest_first_whatever_order_the_ai_cites_them():
    tailored = copy.deepcopy(TAILORED)
    tailored["sections"] = [{"title": "Experience", "bullets": [
        {"text": "b", "fact_id": "job-2-1"},
        {"text": "a", "fact_id": "job-1-1"},
    ]}]
    entries = [b.text for b in cv_layout.build(tailored, CV) if b.kind == "entry"]
    assert [e.split(" | ")[1] for e in entries] == ["01/2023 – Present", "06/2020 – 12/2022"]


def test_facts_about_the_person_are_not_printed_as_bullets():
    tailored = copy.deepcopy(TAILORED)
    tailored["sections"] = [{"bullets": [{"text": "about me", "fact_id": "about-1"}]}]
    blocks = cv_layout.build(tailored, CV)
    assert "about me" not in [b.text for b in blocks]
    assert [b.text for b in blocks if b.kind == "heading"] == ["Summary"]


@pytest.mark.parametrize("entry, expected", [
    ({"school": "PB", "degree": "BEng", "start": "2016-10", "end": "2020-06"}, "BEng — PB | 10/2016 – 06/2020"),
    ({"school": "PB", "start": "2016-10"}, "PB | 10/2016"),
    ({"school": "PB"}, "PB"),
])
def test_dates_are_printed_as_month_slash_year(entry, expected):
    assert cv_layout._heading("education", entry) == expected


def test_project_heading_shows_url_instead_of_dates():
    project = {"name": "job-scout-agent", "url": "https://github.com/x/job-scout-agent", "start": "2026-10"}
    assert cv_layout._heading("projects", project) == "job-scout-agent | https://github.com/x/job-scout-agent"
    assert cv_layout._heading("projects", {"name": "job-scout-agent"}) == "job-scout-agent"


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
    assert doc.paragraphs[9].style.name == "List Bullet"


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
    assert "01/2023 – Present" in text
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
