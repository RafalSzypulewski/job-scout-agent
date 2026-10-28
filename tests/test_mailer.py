import smtplib

from job_scout import mailer

from conftest import FIXTURES, FakeSMTP

DIGEST = (FIXTURES / "digest_expected.md").read_text(encoding="utf-8")


def build():
    return mailer.build_message(DIGEST, "alerts@example.com", "me@example.com", "Job digest — 2026-10-28 (3 new)")


def test_headers():
    msg = build()
    assert msg["From"] == "alerts@example.com"
    assert msg["To"] == "me@example.com"
    assert msg["Subject"] == "Job digest — 2026-10-28 (3 new)"


def test_plain_text_part_is_the_markdown():
    assert build().get_body(preferencelist=("plain",)).get_content() == DIGEST


def test_html_part_has_table_and_links():
    html = build().get_body(preferencelist=("html",)).get_content()
    assert "<table>" in html
    assert '<a href="https://nofluffjobs.com/pl/job/a">Junior QA Engineer</a>' in html
    assert "Test Automation Engineer | Python" in html  # escaped pipe stays in its cell
    assert "Gdańsk" in html


def test_send_logs_in_and_sends(monkeypatch):
    smtp = FakeSMTP()
    monkeypatch.setattr(smtplib, "SMTP_SSL", smtp)
    msg = build()
    mailer.send(msg, "alerts@example.com", FakeSMTP.PASSWORD)
    assert smtp.address == ("smtp.gmail.com", 465)
    assert smtp.sent == [msg]
