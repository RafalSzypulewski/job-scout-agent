from email import message_from_binary_file, policy
from pathlib import Path

import typer

from job_scout import storage
from job_scout.sources import nofluffjobs

app = typer.Typer(help="Collect and review job offers.")

DEFAULT_DB = Path("data/offers.db")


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
