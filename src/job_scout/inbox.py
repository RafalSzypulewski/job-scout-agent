"""Read job-alert emails from an IMAP inbox."""

import imaplib
from datetime import date
from email import message_from_bytes, policy
from email.message import EmailMessage

GMAIL_IMAP_HOST = "imap.gmail.com"

# IMAP wants English month names; strftime("%b") would follow the system locale.
_MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def imap_date(day: date) -> str:
    return f"{day.day:02d}-{_MONTHS[day.month - 1]}-{day.year}"


def fetch_alerts(imap: imaplib.IMAP4, sender: str, since: date) -> list[EmailMessage]:
    """Emails in INBOX from `sender` received on or after `since`.

    Read and unread emails alike; BODY.PEEK leaves them unread.
    """
    imap.select("INBOX", readonly=True)
    _, data = imap.search(None, "FROM", f'"{sender}"', "SINCE", imap_date(since))
    messages = []
    for num in data[0].split():
        _, parts = imap.fetch(num, "(BODY.PEEK[])")
        messages.append(message_from_bytes(parts[0][1], policy=policy.default))
    return messages
