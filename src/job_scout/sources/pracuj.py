"""Parse Pracuj.pl job-alert emails into offers.

Layout of a real alert (tests/fixtures/pracuj_alert.eml): each offer has a title link
(a.anchor) and a company link (a.anchor.employer_color) to the same offer page, and the
location in span.workplace next to the company link. Alerts show no salary.
"""

from email.message import EmailMessage

from bs4 import BeautifulSoup

from job_scout.models import Offer

SENDER_DOMAIN = "pracuj.pl"
OFFER_URL_PART = ",oferta,"


def is_alert(msg: EmailMessage) -> bool:
    return SENDER_DOMAIN in msg.get("From", "").lower()


def parse_email(msg: EmailMessage) -> list[Offer]:
    html = msg.get_body(preferencelist=("html",))
    if html is None:
        return []
    soup = BeautifulSoup(html.get_content(), "html.parser")

    offers = []
    for company in soup.find_all("a", class_="employer_color", href=True):
        url = company["href"]
        title = next(
            (
                link
                for link in soup.find_all("a", href=url)
                if "employer_color" not in link.get("class", []) and link.get_text(strip=True)
            ),
            None,
        )
        if OFFER_URL_PART not in url or title is None:
            continue
        block = company.find_parent("div")
        workplace = block.find("span", class_="workplace") if block else None
        offers.append(
            Offer(
                source="pracuj",
                url=url,
                title=title.get_text(strip=True),
                company=company.get_text(strip=True),
                location=workplace.get_text(strip=True) if workplace else None,
            )
        )
    return offers
