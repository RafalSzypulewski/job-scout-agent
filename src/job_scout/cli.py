import imaplib
import json
import os
import smtplib
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from email import message_from_binary_file, policy
from pathlib import Path

import typer
from dotenv import load_dotenv

from job_scout import cv_layout, cv_render, inbox, llm, mailer, master_cv, storage, tailor, tailored_cv, tracker
from job_scout.digest import render_digest
from job_scout.scoring import load_rules
from job_scout.sources import SOURCES, source_for

app = typer.Typer(help="Collect and review job offers.")
cv_app = typer.Typer(help="Work with the master CV.")
app.add_typer(cv_app, name="cv")
track_app = typer.Typer(help="Track offers you save and apply to.")
app.add_typer(track_app, name="track")

DEFAULT_DB = Path("data/offers.db")
DEFAULT_CV = Path("master_cv.yaml")
DEFAULT_RULES = Path("scoring.toml")
DEFAULT_OUT_DIR = Path("data")

LOGIN_FAILED = "Login failed: check the email address and the app password."


def _credentials() -> tuple[str, str]:
    """Gmail address and app password from .env or the environment."""
    load_dotenv()
    user = os.environ.get("JOB_ALERTS_EMAIL")
    password = os.environ.get("JOB_ALERTS_APP_PASSWORD")
    if not user or not password:
        where = (
            "as repository secrets (Settings → Secrets and variables → Actions)"
            if os.environ.get("GITHUB_ACTIONS") == "true"
            else "in .env (see .env.example)"
        )
        typer.echo(f"Set JOB_ALERTS_EMAIL and JOB_ALERTS_APP_PASSWORD {where}.", err=True)
        raise typer.Exit(1)
    return user, password


@contextmanager
def _db(path: Path):
    """The offers database, closed again when the command is done."""
    conn = storage.connect(path)
    try:
        yield conn
    finally:
        conn.close()


