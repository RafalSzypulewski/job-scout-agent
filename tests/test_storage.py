from contextlib import closing

import pytest

from job_scout import storage
from job_scout.models import Offer

ACME = Offer("nofluffjobs", "https://nofluffjobs.com/pl/job/qa-acme", "QA", "Acme", "Gdańsk")


@pytest.fixture
def conn(tmp_path):
    conn = storage.connect(tmp_path / "offers.db")
    yield conn
    conn.close()


def test_new_offer_is_saved(conn):
    assert storage.save_offers(conn, [ACME]) == 1
    assert storage.list_offers(conn) == [
        (1, Offer("nofluffjobs", "https://nofluffjobs.com/pl/job/qa-acme", "QA", "Acme", "Gdańsk"))
    ]


def test_same_offer_twice_is_saved_once(conn):
    storage.save_offers(conn, [ACME])
    assert storage.save_offers(conn, [ACME]) == 0
    assert len(storage.list_offers(conn)) == 1


def test_same_url_with_tracking_params_is_duplicate(conn):
    storage.save_offers(conn, [ACME])
    tracked = Offer("nofluffjobs", ACME.url + "?utm_source=alert", "QA", "Acme", "Gdańsk")
    assert storage.save_offers(conn, [tracked]) == 0


def test_same_job_on_another_board_is_duplicate(conn):
    storage.save_offers(conn, [ACME])
    elsewhere = Offer("justjoin", "https://justjoin.it/offers/acme-qa", "qa", "ACME", "gdańsk")
    assert storage.save_offers(conn, [elsewhere]) == 0


def test_same_job_in_another_city_is_new(conn):
    storage.save_offers(conn, [ACME])
    gdynia = Offer("nofluffjobs", "https://nofluffjobs.com/pl/job/qa-acme-gdynia", "QA", "Acme", "Gdynia")
    assert storage.save_offers(conn, [gdynia]) == 1


def test_duplicates_within_one_batch(conn):
    assert storage.save_offers(conn, [ACME, ACME]) == 1


GDYNIA = Offer("nofluffjobs", "https://nofluffjobs.com/pl/job/qa-gdynia", "QA", "Acme", "Gdynia")


def test_all_offers_are_undigested_at_first(conn):
    storage.save_offers(conn, [ACME, GDYNIA])
    offers, newest = storage.undigested_offers(conn)
    assert offers == [(1, ACME), (2, GDYNIA)]
    assert newest == 2


def test_digested_offers_are_not_returned_again(conn):
    storage.save_offers(conn, [ACME])
    _, newest = storage.undigested_offers(conn)
    storage.mark_digested(conn, newest)
    assert storage.undigested_offers(conn) == ([], newest)


def test_only_offers_after_last_digest_are_returned(conn):
    storage.save_offers(conn, [ACME])
    storage.mark_digested(conn, storage.undigested_offers(conn)[1])
    storage.save_offers(conn, [GDYNIA])
    assert storage.undigested_offers(conn)[0] == [(2, GDYNIA)]


def test_data_survives_reconnect(tmp_path):
    db = tmp_path / "offers.db"
    with closing(storage.connect(db)) as first:
        storage.save_offers(first, [ACME])
    with closing(storage.connect(db)) as second:
        assert len(storage.list_offers(second)) == 1
