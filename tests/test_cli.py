import json
import smtplib
import sqlite3
from datetime import date
from pathlib import Path

import pytest
from typer.testing import CliRunner

from job_scout import cli
from job_scout.cli import app

from conftest import NFJ_ALERT, PRACUJ_ALERT, FakeIMAP, FakeSMTP, alert_with_first_offers

runner = CliRunner()

RULES = str(Path(__file__).parent.parent / "scoring.toml")


def test_ingest_then_ingest_again(tmp_path):
    db = str(tmp_path / "offers.db")

    first = runner.invoke(app, ["ingest", str(NFJ_ALERT), "--db", db])
    assert first.exit_code == 0, first.output
    assert "5 offers found, 5 new" in first.output

    second = runner.invoke(app, ["ingest", str(NFJ_ALERT), "--db", db])
    assert "5 offers found, 0 new" in second.output


def test_ingest_skips_unknown_sender(tmp_path):
    eml = tmp_path / "other.eml"
    eml.write_text("From: alerts@justjoin.it\nSubject: x\n\nbody\n")
    result = runner.invoke(app, ["ingest", str(eml), "--db", str(tmp_path / "o.db")])
    assert result.exit_code == 0
    assert "skipped" in result.output


def test_list_shows_stored_offers(tmp_path):
    db = str(tmp_path / "offers.db")
    runner.invoke(app, ["ingest", str(NFJ_ALERT), "--db", db])
    result = runner.invoke(app, ["list", "--db", db])
    assert result.exit_code == 0
    assert "#1 | Test Automation Engineer (Kotlin, Appium) [M/F] | Arche Solutions Sp. z o.o. | available remotely" in result.output
    assert "Smart Signal Testing Specialist | Capgemini Polska Sp. z o.o. |" in result.output
    assert "Bydgoszcz, Gdańsk, Opole | - |" in result.output  # hidden salary


def test_digest_writes_file_then_has_nothing_new(tmp_path):
    db = str(tmp_path / "offers.db")
    out = tmp_path / "out"
    runner.invoke(app, ["ingest", str(NFJ_ALERT), "--db", db])

    first = runner.invoke(app, ["digest", "--db", db, "--rules", RULES, "--out-dir", str(out)])
    assert first.exit_code == 0, first.output
    files = list(out.glob("digest-*.md"))
    assert len(files) == 1
    text = files[0].read_text(encoding="utf-8")
    assert "5 new offers, best match first." in text
    assert text in first.output

    second = runner.invoke(app, ["digest", "--db", db, "--rules", RULES, "--out-dir", str(out)])
    assert second.exit_code == 0
    assert "No new offers since the last digest." in second.output
    assert len(list(out.glob("digest-*.md"))) == 1


def test_digest_ranks_by_given_rules(tmp_path):
    rules = tmp_path / "rules.toml"
    rules.write_text('[title]\npython = 5\n\n[location]\n', encoding="utf-8")
    db = str(tmp_path / "offers.db")
    runner.invoke(app, ["ingest", str(NFJ_ALERT), "--db", db])
    result = runner.invoke(app, ["digest", "--db", db, "--rules", str(rules), "--out-dir", str(tmp_path)])
    assert result.output.index("Python QA Automation") < result.output.index("Test Automation Engineer (Kotlin")


def test_digest_with_missing_rules_file_fails(tmp_path):
    result = runner.invoke(app, ["digest", "--db", str(tmp_path / "o.db"), "--rules", str(tmp_path / "nope.toml")])
    assert result.exit_code != 0


@pytest.fixture
def fake_inbox(monkeypatch):
    """Replace Gmail with a FakeIMAP holding one alert; ignore any real .env."""
    imap = FakeIMAP([NFJ_ALERT.read_bytes()])
    monkeypatch.setattr(cli.imaplib, "IMAP4_SSL", lambda host: imap)
    monkeypatch.setattr(cli, "load_dotenv", lambda: None)
    monkeypatch.setenv("JOB_ALERTS_EMAIL", "alerts@example.com")
    monkeypatch.setenv("JOB_ALERTS_APP_PASSWORD", FakeIMAP.PASSWORD)
    return imap


