DECISION: ACCEPT
RISK: low
SURFACES: none
RESCOPED: no
TYPE: docs

## Summary
- Accepted step 2 of the public-prose epic as written: a new `docs/dashboard.md` guide, and the README keeps one paragraph and a link.
- This only changes docs and adds one entry to a test's glob list. No code or dashboard behaviour changes.
- Every dashboard fact in today's README paragraphs has a home in one of the guide's six sections.
- One thing to check before the build: `docs/dashboard.md` is not in `prose_paths` yet, which the plan's "Needs the owner" list asks for.

## Scope
Build:
- **`docs/dashboard.md`** with six sections, in this order: Starting it, The board, The drawer, Problems, The archive, Themes and font. Each holds what the step's Tasks list for it.
- **Facts carried over:** every fact in the README's dashboard paragraphs moves into the guide, unless the code no longer does it. That covers the paragraphs from "It prints the URL to open" through the archive, browser archive, theme, currency and DM Sans paragraphs. Among those facts: the port per project, the installed version beside the logo, the poll, the tone markers and their shapes, the drawer's time format, every problem case for `job.json`, the card borders and flags, the link row with `PR Tour` and the PR status chip, cost and tokens with the hover counts, the top bar's totals, the `job archive` forms (names, `--all`, `--older-than`, `--auto`) and `job unarchive`, the kept mark, the archive and unarchive buttons and their status-line messages, the Board / Archive switch and the `/archived-jobs` view, both themes and `Switch to light theme`, the currency toggle, and DM Sans with its licence file. The builder checks each fact against `factory/dashboard/`, `factory/dashboard.html`, `factory/bin/dashboard` and the archive commands. Any fact the code no longer supports is dropped. Anything the code does that the paragraphs leave out (the card links, the currency toggle) goes to the guide via `job brief-add`.
- **Config keys:** the guide names keys (`dashboard.pr_state_cache_seconds`, `dashboard.archive_after_days`, `dashboard.eur_per_usd`, `ports`) and never copies their values. `tests/test_config_literals.py` enforces this once the file joins `GLOBS`.
- **README trim:** in `README.md`, the paragraphs from "It prints the URL to open" down to the DM Sans paragraph, plus the contributor hooks paragraph, become one short paragraph on what the dashboard is, with a link to `docs/dashboard.md`. The `factory/bin/dashboard` code block above them stays.
- **Test:** `docs/dashboard.md` is added to `GLOBS` in `tests/test_config_literals.py`.
- **Changelog:** one Unreleased line in `CHANGELOG.md`.

Left out: the screenshots and the README's dashboard section shape belong to PBP-5 and PBP-6. Nothing in the dashboard itself changes.

## Why
The step is fully specified in `docs/public-prose/PLAN.md`, and PBP-1 (#513) has merged, so `tests/test_repo_links.py` exists and the README is in the expected state. The README's dashboard detail (README.md lines 42 to 55) is one long paragraph plus five shorter ones. They map directly onto the six sections. The facts the done-when grep looks for (`--older-than`, `Switch to light theme`) are in `factory/bin/job`, `factory/lib/commands.py` and `factory/dashboard/theme.js`. Risk is low because the change is prose plus one glob entry. Every PR in this epic waits for the owner's read anyway, because `README.md` is an escalate path.

One note for the owner: the plan asks for `docs/dashboard.md` to be added to `prose_paths` in the protected `factory/config.json` before this step is queued, and it isn't there yet. The build can go ahead without it, but the new guide then won't get the prose-writer pass the plan intends.
