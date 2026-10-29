# Test fixtures

`nofluffjobs_alert.eml` is a **real** No Fluff Jobs alert (29 Oct 2026) with
personal data removed:

- only the From, To, Subject and Date headers are kept; To is `job-alerts@example.com`;
- recipient-specific tracking ids in links are replaced with zeros;
- the unsubscribe links, which carry a personal id, are removed.

The HTML layout and the encoded job links are otherwise unchanged, so the parser
tests act as contract tests: if No Fluff Jobs changes its alert emails, they fail.
When adding a new real alert, clean it the same way before committing it.