def test_fetch_stores_offers_then_skips_them(fake_inbox, tmp_path):
    db = str(tmp_path / "offers.db")

    first = runner.invoke(app, ["fetch", "--db", db])
    assert first.exit_code == 0, first.output
    assert "1 alert email, 5 offers found, 5 new" in first.output

    second = runner.invoke(app, ["fetch", "--db", db])
    assert "1 alert email, 5 offers found, 0 new" in second.output


def test_fetch_without_credentials_fails(fake_inbox, monkeypatch, tmp_path):
    monkeypatch.delenv("JOB_ALERTS_APP_PASSWORD")
    result = runner.invoke(app, ["fetch", "--db", str(tmp_path / "o.db")])
    assert result.exit_code == 1
    assert "Set JOB_ALERTS_EMAIL and JOB_ALERTS_APP_PASSWORD" in result.output
    assert fake_inbox.searches == []


def test_fetch_with_wrong_password_fails(fake_inbox, monkeypatch, tmp_path):
    monkeypatch.setenv("JOB_ALERTS_APP_PASSWORD", "wrong")
    result = runner.invoke(app, ["fetch", "--db", str(tmp_path / "o.db")])
    assert result.exit_code == 1
    assert "Login failed" in result.output


@pytest.fixture
def fake_smtp(monkeypatch):
    """Replace Gmail's mail server with a FakeSMTP; ignore any real .env."""
    smtp = FakeSMTP()
    monkeypatch.setattr(smtplib, "SMTP_SSL", smtp)
    monkeypatch.setattr(cli, "load_dotenv", lambda: None)
    monkeypatch.setenv("JOB_ALERTS_EMAIL", "alerts@example.com")
    monkeypatch.setenv("JOB_ALERTS_APP_PASSWORD", FakeSMTP.PASSWORD)
    monkeypatch.delenv("DIGEST_TO", raising=False)
    return smtp


def digest_email(tmp_path, db):
    return runner.invoke(app, ["digest", "--email", "--db", db, "--rules", RULES, "--out-dir", str(tmp_path)])


def test_digest_email_is_sent_to_alerts_address_by_default(fake_smtp, tmp_path):
    db = str(tmp_path / "offers.db")
    runner.invoke(app, ["ingest", str(NFJ_ALERT), "--db", db])

    result = digest_email(tmp_path, db)
    assert result.exit_code == 0, result.output
    assert "Sent to alerts@example.com" in result.output
    [msg] = fake_smtp.sent
    assert msg["To"] == "alerts@example.com"
    assert msg["Subject"].endswith("(5 new)")
    assert "Python QA Automation" in msg.get_body(preferencelist=("plain",)).get_content()


def test_digest_email_goes_to_digest_to(fake_smtp, monkeypatch, tmp_path):
    monkeypatch.setenv("DIGEST_TO", "me@example.com")
    db = str(tmp_path / "offers.db")
    runner.invoke(app, ["ingest", str(NFJ_ALERT), "--db", db])
    digest_email(tmp_path, db)
    assert fake_smtp.sent[0]["To"] == "me@example.com"


def test_no_email_when_nothing_new(fake_smtp, tmp_path):
    result = digest_email(tmp_path, str(tmp_path / "offers.db"))
    assert "No new offers since the last digest." in result.output
    assert fake_smtp.sent == []


def test_failed_send_keeps_offers_for_next_digest(fake_smtp, monkeypatch, tmp_path):
    db = str(tmp_path / "offers.db")
    runner.invoke(app, ["ingest", str(NFJ_ALERT), "--db", db])

    monkeypatch.setenv("JOB_ALERTS_APP_PASSWORD", "wrong")
    failed = digest_email(tmp_path, db)
    assert failed.exit_code == 1
    assert "Login failed" in failed.output
    assert list(tmp_path.glob("digest-*.md")) == []

    monkeypatch.setenv("JOB_ALERTS_APP_PASSWORD", FakeSMTP.PASSWORD)
    retry = digest_email(tmp_path, db)
    assert retry.exit_code == 0, retry.output
    assert fake_smtp.sent[0]["Subject"].endswith("(5 new)")


