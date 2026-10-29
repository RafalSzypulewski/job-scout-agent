"""Parse No Fluff Jobs alert emails into offers.

Layout of a real alert (tests/fixtures/nofluffjobs_alert.eml): each offer is a link
through a click-tracking redirect, holding the title (h1.posting-content__title), the
salary (span.salary-label) and two unlabelled spans: company, then location.
"""

import base64
import binascii
from email.message import EmailMessage
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from job_scout.models import Offer

SENDER_DOMAIN = "nofluffjobs.com"
JOB_URL_PART = "nofluffjobs.com/pl/job/"
TRACKING_HOST = "mail-link.nofluffjobs.com"
HIDDEN_SALARY = "Check Salary Match"


def is_alert(msg: EmailMessage) -> bool:
    return SENDER_DOMAIN in msg.get("From", "").lower()


def parse_email(msg: EmailMessage) -> list[Offer]:
    html = msg.get_body(preferencelist=("html",))
    if html is None:
        return []
    soup = BeautifulSoup(html.get_content(), "html.parser")

    offers = []
    for link in soup.find_all("a", href=True):
        url = target_url(link["href"])
        title = link.find(class_="posting-content__title")
        details = [span.get_text(strip=True) for span in link.find_all("span") if not span.get("class")]
        if JOB_URL_PART not in url or title is None or not details:
            continue
        salary = link.find(class_="salary-label")
        offers.append(
            Offer(
                source="nofluffjobs",
                url=url,
                title=title.get_text(strip=True),
                company=details[0],
                location=_location(details[1]) if len(details) > 1 else None,
                salary=_salary(salary.get_text(strip=True)) if salary else None,
            )
        )
    return offers


def target_url(href: str) -> str:
    """The real address behind a click-tracking link; other links are returned as they are.

    Tracking links look like https://mail-link.nofluffjobs.com/click/<id>/<base64 url>/<sig>.
    """
    parts = urlsplit(href)
    segments = parts.path.strip("/").split("/")
    if parts.netloc != TRACKING_HOST or len(segments) < 3 or segments[0] != "click":
        return href
    encoded = segments[2]
    try:
        return base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError):
        return href


def _location(text: str) -> str:
    """'in Gdynia, Warsaw and also remotely' -> 'Gdynia, Warsaw and also remotely'."""
    return text.removeprefix("in ")


def _salary(text: str) -> str | None:
    return None if text == HIDDEN_SALARY else text
