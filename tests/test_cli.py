from pathlib import Path

from typer.testing import CliRunner

from job_scout.cli import app

from conftest import NFJ_ALERT

runner = CliRunner()

RULES = str(Path(__file__).parent.parent / "scoring.toml")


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


def test_digest_writes_file_then_has_nothing_new(tmp_path):
    db = str(tmp_path / "offers.db")
    out = tmp_path / "out"
    runner.invoke(app, ["ingest", str(NFJ_ALERT), "--db", db])

    first = runner.invoke(app, ["digest", "--db", db, "--rules", RULES, "--out-dir", str(out)])
    assert first.exit_code == 0, first.output
    files = list(out.glob("digest-*.md"))
    assert len(files) == 1
    text = files[0].read_text(encoding="utf-8")
    assert "3 new offers, best match first." in text
    assert text in first.output

    second = runner.invoke(app, ["digest", "--db", db, "--rules", RULES, "--out-dir", str(out)])
    assert second.exit_code == 0
    assert "No new offers since the last digest." in second.output
    assert len(list(out.glob("digest-*.md"))) == 1


def test_digest_ranks_by_given_rules(tmp_path):
    rules = tmp_path / "rules.toml"
    rules.write_text('[title]\njunior = 5\n\n[location]\n', encoding="utf-8")
    db = str(tmp_path / "offers.db")
    runner.invoke(app, ["ingest", str(NFJ_ALERT), "--db", db])
    result = runner.invoke(app, ["digest", "--db", db, "--rules", str(rules), "--out-dir", str(tmp_path)])
    assert result.output.index("Junior QA Engineer") < result.output.index("Manual Tester")


def test_digest_with_missing_rules_file_fails(tmp_path):
    result = runner.invoke(app, ["digest", "--db", str(tmp_path / "o.db"), "--rules", str(tmp_path / "nope.toml")])
    assert result.exit_code != 0
