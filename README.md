# job-scout-agent
[![tests](https://github.com/RafalSzypulewski/job-scout-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/RafalSzypulewski/job-scout-agent/actions/workflows/tests.yml)

Python agent that collects QA job offers in Tricity, ranks them, and tailors a CV to each one — with a full pytest suite and CI.

## Status

Early work. What exists today:

- Reading saved **No Fluff Jobs** alert emails (`.eml`) and pulling out the offers
- Storing offers in **SQLite** and skipping duplicates
- A `scout` command-line tool, run by hand

Planned next: scoring offers against my profile, a daily Markdown digest (later also sent by email), more job boards, reading alerts straight from the inbox, the CV tailor, and running everything on GitHub Actions.

## Setup

Requires Python 3.12 or newer.

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"
```

On macOS or Linux, use `.venv/bin/` instead of `.venv/Scripts/`.

## Usage

```bash
# Read saved alert emails and store new offers
.venv/Scripts/scout ingest path/to/alert.eml another.eml

# Show stored offers, newest first
.venv/Scripts/scout list
```

Offers are stored in `data/offers.db`; use `--db` to point at another file. Emails from senders other than No Fluff Jobs are skipped for now.

### How duplicates are detected

Two offers count as the same when either:

- their links match after removing the query string (`?utm_…`), the `#…` part and a trailing slash, or
- company, title and city match, ignoring letter case and extra spaces. This also catches the same job posted on two boards.

## Project layout

```
src/job_scout/
  cli.py                 scout command (ingest, list)
  models.py              Offer record
  dedup.py               link normalisation and duplicate key
  storage.py             SQLite storage
  sources/nofluffjobs.py parser for No Fluff Jobs alert emails
tests/
  fixtures/              saved emails used by the tests
```

## Testing

```bash
.venv/Scripts/python -m pytest
```

What is tested:

- **Parser:** offer fields, missing salary, links that are not job ads, emails with no HTML part, unknown senders
- **Duplicate detection:** link variants, case and spacing, different cities, missing location
- **Storage:** repeated runs, duplicates inside one batch, the same job from another board, data kept after reopening the database
- **CLI:** a full ingest → ingest again → list run against a temporary database

Tests never touch live websites or a real inbox: everything runs on saved files and a temporary database.

GitHub Actions runs the suite on Python 3.12 and 3.15 for every pull request and every push to `main` (see `.github/workflows/tests.yml`).

Known gap: `tests/fixtures/nofluffjobs_alert_STANDIN.eml` is a **made-up** email in the usual shape of a job alert, not a real one. It will be replaced with a real alert (personal data removed). See [tests/fixtures/README.md](tests/fixtures/README.md).

## Privacy

The real master CV (`master_cv.yaml`), API keys (`.env`) and the local database (`data/`) are gitignored and never committed.
