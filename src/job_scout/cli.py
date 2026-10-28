from datetime import datetime
from email import message_from_binary_file, policy
from pathlib import Path

import typer

from job_scout import storage
from job_scout.digest import render_digest
from job_scout.scoring import load_rules
from job_scout.sources import nofluffjobs

app = typer.Typer(help="Collect and review job offers.")

DEFAULT_DB = Path("data/offers.db")
DEFAULT_RULES = Path("scoring.toml")
DEFAULT_OUT_DIR = Path("data")


@app.command()
def ingest(
    files: list[Path] = typer.Argument(..., exists=True, dir_okay=False),
    db: Path = DEFAULT_DB,
) -> None:
    """Read saved alert emails (.eml) and store new offers."""
    conn = storage.connect(db)
    for path in files:
        with path.open("rb") as f:
            msg = message_from_binary_file(f, policy=policy.default)
        if not nofluffjobs.is_alert(msg):
            typer.echo(f"{path.name}: skipped, not a known alert sender")
            continue
        offers = nofluffjobs.parse_email(msg)
        new = storage.save_offers(conn, offers)
        typer.echo(f"{path.name}: {len(offers)} offers found, {new} new")


@app.command("list")
def list_offers(db: Path = DEFAULT_DB) -> None:
    """Print stored offers, newest first."""
    conn = storage.connect(db)
    for o in storage.list_offers(conn):
        typer.echo(f"{o.title} | {o.company} | {o.location or '-'} | {o.salary or '-'} | {o.url}")


@app.command()
def digest(
    db: Path = DEFAULT_DB,
    rules: Path = typer.Option(DEFAULT_RULES, exists=True, dir_okay=False),
    out_dir: Path = DEFAULT_OUT_DIR,
) -> None:
    """Score offers saved since the last digest and write them to a Markdown file."""
    conn = storage.connect(db)
    offers, newest_id = storage.undigested_offers(conn)
    if not offers:
        typer.echo("No new offers since the last digest.")
        return
    now = datetime.now()
    text = render_digest(offers, load_rules(rules), now.date())
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"digest-{now:%Y-%m-%d-%H%M%S}.md"
    path.write_text(text, encoding="utf-8")
    storage.mark_digested(conn, newest_id)
    typer.echo(text)
    typer.echo(f"Saved to {path}")
