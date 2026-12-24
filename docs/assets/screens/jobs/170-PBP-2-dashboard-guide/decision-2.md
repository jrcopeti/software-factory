ESCALATE

## Summary
- PBP-2 adds `docs/dashboard.md` with the six sections. The README's dashboard detail and hooks paragraph become three lines and a link.
- The builder checked every README fact against the code and dropped none. It made two corrections: the Build column also holds `gate`, and the port comes from a hash of the worktree path, not from `ports`.
- Round 2 added a test that kills the round-1 mutant. The gate passed (1444 tests) and all four reviews are PASS with no findings.
- Every acceptance criterion is met. The change stays in scope, and the plan row and devlog entry are updated.
- I am escalating only because the PR changes `README.md`, which matches `escalate_paths`.

## Why
The change is all prose, plus one glob entry and one small test. It meets the spec, and I spot-checked it against the code. But `README.md` is on `escalate_paths`, so the owner has to read it before it merges. I found nothing else that needs your decision.

## Acceptance criteria
1. Six `##` sections in order: met. I ran `grep -n '^## ' docs/dashboard.md` and got Starting it, The board, The drawer, Problems, The archive, Themes and font.
2. Key facts: met. I ran the five-term grep and it printed 5.
3. Config keys named, no values: met. The three `dashboard.*` keys are named, and `tests.test_config_literals` passes when I run it. The guide leaves out `ports` on purpose, because of the port correction.
4. The rest of the moved facts: met. review-spec and review-adversarial report 29 matching lines with no listed term missing.
5. README trimmed: met. `grep -c archive README.md` prints 0, the guide link is there, and the `factory/bin/dashboard` block stays.
6. Links resolve: met. `tests.test_repo_links` passes (I ran it).
7. `GLOBS` and the docstring name the guide: met (shown in the diff). A new test checks that the scan reads the guide.
8. CHANGELOG line linking #506: met (shown in the diff).
9. Only the PBP-2 Status cell changed in PLAN.md: met. The diff changes that one cell, to `done 2026-12-24 (#506)`.
10. DEVLOG entry after PBP-1: met. It lists the corrections and the brief-add facts and does not name the brain.
11. Facts checked against the code: met. build.md lists them file by file, and 19 facts went through `brief-add`. I checked three myself: the port hash and the 127.0.0.1-only bind in `factory/lib/dashboard_server.py`, and `MAX_ROUNDS = 100` in `factory/lib/board.py`.

## For the human
- **Escalate path matched:** `README.md` (modified) matches `escalate_paths`. Read the new three-line dashboard paragraph under `## Quick start`. Check that removing the contributor hooks paragraph is fine with you: it held the `core.hooksPath` setup and the `gitleaks`/`exiftool` install hint.
- **Small follow-ups, not blockers:**
  - `AGENTS.md` covers `core.hooksPath` but not the `gitleaks` and `exiftool` installs that the removed paragraph mentioned.
  - The PLAN row and the CHANGELOG line cite `#506` (the issue), not PR `#515`. Change them at merge if you want the PR number.
- Files to look at: `README.md`, `docs/dashboard.md`.
