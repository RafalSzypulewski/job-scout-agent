from typer.testing import CliRunner

from job_scout.cli import app

from conftest import NFJ_ALERT

runner = CliRunner()


def test_ingest_then_ingest_again(tmp_path):
    db = str(tmp_path / "offers.db")

    first = runner.invoke(app, ["ingest", str(NFJ_ALERT), "--db", db])
    assert first.exit_code == 0, first.output
    assert "4 offers found, 3 new" in first.output

    second = runner.invoke(app, ["ingest", str(NFJ_ALERT), "--db", db])
    assert "4 offers found, 0 new" in second.output


def test_ingest_skips_unknown_sender(tmp_path):
    eml = tmp_path / "other.eml"
    eml.write_text("From: alerts@pracuj.pl\nSubject: x\n\nbody\n")
    result = runner.invoke(app, ["ingest", str(eml), "--db", str(tmp_path / "o.db")])
    assert result.exit_code == 0
    assert "skipped" in result.output


def test_list_shows_stored_offers(tmp_path):
    db = str(tmp_path / "offers.db")
    runner.invoke(app, ["ingest", str(NFJ_ALERT), "--db", db])
    result = runner.invoke(app, ["list", "--db", db])
    assert result.exit_code == 0
    assert "Junior QA Engineer | Acme Software | Gdańsk" in result.output
    assert "Manual Tester | Sopot Games | Sopot | -" in result.output
