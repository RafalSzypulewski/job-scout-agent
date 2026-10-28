import sqlite3
from pathlib import Path

from job_scout.dedup import dedup_key, normalize_url
from job_scout.models import Offer

SCHEMA = """
CREATE TABLE IF NOT EXISTS offers (
    id INTEGER PRIMARY KEY,
    url TEXT NOT NULL UNIQUE,
    dedup_key TEXT NOT NULL UNIQUE,
    source TEXT NOT NULL,
    title TEXT NOT NULL,
    company TEXT NOT NULL,
    location TEXT,
    salary TEXT,
    first_seen TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS digests (
    id INTEGER PRIMARY KEY,
    last_offer_id INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY,
    offer_id INTEGER UNIQUE REFERENCES offers(id),
    title TEXT NOT NULL,
    company TEXT NOT NULL,
    url TEXT
);
CREATE TABLE IF NOT EXISTS application_events (
    id INTEGER PRIMARY KEY,
    application_id INTEGER NOT NULL REFERENCES applications(id),
    status TEXT NOT NULL,
    happened_on TEXT NOT NULL
);
"""


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    return conn


def save_offers(conn: sqlite3.Connection, offers: list[Offer]) -> int:
    """Insert offers, skipping duplicates. Returns how many were new."""
    before = conn.total_changes
    with conn:
        conn.executemany(
            "INSERT OR IGNORE INTO offers"
            " (url, dedup_key, source, title, company, location, salary)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (normalize_url(o.url), dedup_key(o), o.source, o.title,
                 o.company, o.location, o.salary)
                for o in offers
            ],
        )
    return conn.total_changes - before


def list_offers(conn: sqlite3.Connection) -> list[tuple[int, Offer]]:
    """(offer id, offer) pairs, newest first."""
    rows = conn.execute(
        "SELECT id, source, url, title, company, location, salary"
        " FROM offers ORDER BY first_seen DESC, id DESC"
    )
    return [(row[0], Offer(*row[1:])) for row in rows]


def undigested_offers(conn: sqlite3.Connection) -> tuple[list[tuple[int, Offer]], int]:
    """(offer id, offer) pairs saved since the last digest, oldest first, and the newest offer id."""
    last = conn.execute("SELECT COALESCE(MAX(last_offer_id), 0) FROM digests").fetchone()[0]
    rows = conn.execute(
        "SELECT id, source, url, title, company, location, salary"
        " FROM offers WHERE id > ? ORDER BY id",
        (last,),
    ).fetchall()
    newest = rows[-1][0] if rows else last
    return [(row[0], Offer(*row[1:])) for row in rows], newest


def mark_digested(conn: sqlite3.Connection, last_offer_id: int) -> None:
    with conn:
        conn.execute("INSERT INTO digests (last_offer_id) VALUES (?)", (last_offer_id,))
