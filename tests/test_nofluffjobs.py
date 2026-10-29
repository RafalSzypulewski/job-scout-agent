"""Contract tests for No Fluff Jobs alerts, run against a real alert (personal data removed).

If No Fluff Jobs changes its email layout, these fail first.
"""

import base64
from email.message import EmailMessage

import pytest

from job_scout.models import Offer
from job_scout.sources import nofluffjobs
from job_scout.sources.nofluffjobs import target_url

UTM = "?criteria=&utm_source=email&utm_medium=system&utm_campaign=subscription-alert&utm_content=job-offer"


def tracking_link(url: str) -> str:
    encoded = base64.urlsafe_b64encode(url.encode()).decode().rstrip("=")
    return f"https://mail-link.nofluffjobs.com/click/000000/{encoded}/000000B1c2ed5b1"


def test_recognises_nofluffjobs_sender(nfj_alert):
    assert nofluffjobs.is_alert(nfj_alert)


def test_rejects_other_sender():
    msg = EmailMessage()
    msg["From"] = "Pracuj.pl <alerts@pracuj.pl>"
    assert not nofluffjobs.is_alert(msg)


def test_finds_every_offer_and_nothing_else(nfj_alert):
    # The alert also links to a company banner, a search button and footer pages.
    offers = nofluffjobs.parse_email(nfj_alert)
    assert [o.title for o in offers] == [
        "Test Automation Engineer (Kotlin, Appium) [M/F]",
        "Python QA Automation",
        "QA Engineer",
        "Smart Signal Testing Specialist",
        "Test Automation Engineer (Tricentis Tosca/SAP)",
    ]


def test_parses_offer_fields(nfj_alert):
    assert nofluffjobs.parse_email(nfj_alert)[0] == Offer(
        source="nofluffjobs",
        url="https://nofluffjobs.com/pl/job/test-automation-engineer-kotlin-appium-m-f-arche-solutions-remote" + UTM,
        title="Test Automation Engineer (Kotlin, Appium) [M/F]",
        company="Arche Solutions Sp. z o.o.",
        location="available remotely",
        salary="18 480 - 21 000 PLN",
    )


def test_location_loses_leading_in(nfj_alert):
    square_one = nofluffjobs.parse_email(nfj_alert)[2]
    assert square_one.location == "Gdynia, Warsaw, Cracow, Poznan, Wrocław and also remotely"


def test_hidden_salary_is_none(nfj_alert):
    capgemini = nofluffjobs.parse_email(nfj_alert)[3]
    assert capgemini.company == "Capgemini Polska Sp. z o.o."
    assert capgemini.salary is None


def test_plain_text_only_email_gives_no_offers():
    msg = EmailMessage()
    msg["From"] = "notifications@nofluffjobs.com"
    msg.set_content("no html here")
    assert nofluffjobs.parse_email(msg) == []


def test_tracking_link_is_decoded():
    url = "https://nofluffjobs.com/pl/job/qa-engineer-gdansk?utm_source=email"
    assert target_url(tracking_link(url)) == url


@pytest.mark.parametrize(
    "href",
    [
        "https://nofluffjobs.com/pl/job/qa-engineer-gdansk",  # not a tracking link
        "https://mail-link.nofluffjobs.com/view/000000/978bae64",  # "view in browser"
        "https://mail-link.nofluffjobs.com/click/000000",  # no encoded part
        "https://mail-link.nofluffjobs.com/click/000000/%%%not-base64/sig",
        "https://mail-link.nofluffjobs.com/click/000000/_w/sig",  # decodes to bytes that are not text
    ],
)
def test_other_links_are_left_as_they_are(href):
    assert target_url(href) == href
