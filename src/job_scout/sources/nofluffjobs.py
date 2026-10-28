"""Parse No Fluff Jobs alert emails into offers.

The expected HTML layout is a stand-in until a real alert email is saved
as a fixture; see tests/fixtures/README.md.
"""

from email.message import EmailMessage

from bs4 import BeautifulSoup

from job_scout.models import Offer

SENDER_DOMAIN = "nofluffjobs.com"
JOB_URL_PART = "nofluffjobs.com/pl/job/"


def is_alert(msg: EmailMessage) -> bool:
    return SENDER_DOMAIN in msg.get("From", "").lower()


def parse_email(msg: EmailMessage) -> list[Offer]:
    html = msg.get_body(preferencelist=("html",))
    if html is None:
        return []
    soup = BeautifulSoup(html.get_content(), "html.parser")

    offers = []
    for link in soup.find_all("a", href=True):
        if JOB_URL_PART not in link["href"]:
            continue
        title = link.find(class_="title")
        company = link.find(class_="company")
        if title is None or company is None:
            continue
        offers.append(
            Offer(
                source="nofluffjobs",
                url=link["href"],
                title=title.get_text(strip=True),
                company=company.get_text(strip=True),
                location=_text_or_none(link.find(class_="location")),
                salary=_text_or_none(link.find(class_="salary")),
            )
        )
    return offers


def _text_or_none(tag) -> str | None:
    return tag.get_text(strip=True) if tag else None
