from datetime import date

import pytest

from job_scout.inbox import fetch_alerts, imap_date

from conftest import NFJ_ALERT, PRACUJ_ALERT, FakeIMAP


@pytest.mark.parametrize(
    "day, expected",
    [
        (date(2026, 10, 1), "01-Oct-2026"),
        (date(2026, 1, 31), "31-Jan-2026"),
        (date(2026, 12, 9), "09-Dec-2026"),
    ],
)
def test_imap_date(day, expected):
    assert imap_date(day) == expected


def test_searches_by_sender_and_date():
    imap = FakeIMAP([])
    fetch_alerts(imap, "nofluffjobs.com", date(2026, 10, 21))
    assert imap.searches == [("FROM", '"nofluffjobs.com"', "SINCE", "21-Oct-2026")]


def test_inbox_is_opened_read_only():
    imap = FakeIMAP([NFJ_ALERT.read_bytes()])
    fetch_alerts(imap, "nofluffjobs.com", date(2026, 10, 21))
    assert imap.selected == ("INBOX", True)
    assert imap.fetches == ["(BODY.PEEK[])"]  # PEEK keeps emails unread


def test_returns_parsed_emails():
    imap = FakeIMAP([NFJ_ALERT.read_bytes(), NFJ_ALERT.read_bytes()])
    messages = fetch_alerts(imap, "nofluffjobs.com", date(2026, 10, 21))
    assert len(messages) == 2
    assert messages[0]["Subject"].startswith("Nowe oferty pracy, 5 dopasowane do Twoich kryteriów")


def test_no_matching_emails():
    assert fetch_alerts(FakeIMAP([]), "nofluffjobs.com", date(2026, 10, 21)) == []


def test_only_emails_from_the_sender_are_returned():
    imap = FakeIMAP([NFJ_ALERT.read_bytes(), PRACUJ_ALERT.read_bytes()])
    messages = fetch_alerts(imap, "pracuj.pl", date(2026, 10, 21))
    assert [m["From"] for m in messages] == ['"Wyszukiwane w Pracuj.pl" <jobalert@wysylka.pracuj.pl>']