def _count(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


@app.command()
def ingest(
    files: list[Path] = typer.Argument(..., exists=True, dir_okay=False),
    db: Path = DEFAULT_DB,
) -> None:
    """Read saved alert emails (.eml) and store new offers."""
    with _db(db) as conn:
        for path in files:
            with path.open("rb") as f:
                msg = message_from_binary_file(f, policy=policy.default)
            source = source_for(msg)
            if source is None:
                typer.echo(f"{path.name}: skipped, not a known alert sender")
                continue
            offers = source.parse_email(msg)
            new = storage.save_offers(conn, offers)
            typer.echo(f"{path.name}: {_count(len(offers), 'offer')} found, {new} new")


@app.command()
def fetch(db: Path = DEFAULT_DB, days: int = 7) -> None:
    """Read alert emails from the last DAYS days in the inbox and store new offers."""
    user, password = _credentials()
    since = date.today() - timedelta(days=days)
    with imaplib.IMAP4_SSL(inbox.GMAIL_IMAP_HOST) as imap:
        try:
            imap.login(user, password)
        except imaplib.IMAP4.error:
            typer.echo(LOGIN_FAILED, err=True)
            raise typer.Exit(1)
        found = [(source, msg) for source in SOURCES for msg in inbox.fetch_alerts(imap, source.SENDER_DOMAIN, since)]

    messages = [msg for _, msg in found]
    offers = [o for source, msg in found for o in source.parse_email(msg)]
    with _db(db) as conn:
        new = storage.save_offers(conn, offers)
    typer.echo(f"{_count(len(messages), 'alert email')}, {_count(len(offers), 'offer')} found, {new} new")


@app.command("list")
def list_offers(db: Path = DEFAULT_DB) -> None:
    """Print stored offers, newest first."""
    with _db(db) as conn:
        offers = storage.list_offers(conn)
    for offer_id, o in offers:
        typer.echo(f"#{offer_id} | {o.title} | {o.company} | {o.location or '-'} | {o.salary or '-'} | {o.url}")


@app.command()
def digest(
    db: Path = DEFAULT_DB,
    rules: Path = typer.Option(DEFAULT_RULES, exists=True, dir_okay=False),
    out_dir: Path = DEFAULT_OUT_DIR,
    email: bool = typer.Option(False, "--email", help="Also send the digest by email."),
) -> None:
    """Score offers saved since the last digest and write them to a Markdown file."""
    if email:
        user, password = _credentials()
    with _db(db) as conn:
        offers, newest_id = storage.undigested_offers(conn)
        if not offers:
            typer.echo("No new offers since the last digest.")
            return
        now = datetime.now()
        text = render_digest(offers, load_rules(rules), now.date())

        # Send before marking offers as digested, so a failed send loses nothing.
        if email:
            to = os.environ.get("DIGEST_TO") or user
            subject = f"Job digest — {now.date().isoformat()} ({len(offers)} new)"
            try:
                mailer.send(mailer.build_message(text, user, to, subject), user, password)
            except smtplib.SMTPAuthenticationError:
                typer.echo(LOGIN_FAILED, err=True)
                raise typer.Exit(1)
            typer.echo(f"Sent to {to}")

        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"digest-{now:%Y-%m-%d-%H%M%S}.md"
        path.write_text(text, encoding="utf-8")
        storage.mark_digested(conn, newest_id)
    typer.echo(text)
    typer.echo(f"Saved to {path}")


@cv_app.command("check")
def cv_check(path: Path = typer.Argument(DEFAULT_CV, exists=True, dir_okay=False)) -> None:
    """Check the master CV for mistakes and leftover template text."""
    try:
        cv = master_cv.load(path)
    except master_cv.CVError as e:
        typer.echo(f"{path}: {e}", err=True)
        raise typer.Exit(1)
    report = master_cv.check(cv)
    for error in report.errors:
        typer.echo(f"ERROR    {error}")
    for warning in report.warnings:
        typer.echo(f"WARNING  {warning}")
    typer.echo(
        f"{_count(len(report.errors), 'error')}, {_count(len(report.warnings), 'warning')},"
        f" {_count(len(report.ids), 'id')}"
    )
    if report.errors:
        raise typer.Exit(1)


@track_app.command("add")
def track_add(
    offer: int | None = typer.Argument(None, help="Offer number from `scout list`."),
    title: str | None = typer.Option(None, help="For an offer found elsewhere."),
    company: str | None = typer.Option(None, help="For an offer found elsewhere."),
    url: str | None = typer.Option(None, help="For an offer found elsewhere."),
    db: Path = DEFAULT_DB,
) -> None:
    """Start tracking an offer, by its number or by --title and --company."""
    manual = title is not None or company is not None or url is not None
    if (offer is None) == (not manual) or (manual and not (title and company)):
        typer.echo("Give either an offer number, or --title and --company (and optionally --url).", err=True)
        raise typer.Exit(1)
    try:
        with _db(db) as conn:
            if offer is not None:
                app_id = tracker.add_from_offer(conn, offer, date.today())
            else:
                app_id = tracker.add_manual(conn, title, company, url, date.today())
    except tracker.TrackerError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1)
    typer.echo(f"Tracking #{app_id} (saved)")


@track_app.command("status")
def track_status(application: int, status: str, db: Path = DEFAULT_DB) -> None:
    """Record a new status for a tracked application: applied, interview, offer, rejected, ..."""
    try:
        with _db(db) as conn:
            tracker.set_status(conn, application, status, date.today())
    except tracker.TrackerError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1)
    typer.echo(f"#{application}: {status}")


@track_app.command("list")
def track_list(db: Path = DEFAULT_DB) -> None:
    """Show tracked applications with their status history."""
    with _db(db) as conn:
        applications = tracker.list_applications(conn)
    if not applications:
        typer.echo("Nothing tracked yet. Start with `scout track add`.")
    for a in applications:
        history = " → ".join(f"{status} {day}" for status, day in a.history)
        typer.echo(f"#{a.id} | {a.title} | {a.company} | {history} | {a.url or '-'}")


