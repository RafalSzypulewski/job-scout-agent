from pathlib import Path

import pytest

from job_scout.models import Offer
from job_scout.scoring import load_rules, score

RULES = {
    "title": {"qa": 3, "junior": 2, "test automation": 3, "lead": -5, "staż": 2},
    "location": {"gdańsk": 2, "zdalnie": 2},
}


def offer(title, location=None):
    return Offer("nofluffjobs", "https://x.pl/job", title, "Acme", location)


@pytest.mark.parametrize(
    "title, location, expected",
    [
        ("Junior QA Engineer", "Gdańsk", 7),
        ("junior qa engineer", "GDAŃSK", 7),  # letter case ignored
        ("Test Automation Engineer", "Zdalnie", 5),  # multi-word keyword
        ("QA Lead", None, -2),  # negative points
        ("Staż: Tester", None, 2),  # Polish letters
        ("Office Manager", "Warszawa", 0),  # nothing matches
    ],
)
def test_score(title, location, expected):
    assert score(offer(title, location), RULES) == expected


def test_keywords_match_whole_words_only():
    # "lead" must not match "Leading", "qa" must not match "Aqua".
    assert score(offer("Leading Aqua Developer"), RULES) == 0


def test_keyword_counts_once():
    assert score(offer("QA Engineer / QA Tester"), RULES) == 3


def test_missing_section_scores_zero():
    assert score(offer("QA Engineer", "Gdańsk"), {"title": {"qa": 3}}) == 3


def test_project_rules_file_is_valid():
    # Checks the shape only: the point values are personal and change often.
    rules = load_rules(Path(__file__).parent.parent / "scoring.toml")
    assert set(rules) == {"title", "location"}
    for section in rules.values():
        assert section
        assert all(isinstance(points, int) for points in section.values())
