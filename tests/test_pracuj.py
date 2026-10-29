"""Contract tests for Pracuj.pl alerts, run against a real alert (personal data removed).

If Pracuj.pl changes its email layout, these fail first.
"""

from email.message import EmailMessage

from job_scout.models import Offer
from job_scout.sources import nofluffjobs, pracuj, source_for

OFFER_URL = (
    "https://www.pracuj.pl/praca/senior-test-automation-engineer-k-m-gdansk,oferta,1005186037"
    "?sendid=00000000-0000-0000-0000-000000000000&send_date=2026-10-29"
    "&utm_source=ja&utm_medium=email&utm_campaign=prog_ja_top_testb"
)


def test_recognises_pracuj_sender(pracuj_alert):
    assert pracuj.is_alert(pracuj_alert)


def test_rejects_other_sender(nfj_alert):
    assert not pracuj.is_alert(nfj_alert)


def test_parses_the_offer(pracuj_alert):
    # The alert also links to the offer through its logo, and to the search, a survey,
    # app stores, social media and account settings: none of these is an offer.
    assert pracuj.parse_email(pracuj_alert) == [
        Offer(
            source="pracuj",
            url=OFFER_URL,
            title="Senior Test Automation Engineer (K/M)",
            company="ALIOR BANK",
            location="Gdańsk",
            salary=None,
        )
    ]


def test_plain_text_only_email_gives_no_offers():
    msg = EmailMessage()
    msg["From"] = "jobalert@wysylka.pracuj.pl"
    msg.set_content("no html here")
    assert pracuj.parse_email(msg) == []


def test_each_alert_goes_to_its_own_job_board(nfj_alert, pracuj_alert):
    assert source_for(nfj_alert) is nofluffjobs
    assert source_for(pracuj_alert) is pracuj
    other = EmailMessage()
    other["From"] = "alerts@justjoin.it"
    assert source_for(other) is None


def test_company_link_that_is_not_an_offer_is_ignored():
    msg = EmailMessage()
    msg["From"] = "jobalert@wysylka.pracuj.pl"
    msg.set_content(
        '<div><a class="anchor" href="https://www.pracuj.pl/pracodawcy/acme">Acme profile</a>'
        '<a class="anchor employer_color" href="https://www.pracuj.pl/pracodawcy/acme">ACME</a></div>',
        subtype="html",
    )
    assert pracuj.parse_email(msg) == []
