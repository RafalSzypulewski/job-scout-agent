# Test fixtures

The alert emails are **real** alerts with personal data removed. Only the From,
To, Subject and Date headers are kept, and To is `job-alerts@example.com`.

- `nofluffjobs_alert.eml` (No Fluff Jobs, 29 Oct 2026): recipient-specific
  tracking ids in links are replaced with zeros, and the unsubscribe links,
  which carry a personal id, are removed.
- `pracuj_alert.eml` (Pracuj.pl, 29 Oct 2026): the per-recipient `sendid` in
  every link and in the tracking pixel is replaced with zeros.

The HTML layout and the job links are otherwise unchanged, so the parser tests act
as contract tests: if a job board changes its alert emails, they fail. When adding
a new real alert, clean it the same way before committing it.
