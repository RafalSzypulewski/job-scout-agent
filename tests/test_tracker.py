from datetime import date

import pytest

from job_scout import storage, tracker
from job_scout.models import Offer
from job_scout.tracker import Application, TrackerError

DAY1 = date(2026, 11, 2)
DAY2 = date(2026, 11, 5)

ACME = Offer("nofluffjobs", "https://nofluffjobs.com/pl/job/qa-acme", "QA Engineer", "Acme", "Gdańsk")


@pytest.fixture
def conn(tmp_path):
    conn = storage.connect(tmp_path / "offers.db")
    storage.save_offers(conn, [ACME])  # offer #1
    yield conn
    conn.close()


def test_add_from_offer_copies_offer_and_starts_as_saved(conn):
    app_id = tracker.add_from_offer(conn, 1, DAY1)
    assert tracker.list_applications(conn) == [
        Application(app_id, "QA Engineer", "Acme", ACME.url, (("saved", "2026-11-02"),))
    ]


def test_add_unknown_offer(conn):
    with pytest.raises(TrackerError, match="There is no offer #99"):
        tracker.add_from_offer(conn, 99, DAY1)


def test_same_offer_cannot_be_tracked_twice(conn):
    tracker.add_from_offer(conn, 1, DAY1)
    with pytest.raises(TrackerError, match="already tracked"):
        tracker.add_from_offer(conn, 1, DAY2)
    assert len(tracker.list_applications(conn)) == 1


def test_add_manual(conn):
    app_id = tracker.add_manual(conn, "Tester", "Local Shop", None, DAY1)
    assert tracker.list_applications(conn) == [
        Application(app_id, "Tester", "Local Shop", None, (("saved", "2026-11-02"),))
    ]


def test_status_changes_are_kept_in_order_with_dates(conn):
    app_id = tracker.add_from_offer(conn, 1, DAY1)
    tracker.set_status(conn, app_id, "applied", DAY1)
    tracker.set_status(conn, app_id, "interview", DAY2)
    assert tracker.list_applications(conn)[0].history == (
        ("saved", "2026-11-02"),
        ("applied", "2026-11-02"),
        ("interview", "2026-11-05"),
    )


def test_unknown_status(conn):
    app_id = tracker.add_from_offer(conn, 1, DAY1)
    with pytest.raises(TrackerError, match="Unknown status 'hired'; use one of: saved, applied"):
        tracker.set_status(conn, app_id, "hired", DAY2)


def test_status_for_unknown_application(conn):
    with pytest.raises(TrackerError, match="no tracked application #7"):
        tracker.set_status(conn, 7, "applied", DAY1)


def test_histories_stay_with_their_application(conn):
    first = tracker.add_from_offer(conn, 1, DAY1)
    second = tracker.add_manual(conn, "Tester", "Local Shop", "https://shop.pl/jobs/1", DAY1)
    tracker.set_status(conn, second, "rejected", DAY2)
    apps = tracker.list_applications(conn)
    assert [a.id for a in apps] == [first, second]
    assert apps[0].history == (("saved", "2026-11-02"),)
    assert apps[1].history == (("saved", "2026-11-02"), ("rejected", "2026-11-05"))


def test_tracker_does_not_affect_digest(conn):
    tracker.add_manual(conn, "Tester", "Local Shop", None, DAY1)
    offers, _ = storage.undigested_offers(conn)
    assert offers == [(1, ACME)]
