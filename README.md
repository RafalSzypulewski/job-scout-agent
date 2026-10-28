# job-scout-agent
[![tests](https://github.com/RafalSzypulewski/job-scout-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/RafalSzypulewski/job-scout-agent/actions/workflows/tests.yml)

Python agent that collects QA job offers in Tricity, ranks them, and tailors a CV to each one — with a full pytest suite and CI.

## Status

Early work. What exists today:

- Reading **No Fluff Jobs** alert emails straight from a Gmail inbox (IMAP), or from saved `.eml` files, and pulling out the offers
- Storing offers in **SQLite** and skipping duplicates
- **Scoring** offers with keyword rules from `scoring.toml`
- A **Markdown digest** of offers saved since the last digest, best match first, optionally sent by email
- An **application tracker**: offers you saved and applied to, with the date of every status change
- A **CV tailor**: Claude reads a job ad and writes a CV from master CV facts only; every line is fact-checked before DOCX or PDF is written
- A `scout` command-line tool, run by hand locally or on GitHub Actions

Planned next: more job boards.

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

# Show stored offers with their numbers, newest first
.venv/Scripts/scout list

# Score offers saved since the last digest and write data/digest-<date-time>.md
.venv/Scripts/scout digest

# Same, and also send it by email
.venv/Scripts/scout digest --email
```

Offers are stored in `data/offers.db`; use `--db` to point at another file. Emails from senders other than No Fluff Jobs are skipped for now.

The digest table starts with each offer's number (`#`), so you can start tracking one straight from the digest email with `scout track add <#>`.

`fetch` picks up alert emails by date, read or unread, so opening an alert in Gmail does not hide it. Emails seen before are harmless: their offers are already stored and get skipped. The inbox is opened read-only, so nothing in the mailbox changes.

Each offer appears in exactly one digest. Running `digest` again with nothing new prints "No new offers since the last digest." and writes no file.

With `--email`, the digest goes out through Gmail as plain Markdown plus an HTML version with a clickable table. Nothing is sent when there are no new offers. If sending fails, no file is written and the offers stay waiting for the next digest.

### Tracking applications

```bash
# Start tracking offer #12 from `scout list` (status: saved)
.venv/Scripts/scout track add 12

# Or an offer found elsewhere
.venv/Scripts/scout track add --title "QA Engineer" --company "Acme" --url https://acme.pl/jobs/1

# Record progress, using the tracking number that `track add` printed
.venv/Scripts/scout track status 1 applied

# Show everything with its history
.venv/Scripts/scout track list
#1 | QA Engineer | Acme | saved 2026-11-02 → applied 2026-11-03 → interview 2026-11-12 | https://...
```

Statuses: `saved`, `applied`, `interview`, `offer`, `rejected`, `withdrawn`, in any order. Each change is stored with that day's date. Tracking numbers are separate from offer numbers, because offers found elsewhere have no offer number. Tracked offers live in the same database and do not affect the digest.

### Running on GitHub Actions

[`daily-scout.yml`](.github/workflows/daily-scout.yml) runs `scout fetch` and `scout digest --email`. Start it from the **Actions** tab → **daily scout** → **Run workflow**.

A twice-daily schedule (5:00 and 17:00 UTC: 6:00/18:00 Polish winter time, 7:00/19:00 summer time) is written in the file but **switched off**. To turn it on, uncomment the three `schedule` lines at the top of the workflow. GitHub may start scheduled runs some minutes late.

It needs these repository secrets (**Settings → Secrets and variables → Actions → New repository secret**):

| Secret | Value |
|---|---|
| `JOB_ALERTS_EMAIL` | the alerts Gmail address |
| `JOB_ALERTS_APP_PASSWORD` | its Google app password |
| `DIGEST_TO` | optional: where to send the digest |

The offers database is kept in the Actions cache between runs, not in the repo. If that cache is ever lost (for example after 7 days without a run), the next digest repeats up to a week of offers once.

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
  master_cv.py           loading and checking the master CV
  tracker.py             application tracker
  tailored_cv.py         tailored CV format and fact check
  cv_layout.py           CV content shared by DOCX and PDF
  cv_render.py           writing DOCX and PDF
  tailor.py              CV tailor: requirements from an ad, tailored CV with retries
  llm.py                 the one AI call (claude -p)
  storage.py             SQLite storage
  scoring.py             keyword scoring
  digest.py              Markdown digest
  sources/nofluffjobs.py parser for No Fluff Jobs alert emails
tests/
  fixtures/              saved emails and the expected digest used by the tests
scoring.toml             keyword points used for scoring
master_cv.example.yaml   template for your master CV
```

## Testing

```bash
.venv/Scripts/python -m pytest

# With a coverage report, listing the lines no test runs
.venv/Scripts/python -m pytest --cov=job_scout --cov-report=term-missing
```

What is tested:

- **Parser:** offer fields, missing salary, links that are not job ads, emails with no HTML part, unknown senders
- **Duplicate detection:** link variants, case and spacing, different cities, missing location
- **Storage:** repeated runs, duplicates inside one batch, the same job from another board, data kept after reopening the database, which offers have already been in a digest
- **Scoring:** letter case, multi-word and Polish keywords, negative points, whole-word matching ("lead" does not match "Leading"), each keyword counted once, and that `scoring.toml` loads
- **Digest:** the generated Markdown, with offer numbers, is compared with a saved expected file (`tests/fixtures/digest_expected.md`), plus singular wording and stable order for equal scores
- **Inbox (IMAP):** search by sender and date, English month names regardless of system language, read-only access that leaves emails unread; a fake IMAP server stands in for Gmail
- **Email digest:** headers, the plain-text and HTML versions (table, links, Polish letters); a fake SMTP server records messages instead of sending them
- **Tracker:** adding from an offer or by hand, the same offer twice, unknown offers, applications and statuses, status history kept in order with dates and per application, and that tracking leaves the digest alone
- **Fact check:** the example tailored CV passes; invented, missing, empty and non-text fact ids are rejected, as are a missing summary or title, malformed gaps, sections and bullets, and invalid JSON
- **CV rendering:** the layout of the example compared block by block with the expected result; job headings repeated when facts are not adjacent; optional fields missing; the DOCX read back (order, heading and bullet styles, no tables); the PDF read back with Polish letters and a long CV running onto a second page
- **CV tailor:** requirements read from a reply wrapped in text or code fences, unusable requirement replies, a valid CV on the first try, the prompt holding facts and requirements but no contact details, an invented fact sent back with the problem and fixed on retry, a non-JSON reply retried, and giving up after 3 attempts; a fake AI returns prepared replies
- **AI call (`claude -p`):** the prompt on stdin in an empty temporary folder, the reply text, `claude` not installed, an error reported by Claude, output that is not JSON, and a timeout; a fake process stands in for `claude`
- **Master CV check:** a valid CV passes clean; the template gives only placeholder warnings; every error rule (ids, required fields, evidence links, date formats including full dates and bare years, levels, sections of the wrong shape) and invalid YAML, duplicate keys and a non-mapping file
- **CLI:** full ingest → list, ingest → digest → digest-again and fetch → fetch-again runs against a temporary database, plus a missing rules file, missing credentials (pointing to repository secrets when running on GitHub Actions), a wrong password, singular wording, and every command closing the database; `digest --email` recipient choice, nothing sent when there is nothing new, and a failed send keeping offers for the next digest; `cv check` on the template, on a file with errors, on invalid YAML and on a missing file; `track` from adding an offer to an interview, an offer found elsewhere, wrong argument combinations and an empty list; `cv render` writing DOCX and PDF, rejecting an invented fact without writing files, refusing a master CV with errors, and a missing font; `cv tailor` writing JSON, DOCX and PDF, and an AI failure writing nothing

Tests never touch live websites, a real inbox, real credentials or Claude: everything runs on saved files and a temporary database. An unclosed database connection fails the tests (`filterwarnings` in `pyproject.toml`).

GitHub Actions runs the suite on Python 3.12 and 3.15 for every pull request and every push to `main` (see `.github/workflows/tests.yml`), with a coverage report in the log and as a table on each run's summary page.

Known gap: `tests/fixtures/nofluffjobs_alert_STANDIN.eml` is a **made-up** email in the usual shape of a job alert, not a real one. It will be replaced with a real alert (personal data removed). See [tests/fixtures/README.md](tests/fixtures/README.md).

## Master CV

The CV tailor builds each tailored CV from a master CV: one file listing every true fact about you, each with an id. Copy [`master_cv.example.yaml`](master_cv.example.yaml) to `master_cv.yaml` and fill it in; the comments at the top explain the rules.

Check it as often as you like while writing:

```bash
.venv/Scripts/scout cv check                 # checks master_cv.yaml
.venv/Scripts/scout cv check other_file.yaml
```

**Errors** (the command fails) are things the CV tailor could not work with: invalid YAML, a missing name or required field, missing, badly formed or duplicate ids, `evidence` pointing to an id that does not exist, dates not in `YYYY-MM` form (or a start after the end), unknown skill or language levels, and a `consent_clause` that is not a single text. **Warnings** (the command still passes) point at text left over from the template, such as `First Last` or `...`.

### Tailoring a CV to a job ad

Save the job ad as a text file, then:

```bash
.venv/Scripts/scout cv tailor acme.txt          # writes acme-cv.json and acme-cv.docx
.venv/Scripts/scout cv tailor acme.txt --pdf    # also acme-cv.pdf
```

1. Claude reads the ad and lists its must-haves, nice-to-haves and keywords.
2. Claude writes the CV in English from the master CV's facts, citing a fact id on every bullet. Only the fact sections are sent; name, email and phone stay on your machine and are added to the file locally.
3. The CV is fact-checked. If a bullet cites a missing or unknown fact, the reply goes back to Claude with the problems, up to 3 attempts in total.
4. `acme-cv.json` is saved (edit it and run `scout cv render acme-cv.json` to re-render), the DOCX/PDF is written, and the gaps are printed.

Claude is called through Claude Code's non-interactive mode (`claude -p`), which uses your Claude subscription's usage limits, not API billing. Install it once and log in:

```bash
npm install -g @anthropic-ai/claude-code
claude
```

All AI calls go through one function, `llm.ask()`, so switching to the Anthropic API later changes only that file. Tests replace it with prepared replies and never call Claude.

### Rendering a tailored CV

`cv tailor` does this for you; run it yourself after editing a tailored CV. The format is JSON, in English: a summary, sections whose bullets each cite a fact id from the master CV, and the gaps (requirements with no matching fact). [`tests/fixtures/tailored_example.json`](tests/fixtures/tailored_example.json) shows it.

```bash
.venv/Scripts/scout cv render acme.json          # writes acme.docx
.venv/Scripts/scout cv render acme.json --pdf    # also acme.pdf
```

Before writing anything it **fact-checks** the tailored CV: every bullet must cite an id that exists in the master CV, and the master CV must pass `cv check`. A bullet with a missing or unknown `fact_id` is rejected and no file is written. Job titles, companies and dates come from the master CV, never from the tailored text. The gaps are printed so you can prepare for the interview.

Both files are plain, ATS-friendly text (no tables, columns or images), with the consent clause from the master CV at the bottom. CVs are produced in English only. The PDF needs a font with Polish letters (for names such as Gdańsk): Arial on Windows and macOS or DejaVu on Linux is found automatically; otherwise pass one with `--font path/to/font.ttf`.

## Privacy

The real master CV (`master_cv.yaml`), API keys (`.env`) and the local database (`data/`) are gitignored and never committed. `master_cv.example.yaml` holds placeholders only.
