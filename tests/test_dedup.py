import pytest

from job_scout.dedup import dedup_key, normalize_url
from job_scout.models import Offer


@pytest.mark.parametrize(
    "url",
    [
        "https://nofluffjobs.com/pl/job/qa-acme",
        "https://nofluffjobs.com/pl/job/qa-acme/",
        "https://nofluffjobs.com/pl/job/qa-acme?utm_source=alert",
        "https://NoFluffJobs.com/pl/job/qa-acme#apply",
        "  https://nofluffjobs.com/pl/job/qa-acme  ",
    ],
)
def test_normalize_url_variants_match(url):
    assert normalize_url(url) == "https://nofluffjobs.com/pl/job/qa-acme"


def test_normalize_url_keeps_path_case():
    assert normalize_url("https://x.pl/Job/ABC") == "https://x.pl/Job/ABC"


def test_dedup_key_ignores_case_and_spacing():
    a = Offer("nofluffjobs", "u1", "Junior QA  Engineer", "Acme", "Gdańsk")
    b = Offer("justjoin", "u2", "junior qa engineer", " ACME ", "GDAŃSK")
    assert dedup_key(a) == dedup_key(b)


def test_dedup_key_differs_by_city():
    a = Offer("nofluffjobs", "u1", "QA", "Acme", "Gdańsk")
    b = Offer("nofluffjobs", "u2", "QA", "Acme", "Gdynia")
    assert dedup_key(a) != dedup_key(b)


def test_dedup_key_handles_missing_location():
    assert dedup_key(Offer("x", "u", "QA", "Acme")) == "acme|qa|"