CV_OPTION = typer.Option(DEFAULT_CV, "--cv", exists=True, dir_okay=False, help="Master CV.")
PDF_OPTION = typer.Option(False, "--pdf", help="Also write a PDF.")
FONT_OPTION = typer.Option(
    None, exists=True, dir_okay=False, help="TrueType font for the PDF, if no system font is found."
)


@cv_app.command("render")
def cv_render_cmd(
    tailored_path: Path = typer.Argument(..., exists=True, dir_okay=False, help="Tailored CV (JSON)."),
    cv_path: Path = CV_OPTION,
    pdf: bool = PDF_OPTION,
    font: Path | None = FONT_OPTION,
) -> None:
    """Fact-check a tailored CV against the master CV and write it as DOCX (and PDF)."""
    cv, ids = _load_master_cv(cv_path)
    try:
        tailored = tailored_cv.load(tailored_path)
    except tailored_cv.TailoredCVError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1)
    problems = tailored_cv.verify(tailored, ids)
    if problems:
        for problem in problems:
            typer.echo(f"REJECTED {problem}")
        raise typer.Exit(1)
    _write_cv(tailored, cv, tailored_path, _pdf_fonts(pdf, font))


@cv_app.command("tailor")
def cv_tailor_cmd(
    ad_path: Path = typer.Argument(..., exists=True, dir_okay=False, help="Job ad as a text file."),
    cv_path: Path = CV_OPTION,
    pdf: bool = PDF_OPTION,
    font: Path | None = FONT_OPTION,
) -> None:
    """Tailor the master CV to a job ad with Claude, fact-check it and write DOCX (and PDF).

    Saves AD-cv.json next to the ad, so you can edit it and run `scout cv render` again.
    """
    cv, ids = _load_master_cv(cv_path)
    fonts = _pdf_fonts(pdf, font)
    ad = ad_path.read_text(encoding="utf-8")
    try:
        typer.echo("Reading the job ad...")
        requirements = tailor.extract_requirements(ad, llm.ask)
        typer.echo("Writing the tailored CV...")
        tailored = tailor.write_tailored(cv, requirements, ids, llm.ask)
    except (llm.LLMError, tailor.TailorError) as e:
        typer.echo(f"Tailoring failed: {e}", err=True)
        raise typer.Exit(1)
    json_path = ad_path.with_name(f"{ad_path.stem}-cv.json")
    json_path.write_text(json.dumps(tailored, ensure_ascii=False, indent=2), encoding="utf-8")
    typer.echo(f"Saved {json_path}")
    _write_cv(tailored, cv, json_path, fonts)


def _load_master_cv(path: Path) -> tuple[dict, set[str]]:
    """The master CV and its ids; exits if it cannot be read or has errors."""
    try:
        cv = master_cv.load(path)
    except master_cv.CVError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1)
    report = master_cv.check(cv)
    if report.errors:
        typer.echo(f"{path} has errors; fix them first (see `scout cv check`).", err=True)
        raise typer.Exit(1)
    return cv, set(report.ids)


def _pdf_fonts(pdf: bool, font: Path | None) -> tuple[Path, Path] | None:
    if not pdf:
        return None
    fonts = (font, font) if font else cv_render.find_font()
    if fonts is None:
        typer.echo("No font with Polish letters found; pass one with --font path/to/font.ttf", err=True)
        raise typer.Exit(1)
    return fonts


def _write_cv(tailored: dict, cv: dict, base: Path, fonts: tuple[Path, Path] | None) -> None:
    """Write BASE.docx (and BASE.pdf) and print the gaps."""
    blocks = cv_layout.build(tailored, cv)
    docx_path = base.with_suffix(".docx")
    cv_render.to_docx(blocks, docx_path)
    typer.echo(f"Saved {docx_path}")
    if fonts:
        pdf_path = base.with_suffix(".pdf")
        cv_render.to_pdf(blocks, pdf_path, fonts)
        typer.echo(f"Saved {pdf_path}")

    gaps = tailored.get("gaps") or []
    if gaps:
        typer.echo("Gaps to prepare for the interview:")
        for gap in gaps:
            typer.echo(f"- {gap}")
