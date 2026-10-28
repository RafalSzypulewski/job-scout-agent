# job-scout-agent
[![tests](https://github.com/RafalSzypulewski/job-scout-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/RafalSzypulewski/job-scout-agent/actions/workflows/tests.yml)

Python agent that collects QA job offers in Tricity, ranks them, and tailors a CV to each one — with a full pytest suite and CI.

## Status

Early work. What exists today:

- Reading **No Fluff Jobs** alert emails straight from a Gmail inbox (IMAP), or from saved `.eml` files, and pulling out the offers
- Storing offers in **SQLite** and skipping duplicates
- **Scoring** offers with keyword rules from `scoring.toml`
- A **Markdown digest** of offers saved since the last digest, best match first, optionally sent by email
- A `scout` command-line tool, run by hand

Planned next: more job boards, the CV tailor, and running the daily scout on GitHub Actions.

## Setup

Requires Python 3.12 or newer.

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"
```

On macOS or Linux, use `.venv/bin/` instead of `.venv/Scripts/`.

To read alerts from Gmail, copy `.env.example` to `.env` and fill in the alerts inbox address and a Google **app password** (Google Account → Security → App passwords; needs 2-step verification). The same login sends the digest email; set `DIGEST_TO` to receive it at another address. `.env` is gitignored.

## Usage

```bash
# Read alert emails from the last 7 days in the inbox and store new offers
.venv/Scripts/scout fetch
.venv/Scripts/scout fetch --days 30

# Or read saved alert emails and store new offers
.venv/Scripts/scout ingest path/to/alert.eml another.eml

# Show stored offers, newest first
.venv/Scripts/scout list

# Score offers saved since the last digest and write data/digest-<date-time>.md
.venv/Scripts/scout digest

# Same, and also send it by email
.venv/Scripts/scout digest --email
```

Offers are stored in `data/offers.db`; use `--db` to point at another file. Emails from senders other than No Fluff Jobs are skipped for now.

`fetch` picks up alert emails by date, read or unread, so opening an alert in Gmail does not hide it. Emails seen before are harmless: their offers are already stored and get skipped. The inbox is opened read-only, so nothing in the mailbox changes.

Each offer appears in exactly one digest. Running `digest` again with nothing new prints "No new offers since the last digest." and writes no file.

With `--email`, the digest goes out through Gmail as plain Markdown plus an HTML version with a clickable table. Nothing is sent when there are no new offers. If sending fails, no file is written and the offers stay waiting for the next digest.

### How offers are scored

[`scoring.toml`](scoring.toml) lists keywords with points, in two sections: `title` and `location`. An offer's score is the sum of points for every keyword found, matched as a whole word and ignoring letter case; each keyword counts once. Negative points (e.g. `principal = -5`) push unwanted offers down. Edit the file to change the ranking; use `--rules` to point at another file.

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
  inbox.py               reading alert emails over IMAP
  mailer.py              sending the digest by email
  storage.py             SQLite storage
  scoring.py             keyword scoring
  digest.py              Markdown digest
  sources/nofluffjobs.py parser for No Fluff Jobs alert emails
tests/
  fixtures/              saved emails and the expected digest used by the tests
scoring.toml             keyword points used for scoring
```

## Testing

```bash
.venv/Scripts/python -m pytest
```

What is tested:

- **Parser:** offer fields, missing salary, links that are not job ads, emails with no HTML part, unknown senders
- **Duplicate detection:** link variants, case and spacing, different cities, missing location
- **Storage:** repeated runs, duplicates inside one batch, the same job from another board, data kept after reopening the database, which offers have already been in a digest
- **Scoring:** letter case, multi-word and Polish keywords, negative points, whole-word matching ("lead" does not match "Leading"), each keyword counted once, and that `scoring.toml` loads
- **Digest:** the generated Markdown is compared with a saved expected file (`tests/fixtures/digest_expected.md`), plus singular wording and stable order for equal scores
- **Inbox (IMAP):** search by sender and date, English month names regardless of system language, read-only access that leaves emails unread; a fake IMAP server stands in for Gmail
- **Email digest:** headers, the plain-text and HTML versions (table, links, Polish letters); a fake SMTP server records messages instead of sending them
- **CLI:** full ingest → list, ingest → digest → digest-again and fetch → fetch-again runs against a temporary database, plus a missing rules file, missing credentials and a wrong password; `digest --email` recipient choice, nothing sent when there is nothing new, and a failed send keeping offers for the next digest

Tests never touch live websites, a real inbox or real credentials: everything runs on saved files and a temporary database.

GitHub Actions runs the suite on Python 3.12 and 3.15 for every pull request and every push to `main` (see `.github/workflows/tests.yml`).

Known gap: `tests/fixtures/nofluffjobs_alert_STANDIN.eml` is a **made-up** email in the usual shape of a job alert, not a real one. It will be replaced with a real alert (personal data removed). See [tests/fixtures/README.md](tests/fixtures/README.md).

## Privacy

The real master CV (`master_cv.yaml`), API keys (`.env`) and the local database (`data/`) are gitignored and never committed.
