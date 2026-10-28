"""Track offers you save and apply to, with the date of every status change."""

import sqlite3
from dataclasses import dataclass
from datetime import date

STATUSES = ("saved", "applied", "interview", "offer", "rejected", "withdrawn")


class TrackerError(Exception):
    pass


@dataclass(frozen=True)
class Application:
    id: int
    title: str
    company: str
    url: str | None
    history: tuple[tuple[str, str], ...]  # (status, YYYY-MM-DD), oldest first


def add_from_offer(conn: sqlite3.Connection, offer_id: int, today: date) -> int:
    row = conn.execute("SELECT title, company, url FROM offers WHERE id = ?", (offer_id,)).fetchone()
    if row is None:
        raise TrackerError(f"There is no offer #{offer_id}; see `scout list`.")
    if conn.execute("SELECT 1 FROM applications WHERE offer_id = ?", (offer_id,)).fetchone():
        raise TrackerError(f"Offer #{offer_id} is already tracked; see `scout track list`.")
    return _add(conn, offer_id, *row, today)


def add_manual(conn: sqlite3.Connection, title: str, company: str, url: str | None, today: date) -> int:
    return _add(conn, None, title, company, url, today)


def set_status(conn: sqlite3.Connection, application_id: int, status: str, today: date) -> None:
    if status not in STATUSES:
        raise TrackerError(f"Unknown status '{status}'; use one of: {', '.join(STATUSES)}.")
    if not conn.execute("SELECT 1 FROM applications WHERE id = ?", (application_id,)).fetchone():
        raise TrackerError(f"There is no tracked application #{application_id}; see `scout track list`.")
    with conn:
        _add_event(conn, application_id, status, today)


def list_applications(conn: sqlite3.Connection) -> list[Application]:
    events: dict[int, list[tuple[str, str]]] = {}
    for app_id, status, day in conn.execute(
        "SELECT application_id, status, happened_on FROM application_events ORDER BY id"
    ):
        events.setdefault(app_id, []).append((status, day))
    return [
        Application(app_id, title, company, url, tuple(events.get(app_id, [])))
        for app_id, title, company, url in conn.execute(
            "SELECT id, title, company, url FROM applications ORDER BY id"
        )
    ]


def _add(conn, offer_id, title, company, url, today: date) -> int:
    with conn:
        cursor = conn.execute(
            "INSERT INTO applications (offer_id, title, company, url) VALUES (?, ?, ?, ?)",
            (offer_id, title, company, url),
        )
        _add_event(conn, cursor.lastrowid, "saved", today)
    return cursor.lastrowid


def _add_event(conn, application_id: int, status: str, today: date) -> None:
    conn.execute(
        "INSERT INTO application_events (application_id, status, happened_on) VALUES (?, ?, ?)",
        (application_id, status, today.isoformat()),
    )
