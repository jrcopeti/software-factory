VERDICT: PASS

## Summary
- This change is page-side only. It adds archive and unarchive buttons, the `/archived-jobs` view, a header link and a status-line error rule. It does not change the server, `board.py` or `job`.
- Every new value that reaches the DOM is escaped. The job id goes through `esc` in `aria-label` and `title`, the end date goes through `esc`, and server error text goes through `esc` in `showError`. The link text uses `textContent`.
- The POST is a same-origin relative `fetch`. It is protected by step 10's exact `Origin` check, and the id is `encodeURIComponent`-encoded.
- Tests run only on an `Env` temp repo. They stub only that repo's `bin/job` and stop only the server they started. No secrets, home paths or personal data appear in the diff.

## Findings
None.

## Notes
- `factory/dashboard/main.js` `act()`: the method is POST and the body is empty. The server does the access control, so the page has nothing to check: a 403 is refused unless `Origin` is exactly `http://127.0.0.1:<port>`, and a 404 is returned unless the id is an existing folder under `jobs/`. A hostile id (`..`, `/`) is percent-encoded in the path, and the server matches it against the folder names before anything runs.
- `factory/dashboard/board.js` `actButton`: `data-act` takes only the two constant values `archive` and `unarchive`. The click handler in `main.js` builds the URL from that attribute and from the card's `data-job`. Both come from the page's own escaped render, so a crafted job id cannot pick a different endpoint.
- `factory/dashboard/main.js` `viewLink`: `href` is one of two constant relative strings (`dashboard.html`, `archived-jobs`). There is no `target`, so there is no tabnabbing risk.
- The failure path shows the server's `error` string, which is the `job: ` refusal text from `bin/job` stderr. This is local-only output that the owner already sees on the command line, and it is escaped. The 409 test checks that an HTML payload renders as text.
- There are no new dependencies, and the inline SVG is static markup. Nothing here touches `gh`, `git`, merge paths, `concurrency`, agent tool lists, hooks or the secret scan.
