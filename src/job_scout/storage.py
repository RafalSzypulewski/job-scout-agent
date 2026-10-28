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
)
"""


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute(SCHEMA)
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


def list_offers(conn: sqlite3.Connection) -> list[Offer]:
    rows = conn.execute(
        "SELECT source, url, title, company, location, salary"
        " FROM offers ORDER BY first_seen DESC, id DESC"
    )
    return [Offer(*row) for row in rows]