def test_digest_email_without_credentials_fails(fake_smtp, monkeypatch, tmp_path):
    monkeypatch.delenv("JOB_ALERTS_EMAIL")
    result = digest_email(tmp_path, str(tmp_path / "offers.db"))
    assert result.exit_code == 1
    assert "Set JOB_ALERTS_EMAIL" in result.output


def test_digest_without_email_flag_sends_nothing(fake_smtp, tmp_path):
    db = str(tmp_path / "offers.db")
    runner.invoke(app, ["ingest", str(NFJ_ALERT), "--db", db])
    runner.invoke(app, ["digest", "--db", db, "--rules", RULES, "--out-dir", str(tmp_path)])
    assert fake_smtp.sent == []


EXAMPLE_CV = str(Path(__file__).parent.parent / "master_cv.example.yaml")


def test_cv_check_template_passes_with_warnings():
    result = runner.invoke(app, ["cv", "check", EXAMPLE_CV])
    assert result.exit_code == 0, result.output
    assert "WARNING  person: name still has placeholder text" in result.output
    assert "0 errors," in result.output


def test_cv_check_reports_errors_and_fails(tmp_path):
    path = tmp_path / "cv.yaml"
    path.write_text(
        "person:\n  name: Anna\nabout:\n  - id: a-1\n    text: x\n  - id: a-1\n    text: y\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["cv", "check", str(path)])
    assert result.exit_code == 1
    assert "ERROR    about #2: id 'a-1' is already used by about #1" in result.output
    assert "1 error, 0 warnings, 1 id" in result.output


def test_cv_check_invalid_yaml_fails(tmp_path):
    path = tmp_path / "cv.yaml"
    path.write_text("person: [unclosed\n", encoding="utf-8")
    result = runner.invoke(app, ["cv", "check", str(path)])
    assert result.exit_code == 1
    assert "not valid YAML" in result.output


def test_cv_check_missing_file_fails(tmp_path):
    result = runner.invoke(app, ["cv", "check", str(tmp_path / "nope.yaml")])
    assert result.exit_code != 0


def track(db, *args):
    return runner.invoke(app, ["track", *args, "--db", db])


def test_track_offer_through_to_interview(tmp_path):
    db = str(tmp_path / "offers.db")
    runner.invoke(app, ["ingest", str(NFJ_ALERT), "--db", db])

    added = track(db, "add", "1")
    assert added.exit_code == 0, added.output
    assert "Tracking #1 (saved)" in added.output
    assert track(db, "status", "1", "applied").exit_code == 0
    assert track(db, "status", "1", "interview").exit_code == 0

    today = date.today().isoformat()
    listed = track(db, "list")
    assert (
        f"#1 | Test Automation Engineer (Kotlin, Appium) [M/F] | Arche Solutions Sp. z o.o. | saved {today} → applied {today} → interview {today}"
        " | https://nofluffjobs.com/pl/job/test-automation-engineer-kotlin-appium-m-f-arche-solutions-remote"
    ) in listed.output


def test_track_offer_found_elsewhere(tmp_path):
    db = str(tmp_path / "offers.db")
    result = track(db, "add", "--title", "Tester", "--company", "Local Shop", "--url", "https://shop.pl/jobs/1")
    assert result.exit_code == 0, result.output
    assert "| Tester | Local Shop | saved " in track(db, "list").output


@pytest.mark.parametrize(
    "args",
    [
        [],  # neither
        ["1", "--title", "Tester", "--company", "Shop"],  # both
        ["--title", "Tester"],  # company missing
        ["--url", "https://shop.pl/jobs/1"],  # title and company missing
    ],
)
def test_track_add_needs_offer_or_title_and_company(tmp_path, args):
    result = track(str(tmp_path / "offers.db"), "add", *args)
    assert result.exit_code == 1
    assert "Give either an offer number, or --title and --company" in result.output


def test_track_errors_are_reported(tmp_path):
    db = str(tmp_path / "offers.db")
    assert "There is no offer #5" in track(db, "add", "5").output
    track(db, "add", "--title", "Tester", "--company", "Shop")
    bad = track(db, "status", "1", "hired")
    assert bad.exit_code == 1
    assert "Unknown status 'hired'" in bad.output


def test_track_list_when_empty(tmp_path):
    assert "Nothing tracked yet." in track(str(tmp_path / "offers.db"), "list").output


TAILORED_EXAMPLE = Path(__file__).parent / "fixtures" / "tailored_example.json"


def render(tmp_path, *args, tailored=None):
    """Run `cv render` on a copy of the tailored example in tmp_path."""
    path = tmp_path / "acme.json"
    path.write_text(tailored or TAILORED_EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
    return path, runner.invoke(app, ["cv", "render", str(path), "--cv", EXAMPLE_CV, *args])


def test_cv_render_writes_docx_and_lists_gaps(tmp_path):
    path, result = render(tmp_path)
    assert result.exit_code == 0, result.output
    assert path.with_suffix(".docx").exists()
    assert not path.with_suffix(".pdf").exists()
    assert "Gaps to prepare for the interview:\n- Kubernetes\n- Performance testing with k6" in result.output


def test_cv_render_pdf(tmp_path):
    if cli.cv_render.find_font() is None:
        pytest.skip("no system font with Polish letters")
    path, result = render(tmp_path, "--pdf")
    assert result.exit_code == 0, result.output
    assert path.with_suffix(".pdf").read_bytes().startswith(b"%PDF")


def test_cv_render_rejects_invented_fact_and_writes_nothing(tmp_path):
    invented = TAILORED_EXAMPLE.read_text(encoding="utf-8").replace('"fact_id": "job-1-2"', '"fact_id": "job-1-9"')
    path, result = render(tmp_path, "--pdf", tailored=invented)
    assert result.exit_code == 1
    assert "REJECTED section #1 bullet #2: fact_id 'job-1-9' is not in the master CV" in result.output
    assert not path.with_suffix(".docx").exists()
    assert not path.with_suffix(".pdf").exists()


def test_cv_render_refuses_master_cv_with_errors(tmp_path):
    cv = tmp_path / "cv.yaml"
    cv.write_text("person:\n  email: a@b.pl\n", encoding="utf-8")
    path = tmp_path / "acme.json"
    path.write_text(TAILORED_EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
    result = runner.invoke(app, ["cv", "render", str(path), "--cv", str(cv)])
    assert result.exit_code == 1
    assert "has errors; fix them first" in result.output


def test_cv_render_pdf_without_any_font(tmp_path, monkeypatch):
    monkeypatch.setattr(cli.cv_render, "find_font", lambda: None)
    path, result = render(tmp_path, "--pdf")
    assert result.exit_code == 1
    assert "No font with Polish letters found" in result.output
    assert not path.with_suffix(".docx").exists()


def test_cv_render_invalid_json(tmp_path):
    _, result = render(tmp_path, tailored="{not json")
    assert result.exit_code == 1
    assert "not valid JSON" in result.output


@pytest.fixture
def fake_ai(monkeypatch):
    """Replace `claude -p` with prepared replies: requirements, then the tailored CV."""
    replies = ['{"must_have": ["Playwright"], "nice_to_have": [], "keywords": ["QA"], "seniority": "mid"}',
               TAILORED_EXAMPLE.read_text(encoding="utf-8")]
    monkeypatch.setattr(cli.llm, "ask", lambda prompt: replies.pop(0))
    return replies


def tailor_cmd(tmp_path, *args):
    ad = tmp_path / "acme.txt"
    ad.write_text("Acme is hiring a QA Engineer with Playwright.", encoding="utf-8")
    return ad, runner.invoke(app, ["cv", "tailor", str(ad), "--cv", EXAMPLE_CV, *args])


def test_cv_tailor_writes_json_and_docx(fake_ai, tmp_path):
    ad, result = tailor_cmd(tmp_path)
    assert result.exit_code == 0, result.output
    saved = tmp_path / "acme-cv.json"
    assert json.loads(saved.read_text(encoding="utf-8")) == json.loads(TAILORED_EXAMPLE.read_text(encoding="utf-8"))
    assert (tmp_path / "acme-cv.docx").exists()
    assert "Gaps to prepare for the interview:" in result.output


def test_cv_tailor_pdf(fake_ai, tmp_path):
    if cli.cv_render.find_font() is None:
        pytest.skip("no system font with Polish letters")
    _, result = tailor_cmd(tmp_path, "--pdf")
    assert result.exit_code == 0, result.output
    assert (tmp_path / "acme-cv.pdf").exists()


def test_cv_tailor_reports_ai_failure_and_writes_nothing(monkeypatch, tmp_path):
    def broken(prompt):
        raise cli.llm.LLMError("`claude -p` reported an error: Usage limit reached")

    monkeypatch.setattr(cli.llm, "ask", broken)
    _, result = tailor_cmd(tmp_path)
    assert result.exit_code == 1
    assert "Tailoring failed: `claude -p` reported an error: Usage limit reached" in result.output
    assert sorted(p.name for p in tmp_path.iterdir()) == ["acme.txt"]


def test_ingest_wording_for_one_offer(tmp_path):
    eml = tmp_path / "one.eml"
    eml.write_bytes(alert_with_first_offers(1))
    result = runner.invoke(app, ["ingest", str(eml), "--db", str(tmp_path / "o.db")])
    assert "one.eml: 1 offer found, 1 new" in result.output


def test_missing_login_on_github_actions_points_to_secrets(fake_inbox, monkeypatch, tmp_path):
    monkeypatch.delenv("JOB_ALERTS_APP_PASSWORD")
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    result = runner.invoke(app, ["fetch", "--db", str(tmp_path / "o.db")])
    assert result.exit_code == 1
    assert "as repository secrets (Settings → Secrets and variables → Actions)" in result.output
    assert ".env" not in result.output


def test_commands_close_the_database(monkeypatch, tmp_path):
    opened = []
    connect = cli.storage.connect

    def tracking_connect(path):
        opened.append(connect(path))
        return opened[-1]

    monkeypatch.setattr(cli.storage, "connect", tracking_connect)
    db = str(tmp_path / "offers.db")
    runner.invoke(app, ["ingest", str(NFJ_ALERT), "--db", db])
    runner.invoke(app, ["list", "--db", db])
    runner.invoke(app, ["digest", "--db", db, "--rules", RULES, "--out-dir", str(tmp_path)])
    track(db, "add", "1")
    track(db, "status", "1", "applied")
    track(db, "list")
    assert len(opened) == 6
    for conn in opened:
        with pytest.raises(sqlite3.ProgrammingError, match="closed"):
            conn.execute("SELECT 1")


def test_ingest_pracuj_alert(tmp_path):
    db = str(tmp_path / "offers.db")
    result = runner.invoke(app, ["ingest", str(PRACUJ_ALERT), "--db", db])
    assert "pracuj_alert.eml: 1 offer found, 1 new" in result.output
    listed = runner.invoke(app, ["list", "--db", db])
    assert ("#1 | Senior Test Automation Engineer (K/M) | ALIOR BANK | Gdańsk | - |"
            " https://www.pracuj.pl/praca/senior-test-automation-engineer-k-m-gdansk,oferta,1005186037") in listed.output


def test_fetch_reads_alerts_from_both_job_boards(fake_inbox, tmp_path):
    fake_inbox.emails.append(PRACUJ_ALERT.read_bytes())
    result = runner.invoke(app, ["fetch", "--db", str(tmp_path / "offers.db")])
    assert result.exit_code == 0, result.output
    assert "2 alert emails, 6 offers found, 6 new" in result.output
    assert [s[1] for s in fake_inbox.searches] == ['"nofluffjobs.com"', '"pracuj.pl"']
