from email.message import EmailMessage

from job_scout.models import Offer
from job_scout.sources import nofluffjobs


def test_recognises_nofluffjobs_sender(nfj_alert):
    assert nofluffjobs.is_alert(nfj_alert)


def test_rejects_other_sender():
    msg = EmailMessage()
    msg["From"] = "Pracuj.pl <alerts@pracuj.pl>"
    assert not nofluffjobs.is_alert(msg)


def test_parses_every_offer_link(nfj_alert):
    offers = nofluffjobs.parse_email(nfj_alert)
    # 4 job links; the alert-settings link is not an offer.
    # The repeated Acme link is kept here: de-duplication happens in storage.
    assert len(offers) == 4


def test_parses_offer_fields(nfj_alert):
    first = nofluffjobs.parse_email(nfj_alert)[0]
    assert first == Offer(
        source="nofluffjobs",
        url="https://nofluffjobs.com/pl/job/junior-qa-engineer-acme-gdansk"
        "?utm_source=alert&utm_medium=email",
        title="Junior QA Engineer",
        company="Acme Software",
        location="Gdańsk",
        salary="7 000 – 9 500 PLN",
    )


def test_missing_salary_is_none(nfj_alert):
    offers = nofluffjobs.parse_email(nfj_alert)
    manual = next(o for o in offers if o.title == "Manual Tester")
    assert manual.salary is None


def test_plain_text_only_email_gives_no_offers():
    msg = EmailMessage()
    msg["From"] = "alerts@nofluffjobs.com"
    msg.set_content("no html here")
    assert nofluffjobs.parse_email(msg) == []
