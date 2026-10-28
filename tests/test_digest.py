from datetime import date

from job_scout.digest import render_digest
from job_scout.models import Offer

from conftest import FIXTURES

RULES = {
    "title": {"qa": 3, "junior": 2, "test automation": 3, "senior": -5},
    "location": {"gdańsk": 2, "zdalnie": 2},
}

OFFERS = [
    (1, Offer("nofluffjobs", "https://nofluffjobs.com/pl/job/a", "Junior QA Engineer",
              "Acme Software", "Gdańsk", "7 000 – 9 500 PLN")),
    (2, Offer("nofluffjobs", "https://nofluffjobs.com/pl/job/b", "Senior QA Engineer",
              "Big Corp", "Gdańsk")),
    (3, Offer("nofluffjobs", "https://nofluffjobs.com/pl/job/c", "Test Automation Engineer | Python",
              "Baltic Labs", "Zdalnie", "12 000 – 16 000 PLN")),
]


def test_digest_matches_expected_file():
    expected = (FIXTURES / "digest_expected.md").read_text(encoding="utf-8")
    assert render_digest(OFFERS, RULES, date(2026, 10, 28)) == expected


def test_single_offer_wording():
    text = render_digest(OFFERS[:1], RULES, date(2026, 10, 28))
    assert "1 new offer, best match first." in text


def test_equal_scores_keep_original_order():
    a = (8, Offer("x", "https://x.pl/1", "First", "A"))
    b = (9, Offer("x", "https://x.pl/2", "Second", "B"))
    text = render_digest([a, b], RULES, date(2026, 10, 28))
    assert text.index("| 8 | 0 | [First]") < text.index("| 9 | 0 | [Second]")
