# job-scout-agent
[![tests](https://github.com/RafalSzypulewski/job-scout-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/RafalSzypulewski/job-scout-agent/actions/workflows/tests.yml)

A personal job-search agent, built as a QA automation portfolio project. It collects QA job offers for Tricity (Gdańsk, Gdynia, Sopot) and remote roles in Poland, ranks them, tracks applications, and tailors a CV to a chosen offer with Claude, without inventing experience.

The test suite is the point of the project: **187 pytest tests, 99% line coverage**, no network access, run in CI on Python 3.12 and 3.15. See [How it is tested](#how-it-is-tested).

## What it does

| Part | What it does | Commands |
|---|---|---|
| **Job scout** | Reads job-alert emails from No Fluff Jobs and Pracuj.pl in a Gmail inbox, pulls out the offers, skips duplicates, scores each offer with keyword rules and sends a digest, best match first | `scout fetch`, `scout digest --email` |
| **Tracker** | Keeps the offers you saved and applied to, with the date of every status change | `scout track add / status / list` |
| **CV tailor** | Claude reads a job ad and writes a CV from your master CV's facts only; every line is fact-checked before a DOCX or PDF is written | `scout cv tailor ad.txt --pdf` |

```
Gmail alerts ─► fetch ─► SQLite (no duplicates) ─► score ─► digest email
job ad + master CV facts ─► Claude ─► fact check (retry on failure) ─► DOCX / PDF
```

## Sample output

A digest, from the expected output the tests compare against ([`tests/fixtures/digest_expected.md`](tests/fixtures/digest_expected.md); job links left out here):

| # | Score | Offer | Company | Location | Salary |
|---:|---:|---|---|---|---|
| 1 | 7 | Junior QA Engineer | Acme Software | Gdańsk | 7 000 – 9 500 PLN |
| 3 | 5 | Test Automation Engineer \| Python | Baltic Labs | Zdalnie | 12 000 – 16 000 PLN |
| 2 | 0 | Senior QA Engineer | Big Corp | Gdańsk | - |

A tailored CV built from the template's placeholder data: [`docs/sample-cv.pdf`](docs/sample-cv.pdf). Plain text only (no tables, columns or images) so applicant tracking systems can read it.

## How it is tested

The agent is treated like a product under test: every part has automated tests, nothing in the suite touches the network, and the parts that cannot be tested automatically are named below with the reason.

### Test levels

| Level | What it covers | How |
|---|---|---|
| **Contract** | Each job board's alert layout (No Fluff Jobs, Pracuj.pl) | Parser tests run against a real alert from each board (personal data removed); they fail first if a board changes its emails |
| **Unit** | Email parsing, duplicate detection, scoring, storage, tracker, master CV rules, the fact check | Plain pytest, parametrised over edge cases (letter case, Polish letters, whole-word matching, date formats) |
| **Golden files** | The digest and the CV layout | Output compared exactly with a saved expected result; any change shows up as a diff |
| **Integration with test doubles** | Gmail (IMAP and SMTP), the `claude` command, the AI replies | Fake servers and a fake process stand in for the real services (see below) |
| **CLI end to end** | Every `scout` command, including error paths | Typer's `CliRunner` against a temporary database and folder |
| **Output read back** | DOCX and PDF files | DOCX read with python-docx (order, styles, no tables); PDF read with pypdf (text, Polish letters, page breaks) |
| **Runtime guard** | AI output | The fact check runs on every tailored CV, not just in tests: a line citing a fact that does not exist is rejected and sent back to Claude, up to 3 attempts |
| **Resource checks** | Database connections | An unclosed SQLite connection fails the tests (`ResourceWarning` is an error) |

### Test doubles

| Real thing | Replaced in tests by |
|---|---|
| Gmail inbox (IMAP) | `FakeIMAP`: holds raw emails, records search criteria and fetch modes |
| Gmail sending (SMTP) | `FakeSMTP`: records messages instead of sending them |
| `claude -p` process | A fake `subprocess.run` that returns prepared output, errors or a timeout |
| Claude's replies | `FakeAI`: returns prepared replies in order and keeps the prompts it was sent |
| Real job alerts in the inbox | A real alert from each job board saved as a fixture, with personal data removed |

### CI

GitHub Actions runs the suite on every pull request and every push to `main`, on Python 3.12 (the lowest supported version) and 3.15 (the development version). Each run prints a coverage report and adds a coverage table to the run's summary page. Coverage is 99%; the uncovered lines are rare error paths.

### What is not tested automatically, and why

- **Real Gmail and real Claude.** Tests would need credentials, be slow and flaky, and use up limits. These were checked by hand instead: a real Gmail login and IMAP search, a manual run of the GitHub Actions workflow, and a real `cv tailor` run on a real job ad.
- **How faithfully Claude rewords a fact.** The fact check guarantees every line comes from a real fact, not that it is phrased without overstating it. The summary is free text. The tailored CV is always read by a human before it is sent.
- **Visual layout of DOCX and PDF.** Checked by eye; the tests check content, order and styles, not pixels.

### Bugs found along the way

- **Unclosed database connections.** Turning on coverage surfaced `ResourceWarning: unclosed database`: every command opened SQLite and never closed it. Fixed with a helper that always closes the connection, a test that runs six commands and checks every connection is closed, and a pytest setting that turns the warning into an error.
- **A test that broke when the user tuned the ranking.** A test checked the actual point values in `scoring.toml`, a personal settings file, so editing the ranking failed CI. Changed to check only the file's shape, with ranking tests using their own rules.
- **A parser that passed its tests but found nothing in real emails.** The parser was first written and tested against a made-up alert. The first real alert gave 0 offers: real offers sit behind encoded click-tracking redirects, in a different HTML layout. The made-up fixture would have kept passing. Fixed by decoding the redirects and replacing the made-up fixture with the real (cleaned) alert, so the tests now guard the real format.
- **Justified PDF text.** A visual check of the first PDF showed spread-out words in the contact line (the PDF library justifies by default); switched to left alignment.

## Design decisions

- **Alert emails, not scraping.** Offers come from the job boards' own email alerts, which avoids breaking sites' terms.
- **The AI may only reuse facts.** The master CV gives every fact an id; each line of a tailored CV must cite one, and code rejects any that do not. Job titles, companies and dates come from the master CV, never from the AI.
- **Contact details never leave the machine.** Only the fact sections are sent to Claude; name, email and phone are added to the file locally.
- **One function talks to the AI.** `llm.ask()` calls Claude Code's non-interactive mode (`claude -p`), which uses a Claude subscription; switching to the Anthropic API changes only that file.
- **No auto-applying.** The agent finds offers and drafts CVs; a person reviews and sends every application.
- **Secrets stay out of the repo:** in `.env` locally and in repository secrets on GitHub.

## Status

All parts work end to end. Open items:

- Turn on the twice-daily schedule in [`daily-scout.yml`](.github/workflows/daily-scout.yml).
- More job boards (JustJoin.it, LinkedIn): send a real alert from each to build its parser and contract test.

---

## Setup

Requires Python 3.12 or newer.

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"
```

On macOS or Linux, use `.venv/bin/` instead of `.venv/Scripts/`.

To read alerts from Gmail, copy `.env.example` to `.env` and fill in the alerts inbox address and a Google **app password** (Google Account → Security → App passwords; needs 2-step verification). The same login sends the digest email; set `DIGEST_TO` to receive it at another address. `.env` is gitignored.

## Job scout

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

Offers are stored in `data/offers.db`; use `--db` to point at another file. Alerts from No Fluff Jobs and Pracuj.pl are read; emails from other senders are skipped.

The digest table starts with each offer's number (`#`), so you can start tracking one straight from the digest email with `scout track add <#>`.

`fetch` picks up alert emails by date, read or unread, so opening an alert in Gmail does not hide it. Emails seen before are harmless: their offers are already stored and get skipped. The inbox is opened read-only, so nothing in the mailbox changes.

Each offer appears in exactly one digest. Running `digest` again with nothing new prints "No new offers since the last digest." and writes no file.

With `--email`, the digest goes out through Gmail as plain Markdown plus an HTML version with a clickable table. Nothing is sent when there are no new offers. If sending fails, no file is written and the offers stay waiting for the next digest.

### How offers are scored

[`scoring.toml`](scoring.toml) lists keywords with points, in two sections: `title` and `location`. An offer's score is the sum of points for every keyword found, matched as a whole word and ignoring letter case; each keyword counts once. Negative points (e.g. `principal = -5`) push unwanted offers down. Edit the file to change the ranking; use `--rules` to point at another file.

### How duplicates are detected

Two offers count as the same when either:

- their links match after removing the query string (`?utm_…`), the `#…` part and a trailing slash, or
- company, title and city match, ignoring letter case and extra spaces. This also catches the same job posted on two boards.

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

## Tracking applications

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

## CV tailor

### Master CV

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

## Running the tests

```bash
.venv/Scripts/python -m pytest

# With a coverage report, listing the lines no test runs
.venv/Scripts/python -m pytest --cov=job_scout --cov-report=term-missing
```

### What is tested, area by area

- **No Fluff Jobs parser (contract tests on a real alert):** all five offers and no other links, offer fields, hidden salary, location without a leading "in", tracking links decoded, other links left as they are, emails with no HTML part, unknown senders
- **Pracuj.pl parser (contract tests on a real alert):** the offer and no other links (logo, search, survey, app stores, account pages), offer fields, a company link that is not an offer, emails with no HTML part, and each alert going to its own job board
- **Duplicate detection:** link variants, case and spacing, different cities, missing location
- **Storage:** repeated runs, duplicates inside one batch, the same job from another board, data kept after reopening the database, which offers have already been in a digest
- **Scoring:** letter case, multi-word and Polish keywords, negative points, whole-word matching ("lead" does not match "Leading"), each keyword counted once, and that `scoring.toml` loads
- **Digest:** the generated Markdown, with offer numbers, is compared with a saved expected file (`tests/fixtures/digest_expected.md`), plus singular wording and stable order for equal scores
- **Inbox (IMAP):** search by sender and date, only the searched sender's emails returned, English month names regardless of system language, read-only access that leaves emails unread; a fake IMAP server stands in for Gmail
- **Email digest:** headers, the plain-text and HTML versions (table, links, Polish letters); a fake SMTP server records messages instead of sending them
- **Tracker:** adding from an offer or by hand, the same offer twice, unknown offers, applications and statuses, status history kept in order with dates and per application, and that tracking leaves the digest alone
- **Fact check:** the example tailored CV passes; invented, missing, empty and non-text fact ids are rejected, as are a missing summary or title, malformed gaps, sections and bullets, and invalid JSON
- **CV rendering:** the layout of the example compared block by block with the expected result; job headings repeated when facts are not adjacent; optional fields missing; the DOCX read back (order, heading and bullet styles, no tables); the PDF read back with Polish letters and a long CV running onto a second page
- **CV tailor:** requirements read from a reply wrapped in text or code fences, unusable requirement replies, a valid CV on the first try, the prompt holding facts and requirements but no contact details, an invented fact sent back with the problem and fixed on retry, a non-JSON reply retried, and giving up after 3 attempts; a fake AI returns prepared replies
- **AI call (`claude -p`):** the prompt on stdin in an empty temporary folder, the reply text, `claude` not installed, an error reported by Claude, output that is not JSON, and a timeout; a fake process stands in for `claude`
- **Master CV check:** a valid CV passes clean; the template gives only placeholder warnings; every error rule (ids, required fields, evidence links, date formats including full dates and bare years, levels, sections of the wrong shape) and invalid YAML, duplicate keys and a non-mapping file
- **CLI:** full ingest → list, ingest → digest → digest-again and fetch → fetch-again runs against a temporary database, plus a missing rules file, missing credentials (pointing to repository secrets when running on GitHub Actions), a wrong password, singular wording, and every command closing the database; `digest --email` recipient choice, nothing sent when there is nothing new, and a failed send keeping offers for the next digest; `cv check` on the template, on a file with errors, on invalid YAML and on a missing file; `track` from adding an offer to an interview, an offer found elsewhere, wrong argument combinations and an empty list; `cv render` writing DOCX and PDF, rejecting an invented fact without writing files, refusing a master CV with errors, and a missing font; `cv tailor` writing JSON, DOCX and PDF, and an AI failure writing nothing

How the real alert fixture was cleaned is described in [tests/fixtures/README.md](tests/fixtures/README.md).

## Project layout

```
src/job_scout/
  cli.py                 the scout command and all its subcommands
  models.py              Offer record
  dedup.py               link normalisation and duplicate key
  inbox.py               reading alert emails over IMAP
  mailer.py              sending the digest by email
  storage.py             SQLite storage
  scoring.py             keyword scoring
  digest.py              Markdown digest
  tracker.py             application tracker
  master_cv.py           loading and checking the master CV
  tailor.py              CV tailor: requirements from an ad, tailored CV with retries
  llm.py                 the one AI call (claude -p)
  tailored_cv.py         tailored CV format and fact check
  cv_layout.py           CV content shared by DOCX and PDF
  cv_render.py           writing DOCX and PDF
  sources/__init__.py    the list of supported job boards
  sources/nofluffjobs.py parser for No Fluff Jobs alert emails
  sources/pracuj.py      parser for Pracuj.pl alert emails
tests/
  fixtures/              saved emails, the expected digest and an example tailored CV
docs/
  sample-cv.pdf          a tailored CV built from placeholder data
scoring.toml             keyword points used for scoring
master_cv.example.yaml   template for your master CV
```

## Privacy

The real master CV (`master_cv.yaml`), API keys (`.env`) and the local database (`data/`) are gitignored and never committed. `master_cv.example.yaml` and `docs/sample-cv.pdf` hold placeholders only.
