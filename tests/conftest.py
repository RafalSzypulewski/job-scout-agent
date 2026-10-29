import imaplib
import smtplib
from email import message_from_binary_file, message_from_bytes, policy
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

FIXTURES = Path(__file__).parent / "fixtures"
NFJ_ALERT = FIXTURES / "nofluffjobs_alert.eml"
PRACUJ_ALERT = FIXTURES / "pracuj_alert.eml"


@pytest.fixture
def nfj_alert():
    with NFJ_ALERT.open("rb") as f:
        return message_from_binary_file(f, policy=policy.default)


@pytest.fixture
def pracuj_alert():
    with PRACUJ_ALERT.open("rb") as f:
        return message_from_binary_file(f, policy=policy.default)


def alert_with_first_offers(count: int) -> bytes:
    """The real alert email, keeping only its first `count` offer rows."""
    with NFJ_ALERT.open("rb") as f:
        msg = message_from_binary_file(f, policy=policy.default)
    body = msg.get_body(preferencelist=("html",))
    soup = BeautifulSoup(body.get_content(), "html.parser")
    for row in soup.find_all("tr", class_="postings-table__item")[count:]:
        row.decompose()
    body.set_content(str(soup), subtype="html", cte="quoted-printable")
    return msg.as_bytes()


class FakeIMAP:
    """Stands in for imaplib.IMAP4_SSL; the "server" holds raw emails.

    Search criteria are recorded; FROM is applied like Gmail does (the sender
    contains the text), SINCE is not: every email counts as recent.
    """

    PASSWORD = "app-password"

    def __init__(self, emails: list[bytes]):
        self.emails = emails
        self.selected = None
        self.searches = []
        self.fetches = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def login(self, user, password):
        if password != self.PASSWORD:
            raise imaplib.IMAP4.error("[AUTHENTICATIONFAILED] Invalid credentials")

    def select(self, mailbox="INBOX", readonly=False):
        self.selected = (mailbox, readonly)
        return "OK", [str(len(self.emails)).encode()]

    def search(self, charset, *criteria):
        self.searches.append(criteria)
        sender = criteria[criteria.index("FROM") + 1].strip('"').lower() if "FROM" in criteria else ""
        matching = [
            str(i + 1)
            for i, raw in enumerate(self.emails)
            if sender in message_from_bytes(raw, policy=policy.default).get("From", "").lower()
        ]
        return "OK", [" ".join(matching).encode()]

    def fetch(self, num, parts):
        self.fetches.append(parts)
        raw = self.emails[int(num) - 1]
        return "OK", [(num + b" (BODY[] {%d}" % len(raw), raw), b")"]


class FakeSMTP:
    """Stands in for smtplib.SMTP_SSL; records sent messages instead of sending."""

    PASSWORD = FakeIMAP.PASSWORD

    def __init__(self):
        self.sent = []

    def __call__(self, host, port):
        self.address = (host, port)
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def login(self, user, password):
        if password != self.PASSWORD:
            raise smtplib.SMTPAuthenticationError(535, b"Username and Password not accepted")

    def send_message(self, msg):
        self.sent.append(msg)
