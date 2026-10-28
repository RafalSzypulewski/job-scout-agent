import copy

import pytest

from job_scout import master_cv, tailored_cv
from job_scout.tailored_cv import TailoredCVError, verify

from conftest import FIXTURES
from test_master_cv import EXAMPLE

TAILORED = tailored_cv.load(FIXTURES / "tailored_example.json")
IDS = set(master_cv.check(master_cv.load(EXAMPLE)).ids)


def changed(**changes):
    result = copy.deepcopy(TAILORED)
    result.update(changes)
    return result


def with_bullet(bullet):
    result = copy.deepcopy(TAILORED)
    result["sections"][0]["bullets"].append(bullet)
    return result


def test_example_passes():
    assert verify(TAILORED, IDS) == []


def test_invented_fact_is_rejected():
    tailored = with_bullet({"text": "Led a team of 10 testers.", "fact_id": "job-1-9"})
    assert verify(tailored, IDS) == ["section #1 bullet #4: fact_id 'job-1-9' is not in the master CV"]


def test_bullet_without_fact_id_is_rejected():
    tailored = with_bullet({"text": "Expert in Kubernetes."})
    assert verify(tailored, IDS) == [
        "section #1 bullet #4: fact_id is missing; every line must come from a fact in the master CV"
    ]


@pytest.mark.parametrize("fact_id", ["", "   ", None, 7])
def test_empty_or_non_text_fact_id_is_rejected(fact_id):
    problems = verify(with_bullet({"text": "x", "fact_id": fact_id}), IDS)
    assert len(problems) == 1 and "section #1 bullet #4: fact_id" in problems[0]


def test_bullet_without_text():
    assert verify(with_bullet({"fact_id": "job-1-1"}), IDS) == ["section #1 bullet #4: text is missing"]


def test_bullet_that_is_not_an_object():
    assert verify(with_bullet("just text"), IDS) == ["section #1 bullet #4: should have text and fact_id"]


def test_summary_is_required():
    assert "summary is missing" in verify(changed(summary=" "), IDS)


def test_gaps_must_be_texts():
    assert "gaps should be a list of texts" in verify(changed(gaps="Kubernetes"), IDS)


def test_gaps_are_optional():
    tailored = copy.deepcopy(TAILORED)
    del tailored["gaps"]
    assert verify(tailored, IDS) == []


@pytest.mark.parametrize("sections", [None, [], "Experience"])
def test_sections_must_be_a_non_empty_list(sections):
    assert verify(changed(sections=sections), IDS) == ["sections should be a non-empty list"]


def test_section_problems():
    sections = [{"title": "", "bullets": [{"text": "x", "fact_id": "job-1-1"}]}, {"title": "Skills", "bullets": []}, "x"]
    assert verify(changed(sections=sections), IDS) == [
        "section #1: title is missing",
        "section #2: bullets should be a non-empty list",
        "section #3: should have a title and bullets",
    ]


def test_not_an_object():
    assert verify([], IDS) == ["expected a JSON object with summary, sections and gaps"]


def test_load_rejects_invalid_json(tmp_path):
    path = tmp_path / "t.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(TailoredCVError, match="not valid JSON"):
        tailored_cv.load(path)
