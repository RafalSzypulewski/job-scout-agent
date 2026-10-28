import copy
import datetime
from pathlib import Path

import pytest

from job_scout.master_cv import CVError, check, load

EXAMPLE = Path(__file__).parent.parent / "master_cv.example.yaml"

GOOD_CV = {
    "person": {"name": "Anna Nowak", "email": "anna@example.org"},
    "about": [{"id": "about-1", "text": "Four years of testing web shops."}],
    "experience": [
        {
            "id": "job-1",
            "title": "QA Engineer",
            "company": "Shopco",
            "start": "2022-03",
            "end": "present",
            "facts": [{"id": "job-1-1", "text": "Automated 80 regression tests in Playwright."}],
        }
    ],
    "projects": [{"id": "proj-1", "name": "job-scout-agent", "facts": []}],
    "education": [{"id": "edu-1", "school": "Gdańsk University of Technology", "start": "2016-10", "end": "2020-06"}],
    "courses": [{"id": "course-1", "name": "ISTQB Foundation", "date": "2024-05"}],
    "skills": [{"id": "skill-playwright", "name": "Playwright", "level": "working", "evidence": ["job-1-1"]}],
    "languages": [{"id": "lang-en", "language": "English", "level": "B2"}],
}


def cv(**changes):
    """GOOD_CV with top-level sections replaced."""
    result = copy.deepcopy(GOOD_CV)
    result.update(changes)
    return result


def job(**changes):
    entry = copy.deepcopy(GOOD_CV["experience"][0])
    entry.update(changes)
    return entry


def test_good_cv_has_no_problems():
    report = check(GOOD_CV)
    assert report.errors == []
    assert report.warnings == []
    assert len(report.ids) == 8


def test_example_template_has_only_placeholder_warnings():
    report = check(load(EXAMPLE))
    assert report.errors == []
    assert "person: name still has placeholder text from the template" in report.warnings
    assert all("placeholder" in w for w in report.warnings)


def test_missing_name():
    assert "person: name is missing" in check(cv(person={"email": "a@b.pl"})).errors


@pytest.mark.parametrize("id_", ["Job-1", "job_1", "job 1", "-job"])
def test_badly_formed_id(id_):
    errors = check(cv(about=[{"id": id_, "text": "x"}])).errors
    assert f"about #1: id '{id_}' should use only lowercase letters, digits and dashes" in errors


def test_missing_id():
    assert "about #1: id is missing" in check(cv(about=[{"text": "x"}])).errors


def test_duplicate_id_names_first_use():
    errors = check(cv(about=[{"id": "job-1-1", "text": "x"}])).errors
    assert "experience #1 fact #1: id 'job-1-1' is already used by about #1" in errors


def test_fact_without_text():
    errors = check(cv(experience=[job(facts=[{"id": "job-1-1"}])])).errors
    assert "experience #1 fact #1: text is missing" in errors


def test_missing_required_field():
    errors = check(cv(experience=[job(company="")])).errors
    assert "experience #1: company is missing" in errors


def test_section_that_is_not_a_list():
    errors = check(cv(skills={"id": "skill-1"})).errors
    assert "skills: should be a list of entries, each starting with '- '" in errors


def test_entry_that_is_not_a_mapping():
    assert "interests #1: should have fields such as 'id:'" in check(cv(interests=["football"])).errors


def test_evidence_pointing_nowhere():
    skills = [{"id": "skill-1", "name": "SQL", "level": "basic", "evidence": ["job-9-9"]}]
    assert "skills #1: evidence 'job-9-9' is not an id in this file" in check(cv(skills=skills)).errors


@pytest.mark.parametrize("value", ["2024-3", "2024-13", "03-2024", 2024, datetime.date(2024, 3, 15)])
def test_bad_date(value):
    errors = check(cv(experience=[job(start=value)])).errors
    assert f"experience #1: start '{value}' should be YYYY-MM, e.g. 2024-03" in errors


def test_present_is_only_allowed_as_end():
    errors = check(cv(experience=[job(start="present")])).errors
    assert "experience #1: start 'present' should be YYYY-MM, e.g. 2024-03" in errors


def test_start_after_end():
    errors = check(cv(experience=[job(start="2024-05", end="2023-01")])).errors
    assert "experience #1: start 2024-05 is after end 2023-01" in errors


def test_bad_skill_level():
    skills = [{"id": "skill-1", "name": "SQL", "level": "expert"}]
    assert "skills #1: level 'expert' should be one of: basic, working, strong" in check(cv(skills=skills)).errors


def test_bad_language_level():
    languages = [{"id": "lang-1", "language": "German", "level": "fluent"}]
    errors = check(cv(languages=languages)).errors
    assert "languages #1: level 'fluent' should be native or one of C2, C1, B2, B1, A2, A1" in errors


def test_missing_level_is_reported_once():
    errors = check(cv(skills=[{"id": "skill-1", "name": "SQL"}])).errors
    assert errors == ["skills #1: level is missing"]


def test_placeholder_dots():
    report = check(cv(interests=[{"id": "interest-1", "text": "..."}]))
    assert report.warnings == ["interests #1: text still has placeholder text from the template"]


def test_dots_inside_real_text_are_fine():
    report = check(cv(interests=[{"id": "interest-1", "text": "Running, chess, ..."}]))
    assert report.warnings == []


def test_load_rejects_invalid_yaml(tmp_path):
    path = tmp_path / "cv.yaml"
    path.write_text("person:\n  name: [unclosed\n", encoding="utf-8")
    with pytest.raises(CVError, match="not valid YAML"):
        load(path)


def test_load_rejects_duplicate_keys(tmp_path):
    path = tmp_path / "cv.yaml"
    path.write_text("person:\n  name: A\nperson:\n  name: B\n", encoding="utf-8")
    with pytest.raises(CVError):
        load(path)


def test_load_rejects_non_mapping(tmp_path):
    path = tmp_path / "cv.yaml"
    path.write_text("- just a list\n", encoding="utf-8")
    with pytest.raises(CVError, match="top level"):
        load(path)


def test_load_reads_dates_as_text(tmp_path):
    path = tmp_path / "cv.yaml"
    path.write_text("person:\n  name: A\nexperience:\n  - start: 2024-03\n", encoding="utf-8")
    assert load(path)["experience"][0]["start"] == "2024-03"


def test_warning_locations_match_error_style():
    report = check(cv(
        person={"name": "Anna", "links": [{"label": "GitHub", "url": "https://github.com/your-login"}]},
        experience=[job(facts=[{"id": "job-1-1", "text": "..."}])],
        interests=["..."],
    ))
    assert report.warnings == [
        "person links #1: url still has placeholder text from the template",
        "experience #1 fact #1: text still has placeholder text from the template",
        "interests: still has placeholder text from the template",
    ]


def test_consent_clause_must_be_one_text():
    old_format = {"pl": "Wyrażam zgodę ...", "en": "I hereby consent ..."}
    assert "consent_clause: should be a single English text (CVs are English only)" in check(
        cv(consent_clause=old_format)
    ).errors
    assert check(cv(consent_clause="I hereby consent ...")).errors == []
