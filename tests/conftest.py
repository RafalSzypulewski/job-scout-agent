import imaplib
from email import message_from_binary_file, policy
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"
NFJ_ALERT = FIXTURES / "nofluffjobs_alert_STANDIN.eml"


@pytest.fixture
def nfj_alert():
    with NFJ_ALERT.open("rb") as f:
        return message_from_binary_file(f, policy=policy.default)


class FakeIMAP:
    """Stands in for imaplib.IMAP4_SSL; the "server" holds raw emails.

    The search criteria are recorded, not applied: every email matches.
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
        return "OK", [" ".join(str(i + 1) for i in range(len(self.emails))).encode()]

    def fetch(self, num, parts):
        self.fetches.append(parts)
        raw = self.emails[int(num) - 1]
        return "OK", [(num + b" (BODY[] {%d}" % len(raw), raw), b")"]
