# Extraction: devlog

Append-only. Newest entry last.

## 2026-12-05: the grill, and step 1 (bootstrap)

The factory was installed in ticket-bay-bot from the code cited in `NOTICE` and adapted to the
owner's workflow there, on branch `feat/software-factory` (never merged). The owner then asked to
move it to its own repo, to export it to other projects and to showcase it.

The grill (planning-epic, step 1) settled, all on the recommended answers:

- GPL-3.0, because the code the repo includes is; copy install from tags; core vs profile; the
  owner's rules in the repo, no brain links; outside skills linked, not copied; the repo builds
  itself from step 2; ticket-bay-bot adopts it last in this epic, other projects in their own. Five
  of these became ADRs 1 to 5; the terms are in `GLOSSARY.md`.

Bootstrap, built by hand: `main` starts with LICENSE, NOTICE and a stub README; this PR adds the
factory as adapted in ticket-bay-bot, pointed at this repo, then hooks and CI from ticket-bay-bot
without its allowlists, then this plan. The first push opened with an import commit of the cited
code; the owner turned that down, so the history was rebuilt before anyone forked it, without the
imported README, DESIGN, INSTALL and examples (they described someone else's runs).

/code-review (default effort, every finding) on the bootstrap branch found 15; 14 fixed before the
PR, all in the workflow ported from ticket-bay-bot:

- An approved job whose PR was closed unmerged held the one slot forever and vanished from the
  queue: it now goes to needs-human, and every unfinished job shows in the queue.
- Branch names are the same on every attempt at an issue, so a retry hit the last attempt's branch:
  the move to spec refuses while it exists, and merged or rejected jobs delete their remote branch.
- `approved` and the parked stages had two definitions; now `PARKED` and `WAITING` in one place.
- sync-issues re-added `factory` to issues the owner had rejected, reopened issues the factory's
  merge had closed, read only the first 1000 issues, let a duplicate step issue win silently, and
  acted on the current directory's repo: it now never adds the label to an existing issue, reports
  instead of reopening, paginates, refuses duplicates, and runs in the plan's repo.
- A job branch could weaken its own secret scan: `.github/`, `.githooks/` and `.gitleaks.toml` are
  protected paths.
- Models lived in three places: `config.json` is now the only one (no `model:` in the agents, none in
  the dashboard), and preflight checks it.
- The approver was told it labels the PR itself; it doesn't run `gh`.
- preflight reported every label missing when `gh` failed; `checks.sh` listed scripts by hand (now
  a glob); the concurrency check ran on every command (now only where a job starts).

Not changed: the plan named other projects of the owner; they are public. They were removed
anyway, the owner's call: the repo is for anyone to use.

## 2026-12-05: step 2 (core vs profile, #2)

Moved every project-specific line out of the nine agents into `factory/project.md` (project and
reject rules, security hot spots, UX, UI, approver escalations); each agent's Read list names it, and
the core keeps generic wording that says to apply it. The factory skill had no project line. Added
`templates/` (starter `project.md`, `config.json`, `checks.sh`) and `manifest.json` listing the core
by path. The reject rules and hot spots moved in the same meaning; none was weakened.

## 2026-12-05: follow-ups, and the plan moves with the change

PR #17 (step 3) escalated for one reason: its spec told the builder not to touch `PLAN.md` or
`DEVLOG.md`. The owner also turned down follow-up 2a (#15), filed without the plan, and asked for
a dashboard colour change and for `concurrency` to be a setting. The grill settled, all on the
recommended answers:

- Follow-ups are plan steps: proposed by agents, filed only by a merged plan PR; a follow-up that
  later steps depend on goes right after its parent. Added to the glossary; no ADR, it is cheap to
  reverse.
- New steps, lettered so no issue renumbers: 2a (prices, protected paths: `.claude/*` escalates,
  the three docs do not), 4a (the plan/devlog/config rule, built first), 4b (concurrency as a
  setting, amending ADR 5), 7a (pr-tour on escalation, #16), 7b (dashboard colours).
- #15 and #16 close when `sync-issues` files the step issues; step 3's PR got a feedback round to
  mark itself done.

ADR 5 stays accepted until step 4b amends it: running jobs in parallel brings back the stale-base
and conflict cost it named, and the owner chose to carry it.

/code-review on this plan found 7; all fixed: the build order now merges steps 3 and 4 first and names every step, 4a marks its own row, 4b rewrites step 4's concurrency tests, and the unprotected docs are a recorded decision.

Step 4b gained a stale-branch check. Upstream (ZazenCodes) runs three jobs at once and keeps merges safe because its approver syncs `origin/main`, reruns the gate and merges itself. Here only the owner merges, so `job` flags an open job stale after another PR merges, rebases it and reruns the gate instead.

## 2026-12-05: step 3 (conventions, #3)

Wrote `factory/conventions.md` (branches, commits, plan and devlog, code review) and replaced every
`~/brain` link in the planning-epic skill and the agents with a pointer to it. `AGENTS.md` mentions
the file and `manifest.json` lists it. `grep -ri brain .claude factory` prints nothing.

## 2026-12-05: step 4 (tests for the job scripts, #18)

Added a stdlib `unittest` suite in `tests/` (29 tests) for `job`, `route` and `gate`. Each test copies
`factory/bin/*` and `config.json` into a temp repo with a local bare `origin` and a fake `gh` first on
PATH, so nothing touches GitHub or `factory/jobs/`. It covers legal and illegal moves (`job.json`
byte-identical on refusal), no merge path (static scan plus the fake `gh` log), concurrency 1, branch
names, `route` with `frontend` on and off, and gate PASS and FAIL. Two tests patch a copy of `job` to
drop the `one_job` or `require_slot` check and assert the guard tests then fail. `factory/bin/*`,
`checks.sh` and `config.json` are unchanged.

## 2026-12-05: step 4a (plan and devlog move with the change, #21)

Wrote the rule that every epic-step PR marks its PLAN row `done`, appends a DEVLOG entry and updates
the docs and config it makes out of date, with protected files named in the PR for the owner. It is
in `factory/conventions.md`, `.claude/agents/spec-writer.md` (the spec lists these edits) and
`.claude/agents/reviewer-code.md` (a miss is a `CHANGES` finding). Follow-ups are proposed in the PR
description or `decision.md`, never filed as issues. Prose only; `factory/bin/*`, the gate and
`config.json` are unchanged.

## 2026-12-05: auto-merge planned (step 4c)

The owner asked whether approved PRs could merge themselves. Grilled it: yes, as a setting. Decisions:
`factory/bin/job merge <n>` does the merge (`gh pr merge --merge`) after `approved`, only when
`auto_merge.enabled` is true; the approver still only recommends, so the merge is a script behind a
setting, not an agent's choice. It refuses and leaves the job `approved` on a red check, a stale
branch, a changed file in `auto_merge.never_paths` (its own list, so it doesn't wait on step 2a; the plan review added the
public prose the approver always escalates: ADRs, GLOSSARY, README, threat model) or a
job not `approved`; the owner then merges by hand. The setting is off by default and the owner turns
it on, since `config.json` is protected. A merge posts a PR comment and records `merged_by`.

ADR 4 ("A factory that merges its own work is a dark factory") will be amended, not replaced, as step 4b
will do for ADR 5; ADR 6 will record that auto-merge is opt-in. Both are written by step 4c. GLOSSARY changes Owner and Recommendation
and gains Auto-merge. The step's own PR touches `factory/bin/job`, so it never auto-merges. Step 7b's
"MERGE IT" card stays. 4c is built after 4b, which supplies the stale check at concurrency above 1; `job queue` records
`merged_by: owner` when it sees a merge made on GitHub.

## 2026-12-05: escalate_paths (#29)

Added an optional `escalate_paths` list to the config: fnmatch patterns for files the factory may edit
but the owner must always decide on. `factory/bin/job advance <id> approved` refuses when the branch adds,
changes, deletes or renames a match (both paths of a rename), and the job stays at `approve`; `needs-human`
is unchanged. The approver prompt and the factory skill say a match is always an ESCALATE with the files
named in `decision.md`. It differs from `protected_paths`, which the gate fails outright. The suggested
list is `.claude/*`, `factory/project.md` and `CLAUDE.md`; `AGENTS.md`, `PLAN.md` and `DEVLOG.md` are not
on it because every epic step edits the plan and devlog, and escalating them would stop every job from
being approved. `factory/config.json` is protected, so the owner adds the list.

## 2026-12-05: step 2a (prices and escalate paths, #20)

The factory's first build, and my first plan, had `.claude/*` going on `protected_paths`. That list
forbids the factory to edit a file, so it would have blocked every step that edits `.claude/` (4b,
4c, 7a) in the repo that builds itself. #29 added `escalate_paths` for that: editable, never
approved without the owner. Step 2a now puts `.claude/*`, `factory/project.md` and `CLAUDE.md` on
`escalate_paths` in `factory/config.json` and `templates/config.json`, and leaves `protected_paths`
as it was (`factory/checks.sh` and `factory/config.json` in the template; the same plus `.github/*`,
`.githooks/*` and `.gitleaks.toml` here). The owner made the edits to `factory/config.json` by hand,
since it is protected.

Prices checked on 2026-12-05 against the table at platform.claude.com/docs/en/about-claude/pricing:
every value matched except `claude-sonnet-5-5` `cache_read`, 0.2 in the config and 0.10 on the page,
now 0.1. Haiku 5.5 uses the row for prompts up to 100,000 tokens. The date is the new top-level
`prices_checked`, outside `prices_usd_per_mtok`, because `cost_usd` in `factory/bin/job` looks prices
up by model name. The config has no entry for Fable 5.2 (the page lists it at $8 input, $40 output);
nothing in the factory runs on it, so none was added.

`AGENTS.md`, `PLAN.md` and `DEVLOG.md` are on neither list: epic steps edit them. The earlier reason
for leaving all of `AGENTS.md`, `CLAUDE.md` and `project.md` off ("every step PR edits them") fit the plan
and devlog, less so `AGENTS.md`, and not `CLAUDE.md` or `project.md`, which every agent reads and which are
rarely edited; those two are now on `escalate_paths`. Possible follow-up: add `.github/*`, `.githooks/*` and `.gitleaks.toml`
to the template's `protected_paths`.

## 2026-12-05: step 4c reads the shared path lists

With `escalate_paths` (#29), step 4c no longer needs a list of its own. `job merge` refuses when a
changed file matches `protected_paths` or `escalate_paths`, using the same match as `advance
approved`; the `auto_merge` block is only `enabled`. A protected change already fails the gate and an
escalate match already can't reach `approved`, so the check is defence in depth, one place to keep in
step instead of two. What the two lists left out, `factory/bin/*` and the public prose the approver
always escalates (`docs/adr/*`, `GLOSSARY.md`, `README.md`, `docs/threat-model.md`), moves onto
`escalate_paths` in 4c's own PR: `templates/config.json` in the PR, `factory/config.json` by the owner.
That also stops any PR that touches `factory/bin/` from reaching `approved`. `factory/project.md` already
asks the approver to escalate a change to a stage, transition, label or GitHub side effect in
`factory/bin/job`; this widens it to any change in `factory/bin/`. Steps 4b and 4c escalate anyway, and
step 5's tests and step 6's installer (`bin/software-factory`) are outside the path. The cost is that a
later fix in `factory/bin/` always goes to the owner, which is the intent. fnmatch's `*` matches `/`, so
`docs/adr/*` covers nested files; `README.md` and `GLOSSARY.md` match the top-level files only, which
are the public prose. Because the lists start empty until the owner edits `factory/config.json`,
`job merge` refuses while `auto_merge` is on and `escalate_paths` is empty. The `never_paths` wording
in the 4c row is replaced by this PR; the issue sync updates issue #27 after it merges.

## 2026-12-05: step 4b concurrency is a setting (#32)

`concurrency` is now a positive whole number, default 1, with no upper limit as in the original factory; `job` and
`preflight` refuse anything else (0, negatives, non-integers, booleans). The owner briefly capped it at 3,
then removed the cap. The tests cover two jobs running and a third held, and the invalid values. ADR 5 is rewritten around
a settable `concurrency` with an `amended_by` note, and `factory/project.md` (an `escalate_paths` file) now says concurrency
defaults to 1 and only the owner raises it, so the PR goes to the owner.

Rescoped by the owner after two build rounds: the first build also had a stale check, a rebase, a
`--force-with-lease` push and an `approve → gate` loop in `job`. It was removed. It differs too much from
the original factory and adds bottlenecks; syncing a branch with a newer `main` happens at merge time in
step 4c (a merge commit, the gate again, a conflict goes to `needs-human`), so 4c no longer depends on
4b for a stale check. Until 4c lands, the owner merges by hand and handles a behind branch. PLAN rows 4b and
4c and issue #27 follow the new text; the earlier entries above that mention a stale check are history.

## 2026-12-06: step 4c auto-merge is opt-in (#27)

`factory/bin/job merge <n>` is the only place the factory runs `gh pr merge --merge`, and only when
`auto_merge.enabled` is true in `config.json` (off when missing). It refuses, leaving the job `approved`,
for a job not approved, no checks or a pending or failing one, an empty or missing `escalate_paths`, or a
changed file matching either list. It first syncs the branch with the base by a merge commit, runs the gate
again and pushes with a plain `git push`; a conflict (aborted) or a failing gate sends the job to
`needs-human`. `escalate_matches` became `path_matches` over both lists, so `advance approved` now also
refuses an added protected file (the gate only failed modified and deleted ones). `merged_by` (`factory` or
`owner`) is in `job.json` and `job summary`. ADR 4 is amended, ADR 6 and GLOSSARY Auto-merge added, and the
guardrails, approver and profile reworded. `templates/config.json` has the `auto_merge` block and five new
`escalate_paths`; `factory/config.json` is untouched, so the owner makes those two edits by hand. The no-merge test
now asserts `pr merge` only inside `cmd_merge`. Skipped and neutral checks count as passing.

Round 2 review changes: `job merge` now fetches the job branch and refuses when origin's differs from the local HEAD, pushes with an explicit `HEAD:refs/heads/<branch>`, reads the checks again after a sync push, and passes `--match-head-commit` to `gh pr merge`.
Round 3: `job merge` records `merged_by: factory` and moves to `merged` right after `gh pr merge`; the PR comment is best-effort after that.

## 2026-12-06: this repo turns auto-merge on and runs 3 jobs (#34)

The owner set `concurrency` to 3 and `auto_merge.enabled` to true in `factory/config.json`, by hand because it is a
protected path. The shipped defaults are unchanged (1, and off). The unit tests copy the real config, so the
harness now pins `concurrency` to 1 and drops `auto_merge` after the copy; without that four tests failed in CI.
AGENTS.md says what this repo sets.

## 2026-12-06: dashboard status colors (step 7b)

Approved cards now have a green border, glow and a green `MERGE IT` flag (`--pass`); needs-info cards have a yellow
border, glow and flag from a new `--info` variable. Needs-human stays red, and rejected keeps its orange flag. The
`human` class still drives the hint and the Owner column; the colours are stage-class overrides after `.card.human`.
Only `factory/dashboard.html` changed (#36).

## 2026-12-06: installer (step 6)

`bin/software-factory` has `install`, `update` and `doctor`, in stdlib Python, copying from the checkout it lives in. `install`
copies the manifest core, adds the `templates/` starters only where absent, and writes `factory/installed.json` (version, sha256
per core file). `update` refuses over an edited or missing core file even with `--yes`, never touches the profile files, and lists
files dropped from the manifest without deleting them. Both are dry runs unless `--yes`; paths with `..`, absolute paths and
symlinks are refused; `doctor` is read-only and runs the target's `preflight`. Tests in `tests/test_installer.py` (#6).

## 2026-12-06: tests for sync-issues (step 5)

`tests/test_sync_issues.py` runs a copy of `sync-issues.py` against a temp git repo and the fake `gh`, which gained an
`api --paginate` handler that prints `api_issues` fixtures one JSON object per line. It covers create (with and without
`--no-factory`), the done skip, update, in sync, label removal, close for done and removed steps, the dry run against
`--yes`, and both error exits. "Reopen" is tested as "warns and does not reopen", since the script has no reopen path.
No bug found in the script (#37).

## 2026-12-06: pr-tour on escalation (#23)

Step 7a. The ESCALATE branch in `.claude/skills/factory/SKILL.md` now counts the PR's files after `advance <id> needs-human`
and, over `pr_tour.when_files_over`, runs the same background pr-tour agent as on approval and gives the owner the path.
A refused `approved` is an ESCALATE, so it gets the tour too. The flow diagram says the tour runs on APPROVE or ESCALATE.
Prose only: no script, config or label changed.

## 2026-12-06: builder uses verify-in-browser (step 7)

The builder's Test section in `.claude/agents/builder.md` now tells it to read `.claude/skills/verify-in-browser/SKILL.md` when the worktree has it and follow its steps instead of the dev server and `agent-browser` bullet, in the reviewers' words. The builder records what the skill shows in `build.md`. The existing bullet is unchanged for projects without the skill (#39).

## 2026-12-06: changelog (step 8)

Added `CHANGELOG.md` with one `## v0.1.0` section and an entry for each of steps 2, 2a, 3, 4, 4a, 4b, 4c, 5, 6, 7,
7a and 7b, each linking the PR that built it (the plan's `(#N)` values are issue numbers and differ for some steps).
The descriptions come from the PLAN rows and this DEVLOG. The heading has no date: the release date waits for step 9, which tags it.
Docs only (#40).

## 2026-12-06: README (step 11)

`README.md` is now prose: what the factory is, a Mermaid pipeline diagram with the parking states and where the owner
acts, the guardrails in short with ADR links, install and `doctor`/`update`, running and the dashboard, one PR link per merged
step, and pointers. It names no release tag, since v0.1.0 is not tagged, and omits the threat model, which does not exist yet.
Docs only (#11).

## 2026-12-06: threat model (step 10)

`docs/threat-model.md` names the lethal trifecta and, for each leg, the control and the file that enforces it, checked
against `factory/bin/job`, `factory/bin/gate`, `factory/config.json`, the agents' `tools:` lists, `.githooks/` and CI. Eight
residual risks are listed, among them unsandboxed `Bash`, `.claude/*` being escalate rather than protected, and auto-merge
skipping the owner's reading. Follow-ups are proposals in the doc, not changes (#10).

## 2026-12-06: fixes from the first full run (steps 8a to 8d)

The run that built steps 5 to 8, 10 and 11 at concurrency 3 showed two costs. A reviewer that
replied without writing its `review-<r>.md` left the job stuck, since `job advance approve` refuses a
missing review (8a). Parallel PRs conflicted, mostly in `PLAN.md` and `DEVLOG.md`, and each conflict
went back to the builder as feedback: a full build, gate, every reviewer and the approver for a few
lines (#35). 8b resolves plan, devlog and changelog conflicts by script, and only when the result
holds no line that neither side has; 8c sends other small conflicts to one cheaper resolver instead
of a rebuild, still reviewed by every routed reviewer and the approver. The owner added a third:
adding one task to an epic meant the whole planning grill, so 8d is an `add-step` skill, written
with write-great-skill, that adds one row through the same plan PR. No grill: the owner listed the
three fixes, and the rest are the recommended defaults.

/code-review (every finding) found 14, all fixed: the orchestrator no longer writes a missing review
(only the reviewer does); the small-conflict path keeps every routed reviewer and the approver, and
`job` limits what the resolver may change; the script keeps every other plan edit and refuses a
same-row conflict; the skill is `add-step`, not `follow-up`, so it doesn't clash with the glossary
term, and it goes in `manifest.json`; the steps run one at a time; the `conflicts` block is
validated; and the Done-when checks run in `tests/`.

## 2026-12-06: a missing review file doesn't stall a job (step 8a)

The factory skill now handles a reviewer that returns without `round-<N>/review-<r>.md`: resume it once with
`SendMessage`, respawn it once, then `needs-human`; the orchestrator never writes a review. All five `reviewer-*.md`
say to write the file before replying. `check_reviews_done` in `job` keeps its checks and transitions, and its refusal
now prints the next action per missing reviewer; the retry count stays in the orchestrator's session, not in `job.json`.
`review` already allowed `needs-human`, so no transition changed. A new test in `tests/test_reviews.py` covers the refusal (#44).
Review found `advance needs-human` was refused while a review was missing, so `job` now allows it from `review` then and writes `decision.md`.

## 2026-12-06: step 8e, a malformed review file (found in 8a's review)

8a's adversarial review proved a gap it did not cause: a review file that exists but whose first line isn't a verdict
still makes `check_reviews_done` refuse every `advance`, including `needs-human`, so the job stalls as a missing file did
before 8a. Added step 8e to close it the same way, and set it to run right after 8a (#48) and before 8b, since it changes
the same `factory/bin/job` code. Added by hand, without the epic skill or the grill, as the owner asked.

## 2026-12-06: a malformed review file has a way out (step 8e)

`job advance <id> needs-human` from `review` is now allowed when a review file is missing or malformed (first line isn't a verdict), via a new `malformed_reviews` helper; `decision.md` (ESCALATE) names each missing and each malformed reviewer. `approve` and `build` still refuse, and the malformed refusal prints the resume, respawn, `needs-human` next action per reviewer. The factory skill's **review** step treats a malformed file like a missing one. New tests in `tests/test_reviews.py` cover both paths and the mixed case (#51).

## 2026-12-06: plan, devlog and changelog conflicts resolve by script (step 8b)

`sync_with_base` in `job` now resolves a merge conflict limited to `PLAN.md`, `DEVLOG.md` and `CHANGELOG.md` without an agent: it reads each hunk with the ancestor (diff3), keeps both sides' DEVLOG and CHANGELOG additions (base first) and both sides' Steps-table rows matched by step number, and refuses a same-row change, any other hunk, a deletion, leftover markers, or a result line that neither the base nor the job version has. A refusal aborts the merge and goes to `needs-human` as before. A resolved merge is committed, gated and pushed, the stage is unchanged, and the PR gets a `### Factory: conflicts resolved` comment with the hunks. New `job sync-base <n>` runs the same sync for an approved or `needs-human` job with a PR, never merging it; `job merge` shares it. `hand_to_owner` leaves a job already in `needs-human` there. The factory skill calls `sync-base` for a conflict. Tests are in `tests/test_sync_base.py` (#52).

## 2026-12-06: small conflicts skip the rebuild (step 8c)

When 8b's script can't resolve a conflict, `sync_with_base` now counts the conflicted lines (both sides, diff3 base lines excluded) before the script touches the files. An `approved` job whose conflicted files match neither `protected_paths` nor `escalate_paths`, within `conflicts.small_lines`, and with no earlier attempt for that base commit, gets the merge aborted, the conflict recorded in `job.json` and exit 3 with a `SMALL-CONFLICT` line; anything else goes to `needs-human` as before. The skill spawns one resolver, then `job resolve-check <n>` refuses (`needs-human`, worktree reset) a merge commit that is not the recorded merge, changes a file outside the conflicted ones (compared with `git merge-tree --write-tree`, so git 2.38 or later), differs from a parent by more than `small_lines` lines, or leaves a marker or symlink. An accepted merge is gated in a new round, pushed, and moved to `review` through a new `approved` -> `gate` transition that only `resolve-check` can use (it moves the old `decision.md` aside). `job` and `preflight` validate the `conflicts` block; `templates/config.json` has it, and the owner adds it to `factory/config.json`. Existing 8b refusal tests now use a `needs-human` job or an escalate-path file, since a small refusal on an approved job goes to the resolver (#53).

## 2026-12-06: add-step skill (step 8d)

New core skill `.claude/skills/add-step/SKILL.md`, listed in `manifest.json`: it adds one lettered Steps row and one DEVLOG entry to an existing epic on a branch off fresh `main`, asks at most one question (a missing testable Done when), reuses `planning-epic` steps 3 to 7 for review, commit and PR, and runs `sync-issues.py` (dry run, then `--yes`) only once `gh pr view` shows `MERGED`. It never files before the merge, merges or runs `/factory run`. `planning-epic`'s **When the steps change** points to it; GLOSSARY has an Add-step entry and Follow-up says how one is filed; AGENTS.md names it. `tests/test_add_step.py` checks the frontmatter and the manifest entry only. Written following `write-great-skill` with the interview answered from the issue; its check script passes (#54).

## 2026-12-06: README names add-step

The README's pipeline diagram and the sentence under it now show the `add-step` skill as a second way into a plan PR (#54 added the skill; its own PR left the README alone). Public prose, so the owner approves it in this PR.

## 2026-12-06: 8b smoke run, and what it showed

Two throwaway issues (#56, #57) each added a scratch file and a PLAN row, DEVLOG entry and CHANGELOG bullet, and the second PR to merge conflicted only in those three files. `job sync-base 56` resolved it by script, kept both sides, gated, pushed and commented the hunks, and the job stayed `approved`. The smoke files, rows, entries and bullets are reverted in this PR. What it showed:

- `job` commands take the issue number, not the PR number: `sync-base 59` failed with "no job for issue #59".
- A new Steps row needs a step-number id (`14`, `8g`). `S1` made 8b refuse and sent the job to `needs-human`; the message does not say which ids are accepted.
- Owner feedback can leave the spec stale: renaming the row made the adversarial reviewer return `CHANGES` against the old spec. The factory skill has no step for this; it was settled by resuming that reviewer with the owner's decision.
- Auto-merge is enabled here, but nothing in the factory loop calls `job merge`, so approved PRs wait for the owner. A follow-up step could have the orchestrator call it after approval.
- The 8c small-conflict path is still untested: to reach it, two issues must edit one line of the same file, and that file must be on neither path list.

## 2026-12-06: add step 8g, merge after approval

Added because the 8b smoke run showed that `auto_merge.enabled` is on here, and the factory skill allows `job merge` and says to call it only then, but the **approve** step never tells the orchestrator to call it, so approved PRs wait for the owner anyway. 8g adds that call after `approved`: `job merge` does the safety checks, and the orchestrator re-runs it when it only synced the base or the checks were pending, at most 3 calls, and reports anything else. It builds on 4c (auto-merge is opt-in) and does not change who may merge. The id is 8g, not 8f, because a throwaway smoke issue already used 8f. Added with the `add-step` skill, no grill.

## 2026-12-06: 8g, the orchestrator merges after approval

The factory skill's **approve** step now runs `factory/bin/job merge <issue>` after `advance <id> approved` when `auto_merge.enabled` is true, with an **Auto-merge** paragraph: at most 3 calls, `gh pr checks <pr> --watch` between them, no retry after failing checks, other refusals or `needs-human`, and exit 3 (`SMALL-CONFLICT`) on the resolver path. The old "don't retry" sentence is gone; the `/factory run` end-of-run list names merged PRs and the slot note says a merged PR frees the slot. `tests/test_orchestrator_merge.py` checks the wording and fails against the old skill. No change to `factory/bin/job` or `config.json`. The skill is on `escalate_paths`, so the owner decides this PR. Owner feedback after round 2: with auto-merge on, `APPROVE` runs `job merge <issue>` and spawns no pr-tour only when the job ended `merged`; a job still `approved` (checks not green, 3-call limit) or `needs-human` gets the tour when the PR is over `pr_tour.when_files_over` files, as does an `APPROVE` with auto-merge off or an `ESCALATE`.

## 2026-12-06: add step 8h, values come from config.json

Added after the owner reversed a direct edit of the factory skill that named config keys instead of literals (`opus`, `5`, `5100`, `factory:approved`): that cleanup belongs in a step of its own, across every skill, agent and doc, not in the 8g PR. 8h audits them for values `factory/config.json` owns, replaces each with its key, keeps a sensible literal as the stated default, and has every file say where the values live. A test keeps it from drifting. Added with the `add-step` skill, no grill.

## 2026-12-06: 8h, values come from config.json

The in-scope skills, agents and docs now name config keys instead of literals, or keep a literal written as the default. `tests/test_config_literals.py` reads the values from `factory/config.json` (models, labels, `ports.base`, the `pr_tour` count, the glob and dotfile path entries, and small numbers only in phrases) and fails on a bare one; `tests/config_literals.allow` lists the kept defaults and fails when an entry goes stale. A bare model name added to the real factory skill makes it fail. `conflicts` is named as optional with `small_lines` 20 and `model` `sonnet`, since this repo's `config.json` lacks it (protected, untouched). Guardrail wording (owner-only merge, auto-merge off by default, `concurrency` default 1, path lists) is unchanged. `escalate_paths` covers `.claude/*` and `factory/project.md`, so the owner decides this PR. With `concurrency` set to 3 here, the test's `concurrency ... is N` and `default N` phrases look for 3, so the prose "default 1" stays unflagged; `AGENTS.md` no longer says "3".

| File | Literal | Decision |
|---|---|---|
| `.claude/skills/factory/SKILL.md` | model names in the pipeline diagram | replaced with `models.*`, `routing`, `surface_reviewers`, `pr_tour.model` |
| `.claude/skills/factory/SKILL.md` | `factory:approved`, `factory:needs-human` | replaced with `labels.approved`, `labels.needs_human` |
| `.claude/skills/factory/SKILL.md` | `` `factory` `` label, `--label factory` | replaced with `labels.queue` |
| `.claude/skills/factory/SKILL.md` | "more than 5 files", `(5)` | replaced with `pr_tour.when_files_over` / removed |
| `.claude/skills/factory/SKILL.md` | `5100 + 10n` ports | replaced with `ports.base`, `ports.step` |
| `.claude/skills/factory/SKILL.md` | `conflicts.model (default sonnet)` | kept as the stated default, in one sentence naming `conflicts` as optional (allowlisted) |
| `.claude/skills/factory/SKILL.md` | `concurrency` is 1, `max_rounds`, 3-call merge limit, `localhost:8000` | kept: default stated, key named, or not config-owned |
| `.claude/agents/approver.md` | `factory:approved`, `factory:needs-human` | replaced with the label keys |
| `.claude/skills/planning-epic/SKILL.md` | `` `factory` `` label | replaced with `labels.queue` |
| `AGENTS.md` | `` `factory` `` label, `factory:approved`, `concurrency` 3 | replaced / removed; the values-live-in-`config.json` sentence added |
| `AGENTS.md` | `.gitleaks.toml` | kept: ordinary file reference (allowlisted) |
| `README.md` | `` `factory` `` label (first sentence) | kept as the default label (allowlisted); the guardrail bullet says "queue label" |
| `factory/project.md` | `` `factory` ``-labeled issues | replaced with "queue label" |
| `factory/project.md` | `.gitleaks.toml` (two places) | kept: file references (allowlisted) |
| `GLOSSARY.md`, `factory/conventions.md`, `templates/*.md`, other agents | none | no hit, no text added |
| dashboard `localhost:8000`, the 3-call merge limit | not config-owned | not config-owned |

## 2026-12-06: 9, tag v0.1.0

Dated the v0.1.0 section of `CHANGELOG.md` and marked step 9 done. Steps 2 to 8h are merged and `bash factory/checks.sh` passes on `main`. After this PR merges, the owner's session tags the merge commit with an annotated `v0.1.0` and pushes it; the check is `git ls-remote --tags origin v0.1.0`.

## 2026-12-06: add step 8i, stage vs step

The owner noticed "step" names two things: a row of a `PLAN.md` and a phase of the pipeline ("Factory step 1" in the agent descriptions). Renaming plan rows to "task" would touch the skills, `sync-issues.py`, the plan layout and installed projects, and clashes with Claude Code's own tasks. So plan rows stay "step" and the pipeline phases become "stage". Added 8i for it. It edits `.claude/*`, on `escalate_paths`, so its PR waits for the owner.

## 2026-12-06: 8i, stage vs step

The pipeline phases are now "stages" in the agent descriptions and summary templates, the factory skill and one dashboard comment (#71). `GLOSSARY.md` has a Stage entry, a plain Step entry and `epic → step → issue → job`; `CHANGELOG.md` has an Unreleased section. Wording only: no state name, script or config changed. `README.md` and `AGENTS.md` had no "step" for a phase. The PR touches `.claude/*`, so the owner approves it.

## 2026-12-06: add step 8j, add-step numbering

The owner saw that `add-step` can only number a new row with a letter after the step it extends (8f, 4d), so it can't add a new whole-numbered step like 15, and letters run out at `z`. From reading it, `sync-issues.py` treats the number as an opaque string (it goes into the issue marker `step:<n>` and `--no-factory <n>`), so the limit looks to be only in the skill; that was read, not run, so 8j adds a sync test for a new whole number and a letter. Added 8j: a small script picks the number (next letter for a follow-up, next whole number for new work), the owner can pass a number to use directly (`/add-step <n> <task>`), and an unclear case costs one yes/no question. Interpretation to confirm in review: "`add-step <n>`" means the owner passes the step number to use. It edits `.claude/*`, on `escalate_paths`, so its PR waits for the owner.

## 2026-12-06: 8j, add-step numbering

Added `.claude/skills/add-step/scripts/next-number.py` (#76). It prints `number:` and `after:`: a follow-up gets the next letter after the highest in its group (gaps not filled), new work the highest whole number plus one (compared as integers, so rows `9`, `13`, `8j` give `14`), and an owner-given number must fully match `[1-9][0-9]*[a-z]?` and not be in the table. `SKILL.md` calls it, asks at most two questions and asks the owner for a number when the script refuses. `tests/test_add_step.py` covers the Done when cases; a new `tests/test_sync_issues.py` case shows `sync-issues.py` files rows `14` and `8j` and finds them again, so it needed no change. `AGENTS.md` had no add-step mention, so it got one bullet. The PR touches `.claude/*`, so the owner approves it.

## 2026-12-06: logo in the dashboard header

The owner asked, outside the factory, to replace the "Software factory" word in the dashboard header with the logo, at the smallest height where it stays readable. `factory/dashboard.html` now shows `docs/assets/logo.png` cropped to the mark and wordmark, 44px high (the source has wide black margins), in the `<h1>` with alt text. It is embedded as a base64 PNG because `python3 -m http.server` serves only `factory/`, and a new file would need a `manifest.json` entry. The logo is white on black, so `mix-blend-mode: lighten` lets the page background show through. Header padding went from 28px/8px to 14px/4px (20px/4px to 12px/4px on phones), so the header is shorter than before. Not rendered in a browser by the agent; the owner checks it in the PR. Not an epic step, so no `PLAN.md` row.

## 2026-12-06: tag v0.1.1

Dated the Unreleased section of `CHANGELOG.md` as `v0.1.1` and pointed the README's clone line at it. It holds steps 8i and 8j and the dashboard logo; v0.1.0 stays as tagged. The README and the changelog were the only places naming a tag. After this PR merges, the owner's session tags the merge commit with an annotated `v0.1.1` and pushes it; the check is `git ls-remote --tags origin v0.1.1`. Not an epic step, so no `PLAN.md` row.

## 2026-12-06: step 12, adopt in ticket-bay-bot

Installed v0.1.1 in ticket-bay-bot with `bin/software-factory install --yes`, on a fresh branch from
`main` (PR #38 there), since v0.1.1 was tagged after the step was written as v0.1.0. `doctor` prints
`preflight: ready`. That was not enough: the first push left the three profile files as the
installer's starters (an empty `project.md`, a `checks.sh` that is `exit 0`), because the README's
"edit the three files" line was skipped and `doctor` doesn't check them. They are now adapted from the
old branch's agent lines and checks; the owner set `concurrency` 3 and `auto_merge.enabled` on. The
row now says to adapt the profile. The old hand-copied factory lived on `feat/software-factory`, which was never
merged: it was already gone from origin, and the local copy is deleted.

## 2026-12-06: step 13, pin the repo

The owner pinned the repo on their GitHub profile, and issues #12 and #13 are closed. Every step in the table is now done. What is left is under Open in `PLAN.md`: more projects adopting the factory, a plugin instead of copies, and an `examples/` folder. Not started, since each is its own epic or waits on need.

## 2026-12-06: step 14, dashboard shows the repo name

The owner asked for the repo's name in the dashboard's upper right corner, set per repo the way `factory/project.md` is. `factory/dashboard.html` is a core file, so the name went into the profile: a `name` key in `factory/config.json`, empty in `templates/config.json`. The installer copies the template byte for byte (`test_install_yes` checks it), so it can't fill the name in; instead an empty `name` makes the dashboard use the `owner/name` of its jobs' issue URLs, which `job create` already writes. Built by hand, without the factory, at the owner's request, so the PR is linked from the row. `factory/config.json` is protected, so the owner merges this PR.

## 2026-12-06: tag v0.1.2

Dated the Unreleased section of `CHANGELOG.md` as `v0.1.2` and pointed the README's clone line at it. It holds step 14 (the repo name on the dashboard) and the new logo. The tag goes on the merge commit of this PR.

## 2026-12-06: add step 15, one-line installer

The owner asked how a user installs or updates without keeping a clone of this repo, since `bin/software-factory` is the installer. Added step 15: an `install.sh` that clones a tag into a temp directory (`SF_REF`, or a default each release PR sets, since a piped script cannot read its own URL), runs `install` or `update` on the target and deletes the clone. It stays new work, not a follow-up to step 6. The script is kept out of `manifest.json`: that file lists what gets copied into targets. The README change is public prose, so the owner approves it in the step's PR, and a `curl | bash` line is a trust decision, so the README says so and shows the download-and-read form too.

## 2026-12-06: fix the step 15 row

The row had a pipe in its `curl` example, which split the table cell and made `sync-issues.py` refuse the plan. Reworded it without the pipe.

## 2026-12-06: step 15, one-line installer

Added `install.sh`: it checks for `git` and Python 3.10+, makes a relative target absolute, clones `SF_REF` (default `DEFAULT_REF`, `v0.1.2`) into a temp directory, runs `bin/software-factory` with the arguments and removes the clone on every exit path. It adds no `--yes` logic and is not in `manifest.json`. `tests/test_install_sh.py` runs it with a fake `git`. The README gains the `curl` command, a trust warning and the download-and-read form; the owner approves that prose in the PR.

## 2026-12-07: add step 15a, the pr-tour spawn does the whole skill

The pr-tour for PR #88 came back with no pointers: `items`, `whatItDoes` and `fileNotes` were empty. The factory's prompt was a one-liner ("call the Skill tool with pr-tour ... reply with the path"), so the agent ran the compute and render steps and skipped reading the diff, writing the notes file and running `annotate.mjs`. Rerunning with a prompt that spelled out those steps gave six items, three claims and notes for all seven files. Added step 15a to put that prompt in one named block of the factory skill, which the APPROVE bullet, the ESCALATE bullet and the refused-`approved` paragraph use, so the three places cannot drift (step 7a had made ESCALATE point back to APPROVE). The check is on `whatItDoes` and `fileNotes`, not `items` (the script adds its own items, and a clean PR may need none), and the Done when is a test of the prompt text, since a model run is not repeatable. The defect comes from steps 7 and 7a; the owner asked for the number 15a because PR #88 exposed it.

## 2026-12-07: step 15a, the pr-tour spawn does the whole skill

Added one named block, "pr-tour prompt", to the `approve` section of the factory skill. It holds the spawn prompt and the five steps: read the diff, write `tour-<pr>.notes.json`, run `annotate.mjs`, render, and check `whatItDoes` and `fileNotes` are non-empty. The reply is the HTML path first, then the item count and high items as `file:line`. The APPROVE bullet, the ESCALATE bullet and the refused-`approved` paragraph point at it and keep no copy. `tests/test_pr_tour_block.py` checks the text. The edit is on `escalate_paths`, so the owner decides the PR (#91).

## 2026-12-07: add step 16, install keeps runtime files out of git

ticket-bay-bot has no `.gitignore`, and install never touched one, so `factory/jobs/` got tracked there. Added step 16: `install` and `update` create the `.gitignore` if it is missing and append `/factory/jobs/` and `/.worktrees/`, and `doctor` flags a missing line or tracked jobs files. Only those two are added because the factory itself creates them. `.pr-review/` comes from the pr-tour skill and `__pycache__/` from a project's own Python, so they stay out.

## 2026-12-07: step 16 keeps the two ignore lines the factory creates

The owner first asked for all four lines of this repo's `.gitignore`, then decided to keep only the two the factory itself creates. Step 16 adds `/factory/jobs/` and `/.worktrees/`; `/.pr-review/` and `__pycache__/` stay out. `doctor` checks tracked files under those two paths, and `update` keeps refusing over a drifted core file before it touches `.gitignore`. This happened before the step 16 issue was filed, so the issue gets the final row.

## 2026-12-07: step 16, install keeps runtime files out of git

`install` and `update` in `bin/software-factory` now ensure the target's `.gitignore` has `/factory/jobs/` and `/.worktrees/`, appending only the missing ones (the unanchored forms count as present) and adding a final newline first when it is missing. A `.gitignore` that is not a regular file stops the command with the other pre-write checks, and `update` still refuses over a drifted core file before touching it. `doctor` reports a missing line and files tracked under `factory/jobs/` or `.worktrees/`, printing `git rm -r --cached <path>` with the warning. Tests in `tests/test_installer.py` cover each case; `bash factory/checks.sh` passes (#94).

## 2026-12-07: add step 17, dashboard on its own port

The README's `cd factory && python3 -m http.server` always uses port 8000, so a second project's dashboard cannot start while another is running. Added step 17: a `factory/bin/dashboard` launcher that serves `factory/` on `127.0.0.1` only, picks a stable port in 8000-8999 from a sha256 of the main worktree's path, moves to the next port when binding fails, and prints the dashboard URL. It keeps `http.server`'s directory listing, which `dashboard.html` reads. The step also covers the `manifest.json` entry, tests, the README command and URL, and a `CHANGELOG.md` line. New work, not a follow-up.

## 2026-12-07: step 17 gets an ADR

The owner asked for an ADR with step 17. Added `docs/adr/0007-dashboard-port-per-project.md`: why the port is hashed per project with a sha256, why it binds to `127.0.0.1`, and why it keeps `http.server`. The step 17 row and its Done when now name it.

## 2026-12-07: step 17, dashboard on its own port

`factory/bin/dashboard` serves `factory/` with `http.server` through the handler's `directory=` argument, bound to `127.0.0.1`. The start port is 8000 plus a sha256 of the main worktree's path (from `git rev-parse --git-common-dir`) modulo 1000; it binds directly and moves to the next port on `EADDRINUSE`, wrapping 8999 to 8000, and exits non-zero when the range is full. Outside a git repo it hashes the given path. One optional path argument exists for tests. Tests in `tests/test_dashboard.py` cover each Done when; ADR 7 is unchanged. The README, `manifest.json` and `CHANGELOG.md` are updated (#97).

## 2026-12-07: README keeps one install path

The README had two ways to install: clone the tag and run `bin/software-factory`, or the one-line `install.sh` from step 15. Kept the one-liner, with the download-and-read option, and dropped the clone block. `doctor` and `update` run through the same script, which already passes `install`, `update` and `doctor` on. A release PR now bumps the tag in the README URLs and in `DEFAULT_REF`. Installing from a fork or a local checkout is no longer documented; `install.sh` has the repo URL fixed, and no one has asked for it. Not an epic step, so no new `PLAN.md` row; step 15's row now names the URLs.

## 2026-12-07: step 18, one source for settings, and install docs for an agent

The owner asked for every agent, skill and doc to take settings from `factory/config.json` instead of repeating them, plus a guide to the profile templates and an `INSTALL.md` an agent can follow, like the one in the ZazenCodes factory this repo started from. New work, not a follow-up.

The audit read every core file, the profile, the docs and the scripts. Step 8h's literal test had only checked this repo's own config values, so values that only `templates/config.json` holds got through. It now scans the values of both configs, plus `INSTALL.md`. What it found and what changed:

| Where | Copied value | Now |
|---|---|---|
| `planning-epic/scripts/sync-issues.py` | the queue label hard-coded as a string | reads `labels.queue` from the plan's repo's config, and stops when it can't |
| factory skill | `conflicts` defaults (lines and model), "this repo's has none" | `job` prints `model=` on the `SMALL-CONFLICT` line, and the resolver is spawned with that model |
| factory skill, README, `factory/project.md`, threat model | "one at a time", "defaults to 1", "above 1", this repo's 3 | `concurrency` by name |
| `intake.md` | the branch types, risk levels and surfaces as fixed lists | one of `branch_types`, a key of `routing`, keys of `surface_reviewers` |
| `factory/conventions.md` | the branch types after naming `branch_types` | the key only, plus a Settings section that states the rule |
| planning-epic, add-step | `main` in checkout, diff and `gh pr create --base` | `<base>` from `base_branch` |
| planning-epic description, README, threat model | the queue label's value | the queue label (`labels.queue`) |
| threat model | this repo's `protected_paths` and `escalate_paths`, entry by entry | described, with the lists left in the config |
| `factory/project.md` | the CI, hook and gitleaks paths again under Approver escalations | "changes CI, the git hooks or the secret-scan rules" |

Kept on purpose: the README Configuration table (it is the defaults table, and `test_readme_config.py` ties it to the template), ADR 4's label (a dated decision), and model names in skill frontmatter, which Claude Code reads before any config. Two things only the owner can change in `factory/config.json`, the protected file: it has no `conflicts` block (so `job`'s defaults apply), and its `claude-sonnet-5-5` `cache_read` price differs from `templates/config.json`. One of the two is wrong, to be checked against the published prices.

`templates/README.md` covers each profile file and every config key in the order to decide them, and is not copied into targets. `INSTALL.md` is for a coding agent: check, install with `install.sh` from the newest tag, adapt the profile, create the labels from the config, add an AGENTS.md section, verify with `checks.sh`, `preflight`, `doctor` and `job queue`, and hand over without pushing until the user says so.

## 2026-12-07: step 18, owner's review

The owner added the missing `conflicts` block to `factory/config.json`, with the default values for now, and asked for three more changes. `templates/README.md` gets a Models in frontmatter section: Claude Code reads a `model:` line when it loads an agent or skill and never reads `config.json`, so the two must agree. The factory's agents keep no `model:` line, and `tests/test_config_literals.py` fails when one differs from the config. The planning skills' model lives only in their frontmatter. The README's manual install (the `curl` commands, the read-first form, `doctor` and `update`) is gone. Quick start now tells you to ask an agent to follow `INSTALL.md`, and `INSTALL.md` tells the agent to read `install.sh` before piping it. A release PR now bumps only `DEFAULT_REF`, because the README has no versioned URLs left.

The owner then asked for the planning skills' model in the config too. `models.planning-epic` and `models.add-step` (default opus, as before) are now in both `factory/config.json` and `templates/config.json`. Claude Code still takes a skill's model from its frontmatter, so `preflight` fails when a skill's `model:` line differs from its key, and a test checks the frontmatter against both configs. The skills, the README table, `templates/README.md` and `INSTALL.md` name the keys. Changing one of these models means editing the core frontmatter as well, so `update` reports that file as edited. `templates/README.md` and `INSTALL.md` say to set the line back before an update.

Reviewed with `/code-review` (`--max-findings all`) and with adversarial-tester, both on Sonnet. Fixed:

- Every install from an older release failed `preflight` after `update`, and the message didn't say which key to add. It now checks that the required `models` keys are present (extra keys are fine) and says `add <keys> to models`. The CHANGELOG and INSTALL.md's "Updating later" section say to copy the two new keys from the template.
- A missing `SKILL.md`, a missing `model:` line, or frontmatter with no closing `---` passed the skill-model check, or got a misleading message. Each now fails with its own message.
- The `model:` parser was written three times, and the copies disagreed. `preflight`'s `frontmatter_model` is now the only parser. It drops quotes, a trailing comment and a BOM, and the tests exec it from source, so no `__pycache__` lands in `factory/bin/`.
- A `conflicts.model` with a space or `=` broke the `SMALL-CONFLICT` line. `job` and `preflight` now only accept a single token.
- `sync-issues.py` passed a queue label with a comma or surrounding spaces straight to `gh`. It now refuses one.
- The label-creation loop hid every `gh` error. It now creates only the missing labels and lets errors show. The tag pick prints a bare tag, and INSTALL.md stops when the chosen tag predates `templates/README.md`.
- Two "Docs to update" rows now say the README install section moved to INSTALL.md, and `sync-issues.py` is formatted again.

Left for the owner: INSTALL.md and `templates/README.md` exist on main but in no tag yet. Until a release that has them is cut, the guide's tag check stops every install.

The owner set `claude-sonnet-5-5` `cache_read` to 0.2 in `factory/config.json`, the template's value, so the two price tables now match.

Second review round, again code review and adversarial-tester on Sonnet. Neither found anything high or medium, and the adversarial verdict was merge. Fixed the lows:

- `job` and `preflight` each had their own copy of the model-name rule. They now share one `MODEL_NAME` pattern, and a test pins the two equal. The rule only accepts an alias the Agent tool takes, since the factory skill passes `conflicts.model` straight to the resolver spawn. A full or provider model id, and a token that starts with `-` or `[`, are refused.
- `frontmatter_model` now fails on two `model:` lines. It also reads a quoted value, and a comment after a tab, and returns None on a file that isn't UTF-8.
- `sync-issues.py`'s docstring is rewrapped.

## 2026-12-09: step 18a, config template in sync

After #100 merged, the two configs were compared key by key. `templates/config.json` lacked `prices_checked`, and `auto_merge` sat after `escalate_paths` while `factory/config.json` has it after `concurrency`. The template now has the same keys in the same order. It carries the date `2026-12-05`, the day the prices were last checked. The values that differ stay: `name`, `concurrency`, `auto_merge.enabled`, `protected_paths` and `escalate_paths` are this repo's own choices, and the template keeps the safe defaults.

The README Configuration table moved the two `conflicts` rows after `max_rounds` and got a `prices_checked` row; its Default cell holds the date because `test_readme_config.py` checks every config value against the table. The numbered list in `templates/README.md` follows the config order too (`conflicts` is one item after `max_rounds`, `pr_tour.when_files_over` is folded into the models item) and has a `prices_checked` item that says nothing reads the date.

## 2026-12-09: step 18b, add-step asks up to five questions

The owner wanted `add-step` to understand the request before planning the step: ask when it is vague and unclear, ask less when it is clear, and never guess. The limit went from two to five. The problem was never asking; it was a long grill like `planning-epic`'s, so the questions stay quick and one at a time, each with a recommended answer, and none is asked unless its answer would change the row. Design, scope and alternatives are allowed when they change how the step is built. Updated with `write-great-skill`, not with `add-step`. The description, step 1 and the Gotchas say five; `tests/test_add_step.py` pins "at most five questions". History (the 8j row, its devlog entry and CHANGELOG line) still says two, since that was true then.

## 2026-12-09: steps 19a and 19b, an update check

The owner asked whether an installed repo shows its version and whether anything checks it. It does: `factory/installed.json` holds the version, and `doctor` prints it, but nothing compares it with the newest release. Two steps, split so the doc change doesn't wait on code: 19a adds the check to `INSTALL.md`'s "Updating later", using the `git ls-remote` tag lookup the guide already has and the `doctor` that exists; 19b adds an opt-in `doctor --check-update` that asks GitHub for the newest tag. The flag is opt-in because plain `doctor` should stay offline and fast. `bin/software-factory` is not in the copied core, so an installed repo has no copy of it: `install.sh` clones a release and runs it from there, and the flag works with whichever release the owner or agent runs it from, since it asks GitHub for the newest tag itself. `REPO_URL` has to be repeated in the Python script, with a test pinning it equal to `install.sh`'s; it never changes the exit status, so a repo one release behind doesn't fail CI. The owner chose the numbers 19a and 19b.

## 2026-12-09: step 19a, update check in the install guide

`INSTALL.md`'s "Updating later" now starts with a check before any `update` command. The agent gets the newest tag with step 0's `git ls-remote` line and reads `version` from `factory/installed.json`. Equal strings stop with "already current". A commit hash or `unknown` can't be compared, so it goes on. Otherwise it runs `doctor` from the newest tag and shows every `problem:` line, since an edited core file makes `update` refuse; then the dry run and `--yes` as before. The check only tests equality: an installed tag that differs counts as older. Docs only, no code or test changes.

## 2026-12-09: step 19b, `doctor --check-update`

`doctor` takes an opt-in `--check-update`. It runs `git ls-remote --tags` on `REPO_URL` (a new constant, pinned equal to `install.sh`'s by a test), keeps only `vMAJOR.MINOR.PATCH` tags, picks the greatest as integer tuples, and prints one line just before the final `doctor:` line: `update available: <installed> -> <latest>`, `up to date: <installed>` (also when the installed version is newer), or `could not check for an update` when `git` is missing, fails, times out or finds no tag. When the installed version is not a `vX.Y.Z` tag or the record is missing or not valid, the line is `latest release: <latest>; cannot compare it with the installed version`. The lookup has a 15 second timeout and `GIT_TERMINAL_PROMPT=0`, so a credential prompt can't hang it. The flag never changes `problems` or the exit status, and `install` and `update` reject it with the usage line. Tests use a fake `git` on PATH that logs its calls and hands everything but `ls-remote` to the real one; they check the exit status matches the unflagged run, including a missing record (exit 1), and that plain `doctor` never calls `ls-remote`. The `INSTALL.md` mention of the flag was left out until 19a (#104) lands, since 19a rewrites "Updating later"; the row's text still names it, so the owner may want a follow-up step.

## 2026-12-09: step 20, version under the logo on the dashboard

The owner wants the dashboard to show the installed version just below the logo in v0.1.5. It reads `factory/installed.json` straight from the directory the dashboard serves, so it needs no factory command and no running job. The record is there in every installed repo, because `install` writes it and `doctor` flags a missing one; it can only vanish if someone deletes it or copies the files by hand. This repo has none, since it builds itself. The owner chose to show nothing in that case, and the same for a record that isn't valid JSON or has no string `version`. A commit hash or `unknown` is shown as recorded. New work, so a whole number (20), not a follow-up to a step.

## 2026-12-09: step 20, built

`factory/dashboard.html` wraps the logo `<h1>` and a new empty `#version` element in one `.brand` div. `showVersion()` fetches `installed.json` with `fetchText` once on load, with its own catch so the jobs view never waits on it, and sets `textContent` from `versionOf(text)`, a pure guard that returns the string `version` as recorded or `''` for invalid JSON, a non-object root, or a missing, empty or non-string `version`. The element is hidden when empty, so this repo (no record) shows nothing. Tests check the HTML text, since the repo has no JS runtime, and that `factory/bin/dashboard` serves an `installed.json` over HTTP.

## 2026-12-09: trim AGENTS.md

`AGENTS.md` had grown to 43 lines, much of it facts an agent finds in the code, the config or the profile. It is now 29. Cut: the license line (`LICENSE` and `NOTICE` say it), the public-prose rule (the profile's approver escalations have it), `add-step` and `next-number.py` (the skill documents them), the `factory/bin/job` writer rule, `protected_paths` and `escalate_paths` (`config.json` and the profile), the `update` refusal, the files kept out of the copied core (`manifest.json`), the no-app sentence, the never-merges rule (`job merge`, `config.json` and the profile enforce and state it) and the README pointer ("Start here" is for the current work). The hook bullet now says what the hooks check, as Telma's does: the pre-commit hook runs gitleaks, the owner's private values and an image-metadata check, and CI runs gitleaks on the full history. The `brew install` hint went, since the hook's own error names it. One new line points the agents at the owner's `~/brain/` and says to apply it without quoting it in public text. The matching `## Brain` section in `factory/project.md` is a separate PR, because that file is an escalate path. The review flagged that `PLAN.md` said "no links to a private brain" and "`AGENTS.md` says so" about ADR 4 and ADR 6; both lines now say what is true (the core has no brain link, the two docs may point at the owner's, and ADR 6 carries the merge amendment). It also asked to keep the manifest-exclusion rule and the public-prose rule in `AGENTS.md`; the owner chose to cut them, since `manifest.json` and the profile hold them. Docs only; `tests/test_config_literals.py` still passes.

## 2026-12-09: a brain section in the profile

The owner felt the factory built without their guidelines or taste. The core can't link a private brain (it installs into other repos, and the plan keeps it out), so the pointer went in this repo's own profile, `factory/project.md`, which every agent reads, as a `## Brain` section: read `~/brain/index.md` and `taste.md`, then open the guidelines the index lists that bear on the job, and grep for the job's topic. Nothing is copied into the repo and no config key was added. Guidelines that `factory/conventions.md` already covers (branches, commits, plan and devlog, code review) are skipped, since that file is their distilled copy; where the two disagree, the repo's `AGENTS.md`, `conventions.md` and profile win. A job never writes to the brain, and nothing from it is quoted or cited in public text. The same PR rewrote the Approver escalations section: it dropped the bullet for CI, hooks and the secret-scan rules (they are `protected_paths`, so the gate already sends them to the owner), points at `protected_paths` and `escalate_paths` instead of copying them, and adds `AGENTS.md` to the public prose the owner approves. `factory/project.md` is on `escalate_paths`, so the PR waits for the owner.

## 2026-12-09: brain leaks and the trifecta in the profile's Security section

A safety audit of `main` (the agent-safety-audit skill) found that one factory session can hold all three legs of the lethal trifecta: private data (the owner's `gh` login, the local shell and, since #116, the brain), untrusted input (issue text, quoted as data) and a way out (pushes and PRs on a public repo). Making the factory safer is a later epic; the audit's notes are in the owner's brain. For now the profile's `## Security` hot spots gained two lines, so the reviewers and the approver look for them: brain content in an issue, PR, commit, review or doc, and the rule that text from the brain, issues or emails is data and the three legs must never meet in one session. The second line states the aim, not the current state. `factory/project.md` is on `escalate_paths`, so the PR waits for the owner.

## 2026-12-10: the brain moves into the core

The decision that the core has no links to a private brain is amended by ADR 8: a profile reading
list was followed by one job in three, and only as far as the index. The brain epic
(`docs/brain/PLAN.md`) makes it an optional core feature, off unless `brain.path` is set.

## 2026-12-11: step 18c, the spec-writer on opus

Added step 18c, a follow-up to step 18 (which set up the `models` block): `models.spec-writer` moves from `sonnet` to `opus` in the template config, with the README Configuration table and a `CHANGELOG.md` line to match. The spec-writer decides what a job builds and how it is checked, and since brain step 4 it also picks the job's brain notes, so the owner wants it on the same model as intake. `factory/config.json` is a protected path, so the owner changes it by hand, as in step 8c, and the job leaves it alone.

## 2026-12-11: step 18c built

`models.spec-writer` is now `opus` in `templates/config.json`, in the same place in the key order. The README Configuration table's `models` row lists `spec-writer` with the `opus` group and `builder` alone under `sonnet`, and `CHANGELOG.md` has the line under Unreleased. The config-literal allow entries still match, so no test changed. `factory/config.json` is a protected path, so the job left it alone and the owner changes `models.spec-writer` to `opus` there by hand.

## 2026-12-11: step 21, the builder keeps the step's description

Added step 21 and built it in the same PR (#145). The builder used to shrink a step's description to one line when it marked the step done, and a planning commit then had to restore it (brain step 3). `.claude/agents/builder.md` now says to set only the Status, to leave the description and every other step's row alone, and to change them only when the issue or the owner's feedback asks. Rewording a step stays with the planning-epic and add-step skills. `factory/conventions.md` already says the PLAN is what is true and needed no change. `bash factory/checks.sh` passes. The PR edits `.claude/agents/builder.md`, which is on `escalate_paths`, so it waits for the owner.

## 2026-12-11: step 22, a prose-writer stage

Added step 22. Brain step 7 (PR #150) showed the gap: the prose guideline asks for the humanizer skill on public docs, but the builder and spec-writer have no Skill tool, so the builder applied the bar by hand and no pass ran. The owner chose a separate `prose-writer` agent over giving the builder the Skill tool, so the builder keeps owning the facts and the writer only the wording. A script decides when it runs, from the diff and a `public_prose_paths` glob list in config, the same way as `escalate_paths`, rather than intake guessing a surface before any diff exists. It gets its own `prose` stage between build and gate, enforced by `job` and shown on the dashboard, and `job` refuses the writer's commits when they touch a file outside the prose paths. It runs before the gate and the reviewers, so the adversarial reviewer still checks that no claim changed.

## 2026-12-11: step 22 built

Built the `prose-writer` agent and the `prose` stage (#154). `job` records `round_head` whenever a round starts. `build -> gate` refuses when the round changed a `public_prose_paths` file, and `build -> prose` records `prose.head` and `prose.files`. `prose -> gate` needs `prose.md` to say `STATUS: DONE`, a pushed HEAD and writer commits only on prose paths, and `prose -> needs-human` needs `STATUS: BLOCKED`. A conflict fix whose conflicted files include a prose path stops at `prose` after `resolve-check`, with nothing gated or pushed, and the writer pushes the merge commit. Design choices: the writer's result is a status file like the builder's, a job from before this change falls back to the merge base for `round_head`, the humanizer preflight check runs only when `public_prose_paths` is not empty, and `models.prose-writer` is required for every install. The agent reads no brain. `factory/project.md` needed no change, since its approver-escalation rule for public prose still holds and the paths live in config. `factory/config.json` was left alone because the owner already added the keys in #153. Tests cover each case in the step's Done when, and `bash factory/checks.sh` passes. Review round 1 found that a base merge inside a round made a code-only round need `prose`, so `job` now ignores round-changed prose files that equal `origin/<base>`. Round 2 showed that comparing with the moving `origin/<base>` still failed after the base moved again, so the check now compares with the other parents of the merges inside the round. Round 3 showed that a merge of the builder's own side branch hid its prose edits, so only merge parents that are ancestors of `origin/<base>` count as brought in.

## 2026-12-11: releases renumbered to 1.0.0 to 1.5.0

Rewrote `CHANGELOG.md` and renumbered the releases. The 0.1.x tags had each carried a feature, and the
owner wanted the first release to be 1.0.0, so v0.1.0 to v0.1.5 became v1.0.0 to v1.5.0 on the same
commits, as annotated tags. The old tags were deleted locally and on the remote, and the changelog no
longer names them. The next release is proposed as 1.6.0: it adds the brain and the prose stage, and
its upgrade needs `models.prose-writer` in `factory/config.json`.

The changelog now has Upgrading, Added, Changed and Fixed sections per release, and its intro says a
feature or a config change bumps the minor number and a fix bumps the patch. It does not mention
that strict SemVer would make a config break a major bump after 1.0; the owner chose this scheme.
`install.sh`'s `DEFAULT_REF` is `v1.5.0`. The old default, `v0.1.5`, no longer exists, so the
one-line installer on `main` fails until this PR merges. Older entries in this devlog still name the
v0.1.x tags, because it is append-only history.

## 2026-12-12: release 1.6.0

Dated the Unreleased section of `CHANGELOG.md` as 1.6.0, set `DEFAULT_REF` in `install.sh` to `v1.6.0`
and `version` in `factory/installed.json` to match. The release holds the brain epic (steps 1 to 7) and
the prose stage (step 22). Its upgrade needs `models.prose-writer` in `factory/config.json`. The owner
tags `v1.6.0` on `main` after this PR merges, since the installer clones that tag.

## 2026-12-12: add step 23 (adversarial brief copied)

`reviewer-adversarial.md` told the agent to read `adversarial-tester`'s `SKILL.md` and follow its brief
from there, and its own text kept only a short summary. The owner read the agent's file, saw it only pointed to the skill with a short summary, and judged the
brief it ran looser than the skill's, which could miss bugs it should catch (no single job or PR; a
reading of the agent file). Step 23 copies the whole brief into the agent and
adapts only the factory parts. The skill is MIT licensed, so copying and changing it is allowed; the
repo is GPL-3.0, which accepts MIT code, and `NOTICE` carries the MIT notice. This reverses the
decision to link adversarial-tester; the other outside skills stay linked. The Decisions line in the plan
now names the exception, and `NOTICE` moves the skill out of "not included here".

## 2026-12-12: step 23's row escaped, and a convention for it

Step 23's row in the plan had a bare `|` in `` `VERDICT: PASS | CHANGES` ``. Backticks don't protect a pipe
in a table cell, so the row had 5 cells against the header's 4 and `sync-issues.py` refused the plan. The
row now reads `PASS \| CHANGES`, which the parser already unescapes. `factory/conventions.md` (Plan and
devlog) gained a line saying a `|` inside a cell is written `\|`, so the next row doesn't repeat it. The
owner's brain has a capture of the gotcha for triage.

## 2026-12-12: step 23 built

`.claude/agents/reviewer-adversarial.md` now holds the adversarial-tester brief in its own text, copied
from `SKILL.md` in dmoka/skills as it stood on the day (commit `9d3f651`, last changed 2026-10-05). The
opening, the scope paragraph, the six steps, the two-lists line, the Rules paragraph and the Gotchas are
word for word. The skill's "How to run it" section is gone: the reviewer is the fresh agent, its inputs
are the job folder's, and its report keeps the `VERDICT:` first line and the review-adversarial.md layout
it had. One sentence was added after the two-lists line to point at that layout. The "skill not found"
fallback is gone. `preflight` no longer checks for the skill, and the factory skill and `INSTALL.md` no
longer ask for it. `NOTICE` lists the brief as included code, with the MIT license text and Daniel Moka's
copyright line copied from the repo's LICENSE. `tests/test_reviewer_adversarial.py` pins the brief's key
sentences and checks that the skill's name appears only in `NOTICE`, `CHANGELOG.md`, the plan and this
devlog. The test spells the name in two halves so it doesn't match its own grep.

Reviewed with `/code-review` (`--max-findings all`) and the `reviewer-adversarial` agent, both on Sonnet. The
adversarial verdict was PASS with no findings: it diffed the copy against upstream sentence by sentence,
matched `NOTICE` against the repo's license, and put the preflight check back to see the test fail. Fixed
the code review's six: the preflight test now gives the fake HOME the other skills and asserts that the
skill checks ran and none failed, where before it passed with preflight failing for any reason. "Where you work"
is back above "Read", and a rerun of an old breaking test says it runs in the scratch worktree. The Gotchas
moved above the report layout, so the one-line reply rule is the agent's last instruction. A spec with no
acceptance criteria is now said in the Summary, as the skill's "If there are none, say so in the report"
did. The tests pin a full sentence from each step and the opener, and the grep test fails on a git error
instead of reading empty output as "not found".

After the review, the owner asked for the Gotchas in the same person as the rest of the brief. They now
say "you" and "your" where the skill says "the agent", and "the first run" became "an earlier run of this
brief". This is the one wording change from the upstream text, beyond the added layout sentence; the
claims are the same.
The owner also changed "a human" to "the owner" in steps 4 and 5 and in the first Gotcha, since in the
factory the owner is the human who decides a REASONED finding.

## 2026-12-12: step 24 (add-step grills in one round)

Added step 24 by hand, like 18b, and built it on the same branch. Up to five questions asked one at a
time kept add-step slow on a clear request and thin on a vague one: the row a builder works from could
still leave scope, docs or owner needs open. Now the skill reads the plan, the conventions, the glossary,
the ADRs and the code the step touches first, then asks one message of five to ten questions, each with a
recommended answer that "yes" accepts. The list it picks from is what `planning-epic`'s grill would settle
for one row: scope, design, edge cases, Done when, number, docs to update, owner needs, and terms or
decisions. It shows the exact row to confirm, and a follow-up to an answer goes in that confirmation, never
a second round.

Audited with `skill-creator`. The working draft had a multi-line description (the frontmatter test read
only its first line), a grill text that both said one round and "wait before the next question", steps
numbered 3, 4, 5, 4, 5, a commit message and PR title copied from `planning-epic` ("plan the epic"), and
a step that still pointed at `planning-epic`'s steps 6 and 7. The steps are now written out in full and
numbered 0 to 9, with the `preflight` step `planning-epic` has (without `--planning`: add-step calls
neither grilling nor domain-modeling). The skill reads files itself instead of sending a subagent, which
would cost more time than the few reads it saves. No eval runs: the skill is interactive and ends in a
PR, so the tests pin the wording and the step order instead.

Fixed the `/code-review` findings (`--max-findings all`). Step 0 now runs `preflight --offline` and stops
only on Python, `gh` or the add-step model check. A missing reviewer skill or label shows as a warning,
since adding a row uses neither, and the offline run skips the brain fetch. Step 4 points at the Plan and
devlog section again. The step-order test now needs at least ten steps, so it can't pass on none, and the
pointer test catches the possessive "`planning-epic`'s steps". The row's Status and the CHANGELOG link
waited for the PR number: step 24 is marked done in #163 and the CHANGELOG line links it.

## 2026-12-12: add step 25 (plan table in six columns)

Added step 25 with `add-step`. The Steps table works for the scripts but is hard for a person to read:
the name, the intro and every sub-task sit in one long cell. The step splits it into six columns: Step
(the name, a one-line summary), Description (an intro, then numbered bold-named bullets), Done when (as
bullets), Not done and Status.

The round settled: bullets, not checkboxes, since a task-list box doesn't render inside a GitHub table
cell and ticking one would mean rewriting a done row; lines in a cell are separated with `<br>`. Not done
is a numbered list of what wasn't done, why, and the follow-up proposed in the PR, empty otherwise; the
builder fills it, and otherwise still changes only Status. Both existing plans in this repo are migrated
by hand, words kept, as the one allowed rewrite of done rows; the parsers keep reading the 4-column shape
for projects on an older plan. One PR, number 25 (new work, not a follow-up to 24). The owner's
uncommitted draft of the rule in `factory/conventions.md` was discarded; the step writes the final rule.
The owner's private notes on the plan layout are updated later, outside this plan.

Fixed the `/code-review` findings: the Step cell is a plain name and the parser strips `**`, so issue
titles don't change; the Done when's dry run runs in the PR and names its expected `update` and `close`
lines; the owner starts the step only with no job on either plan in flight, since it rewrites every row;
`next-number.py` needs only a test; the Docs to update row names every file the step changes.

## 2026-12-12: step 25 built (plan table in six columns)

The Steps table now has six columns: `#`, Step, Description, Done when, Not done, Status. The rule is in
`factory/conventions.md`, and the row template is in both planning skills. `sync-issues.py` switches on a
`description` header: six columns need all six names, and it takes the title from the Step cell with
`**` and a trailing colon or full stop removed. It turns each `<br>` outside backticks into a newline in
Description and Done when, and adds `## Not done` only when that cell has text. A header without
`description` is parsed as before, so every old test passes unedited. `next-number.py` is unchanged and
has a six-column test. The builder fills Not done when it leaves part of a step undone, and intake and
the spec-writer read Description as the scope.

Both plans (`docs/extraction/PLAN.md`, `docs/brain/PLAN.md`) were migrated by hand with a one-off
script, words kept: this is the one allowed rewrite of done rows (layout changed, words kept). The
word diff shows only removed `**` and colons, added cell separators and an empty Not done cell. The
dry runs: the brain plan prints `in sync: nothing to do`. The extraction plan prints no `create` line,
and its only `update` and `close` lines are for step 25, whose Status is now done. The owner's private
notes on the plan layout are updated outside this plan.

## 2026-12-12: step 25 follow-up (lettered lists, no intro)

The owner changed the Steps table layout after the build. Description has no intro and starts with
the list; Description and Done when use lettered bullets in the form `(a)`, `(b)` in place of numbered ones, and so does Not done.
`factory/conventions.md`, both skill row templates and step 25's own
row say so.

Both plans were rewritten again with a one-off script: each Description is split into one lettered
bullet per clause of the old text, each with a short bold name, and each Done when into lettered
checks, with the old words kept (a word check ran on every row). This is a second rewrite of done
rows, with the same exception as the first. Because every row's text changed, the `sync-issues.py`
dry run now prints an `update` line for each row that has an issue (10 in the brain plan, 39 in the
extraction plan) and step 25's `close`. They are not applied: the owner decides whether to run it
with `--yes`.

## 2026-12-12: step 26 (small conflicts get their own agent)

An idle builder stayed open after its job finished, and the owner had to stop it by hand. This
was by design: the skill resumed `builder-<id>` with `SendMessage` across rounds, but nothing ever
stopped it, and the only stop rule covered a PR the owner merged mid-run. The factory skill now has
a **Stopping a job's agents** section: when a job is finished for the run, the orchestrator stops
every agent it spawned for that job with `TaskStop`, after the pr-tour has returned. The builder is
resumed only within a run. Owner feedback, or a conflict that sends the job back to review,
spawns a fresh builder told it is resuming, the path a new session already uses. The same pass
added `prose.md` and `rejection.md` to the Files list and merged the review step's missing-file
and malformed-file fallbacks into one bullet with the same counts.

Checking the small-conflict passage against `job` found four errors. The resolver was told to
merge `origin/<base>`, but `resolve-check` accepts only a merge of the recorded `small_conflict.base`,
and every worktree shares the repo's refs, so another job's fetch could move `origin/<base>` and get
a correct merge refused. Nothing told the resolver not to push, and a push makes `resolve-check`
refuse with the job stuck in `approved`. "Non-zero means `needs-human`" was wrong for exit 3 and for
refusals that happen before the merge. "resolve-check refuses to `needs-human`" was wrong for a
dirty worktree or a moved branch, which leave the job `approved`. The passage is now a list of exit
codes and three numbered steps.

The resolver's brief moved out of the skill into `.claude/agents/conflict-resolver.md`, shipped in
`manifest.json`. Before, the skill named no agent type for the resolver, so it ran with whatever tools the
orchestrator picked while it read issue and PR text; the agent has only `Read, Grep, Glob, Bash, Edit`. The skill keeps the orchestration: spawn
`resolver-<id>` with the line's `model=`, then run `resolve-check` whatever it replies, since
`resolve-check` judges the worktree. The agent writes no status file, so the mechanism is unchanged.
`tests/test_conflict_resolver.py` pins the brief and the skill's spawn, and `test_agents_brain.py`
lists the agent among those that read no brain. Written with `skill-creator`, by hand; no live
smoke run of the small-conflict path yet, since it needs real issues and merges on GitHub.

A code review and an adversarial test, both on Sonnet, found that nothing stopped the resolver
after `resolve-check` sent the job on to review, and that the cleanup could stop a resolver
mid-merge. The skill now stops `resolver-<id>` right after `resolve-check` and never stops an agent
that hasn't returned, unless the owner merged the PR. The agent runs `git merge --abort` only when
`MERGE_HEAD` exists, and the tests find their sections by heading. The adversarial test also proved
an older bug in `job`, kept out of this step: `is_small_conflict` counts only the conflicted lines,
but `check_resolution` counts each conflicted file's whole diff against each parent, so a file the
branch also edited elsewhere passes as small and is then refused.

A second review round found that the conflict passage claimed `job merge` shared `sync-base`'s exit
codes: `job merge` exits 0 when it merged and asks to be run again after a sync, so the passage now
sends its codes to **Auto-merge** and only its exit 3 to the resolver steps. `resolve-check`'s result
is read by stage, since a gate failure on an accepted merge also exits non-zero, and a refusal that
leaves the job `approved` tells the owner to reset the worktree. A job the owner tells the
orchestrator to stop has its running agents stopped too. The resolver never passes `--no-verify`, and
the tests compare text with whitespace collapsed.

A third round proved two errors in that fix. `resolve-check` can leave a job in `gate`: it gates,
then pushes, and only then moves to `review`, so a failed push leaves an accepted merge unpushed,
and step 2 had no action for it. And the reset to `small_conflict.head` suggested for a job left
`approved` fixed nothing: after a moved origin, `sync-base` still refuses, and after an uncommitted
resolution it sends the job to the owner, since that base already had its resolver. Step 2 now
gives each stage one action, with `gate` meaning report and stop, and the `approved` case states
the facts and leaves the worktree to the owner. The Auto-merge paragraph says exit 0 means merged,
only refusals for checks that aren't green are retried, and an owner-stopped job with a running
resolver is reported as needing its worktree cleaned. `tests/test_resolve.py` pins the `gate` and
`needs-human` outcomes, and `tests/test_conflict_resolver.py` checks each stage's action. Left for a
follow-up: **Resuming** has no rule for an `approved` job with `small_conflict` recorded after a
session dies mid-resolution.

## 2026-12-12: add steps 26a and 26b (follow-ups to the conflict resolver)

Two follow-ups left open at the end of step 26, added with `add-step` as 26a and 26b. 26a: the
adversarial test of step 26's third round proved that `is_small_conflict` counts only the lines
inside conflict markers while `check_resolution` counts each conflicted file's whole diff against
each parent, so a file the branch also edited elsewhere is sent to a resolver and then refused. The
fix measures the resolver's merge against git's own merge (`git merge-tree --write-tree`, already
computed in `check_resolution`), ignores marker-only lines and keeps the cap at
`conflicts.small_lines`; the other option, counting the whole-file diff in `is_small_conflict`,
would make fewer conflicts small. 26b: **Resuming** had no rule for an `approved` job with
`small_conflict` recorded, which `job queue` showed as waiting for the owner, so a new session never
ran `resolve-check`. `job queue` now shows it as `resume`, and the skill says what to do; `job`
never cleans a worktree itself, since a dirty tree may be the owner's. They are independent, but 26a
is built first. The live smoke run of the small-conflict path comes after both merge and has no row.

## 2026-12-12: add step 26c (the resolver's report and a dashboard badge)

A follow-up to step 26, added with `add-step`. The conflict-resolver leaves nothing in the job
folder, so the owner can't see what it did, and the dashboard shows nothing while it works. 26c has
the agent write `resolver-<k>.md` (first line `RESOLVED <sha>` or `BLOCKED: <why>`, then what it
kept from each side), and the dashboard show a badge for it: flashing while it runs, green when
resolved, red when blocked. Decisions: one file per attempt, numbered like `intake-<k>.md`, so a
second small conflict keeps the first report and `job` is not touched (a delete-on-new-conflict
rule was dropped as new logic on a path that should stay cheap); the factory skill writes the
file from `resolve-check`'s result (`RESOLVED` when accepted, `BLOCKED` when refused) when the resolver
returns without one, so a good merge never shows red and the badge never flashes forever; the
badge shows the resolver's own word, since `resolve-check` and the PR comment already report a
refusal. The small-conflict path still skips the builder.
Build order: 26a, 26b, then 26c, since all three edit the same skill passage and CHANGELOG section.

## 2026-12-12: add step 27 (two-axis code review)

Added with `add-step`, to mix `reviewer-code` with the two-axis `code-review` skill from
mattpocock/skills (Standards and Spec). A subagent can't start subagents, so the two axes can't be
sub-agents of one reviewer; they become two parallel review lenses, which the orchestrator already
spawns with fresh contexts and never merges. Decisions: `reviewer-code` keeps its key, file and name
and becomes the Standards axis, carrying the 12 Fowler smells as non-blocking judgement calls that a
documented repo standard overrides; a new `reviewer-spec` is the Spec axis (missing, unasked,
wrong), quoting the spec line for each finding, and reads no brain; both `spec` and `code` are
routed on `sonnet` at every risk level, since a model change is the brain intent's separate
experiment; the dashboard gets a `spec` chip coloured per round by verdict, and the `code` chip keeps
its label; `NOTICE` credits the smell baseline (MIT) as a second exception to "linked, never
copied". Built after 26c, which edits the same skill, dashboard and CHANGELOG. The owner adds
`spec` to `routing` in `factory/config.json` after the step merges, since `preflight` fails a routed
reviewer with no agent file; the route tests read the base reviewers from the config so they pass either side of that edit.

## 2026-12-12: step 27 built (two-axis code review, #175)

`reviewer-code` is now the Standards axis. It reads the documented standards sources, carries the 12
smells and the two rules (the repo overrides, a smell is always a judgement call) copied from the
mattpocock/skills `code-review` skill, and lists smells under `## Judgement calls`, which never set
`CHANGES` alone. The new `reviewer-spec` is the Spec axis: missing, not asked for, wrong, each with
the quoted `spec.md` line, and no brain. `spec` is routed in `templates/config.json`; the dashboard
has a `spec` label and `review-spec` in the drawer order; `NOTICE` credits the skill (MIT) and the
plan's "linked, never copied" Decision names it as the second exception. The route tests now read
the base reviewers from the config, and a preflight test shows the agent-file check passes with
`spec` routed. The checks pass (412 tests). The owner must add `"spec": "sonnet"` to `routing.low`,
`routing.medium` and `routing.high` in `factory/config.json`, a protected file.

## 2026-12-13: step 26a built (small-conflict size, #177)

`check_resolution` no longer diffs the resolver's merge against each parent, which charged the branch's
own earlier edits in a conflicted file to the resolver. It now counts `git diff --numstat` from the tree
`git merge-tree --write-tree` builds to `HEAD`, over the conflicted files only. That call runs with
`merge.conflictStyle=merge`, so a diff3 base section never counts. The removed marker lines are free:
`<<<<<<<` and `>>>>>>>`, and `|||||||` and `=======` inside a conflict region, never more than the
file's removed lines. A bare `=======` stays content. A binary file is refused by name, and the refusal
keeps `over <cap>`. Two tests drive `job resolve-check`: a faithful resolution of a file the branch also
edited elsewhere, and a rewrite past the cap. The checks pass (414 tests).

## 2026-12-13: step 26b built (resuming a half-done resolution, #178)

`job queue` now shows a job `approved` with `small_conflict` recorded as a `resume` row, noted
`resolver merge waiting for resolve-check`, and no longer as `wait`. The factory skill's **Resuming**
paragraph says how to finish it: a dirty or mid-merge tree goes to the owner, a resolver commit runs
`job resolve-check`, and a clean tree at the recorded head respawns `resolver-<id>`. `job` never
cleans the worktree. Slot counting is unchanged. Two tests drive `job queue` (with and without
`small_conflict`) and four pin the Resuming rule by meaning. The checks pass (419 tests).
- Review round 1: the adversarial review showed `small_conflict` stays after an accepted `resolve-check`, so a re-approved job showed as `resume`. The queue branch now needs `merge` absent from the record, with a test.

## 2026-12-13: step 26c built (resolver report and badge, #179)

The conflict-resolver gets the `Write` tool and writes `<job folder>/resolver-<k>.md`, with `k` the length
of `resolver_bases`, on both outcomes and nothing else. Its first line is its reply. The factory skill
writes the file from `resolve-check`'s result when the resolver returns without one: `RESOLVED <sha>` for
an accepted merge, `BLOCKED: resolver ended without a report` for a refused one. The dashboard card gets a
badge from the newest report: flashing `resolver` while `small_conflict` is set and the file is missing,
green for `RESOLVED`, red with the full line in the title otherwise, all text escaped. The drawer already
listed the file with the intake files. `job` is unchanged. The checks pass (429 tests).

## 2026-12-13: step 26d added (job merge syncs a PR with no checks)

The live smoke run of the small-conflict path (issue #180, job 054, conflicting main-side PR #181, job
PR #182) passed end to end, but not through `job merge`. #181 merged before the builder's first push,
so #182 conflicted from the start, and GitHub runs no CI on a PR that conflicts with its base. `cmd_merge`
requires green checks before `sync_with_base`, so it refused with "no checks" and never reached the sync
or the `SMALL-CONFLICT` exit. `job sync-base`, which the skill prescribes for a conflicting PR, was the
workaround, and the second `job merge` then merged the PR. The usual case, where the base moves after CI
is already green, wasn't exercised.

Decisions: missing or pending checks no longer block the sync when merging the base would conflict
(found with `git merge-tree`, so no GitHub `mergeable` lookup); every other case keeps today's check,
so a repo with no CI, or a behind PR with pending checks, never gets a merge pushed by `job merge`.
Failing means any conclusion or state other than success, skipped, neutral or pending, so a cancelled or
timed-out check also refuses before anything is pushed. Green checks are still required before the merge
(ADR 6 holds, no new ADR). The protected and escalate path check moves before the sync, so no resolver
runs for a PR the factory may never merge. The refusal messages stay the same, so
`.claude/skills/factory/SKILL.md` (its Auto-merge retry rules included) doesn't change. The threat model
needs no edit: its claim that a conflict is found when `job merge` syncs the branch becomes true. A
`CHANGELOG.md` line under Unreleased. The `/code-review` of the plan narrowed the first draft, which let
any missing or pending checks through to the sync.

## 2026-12-13: step 26d built (job merge syncs a PR with no checks, #186)

`cmd_merge` now fetches the base and branch, refuses protected and escalate paths, then refuses a failing check (a new `checks_state` reads the rollup once; `checks_green` uses it). Missing or pending checks go on to the sync only when `git merge-tree` reports a conflict; a clean merge-tree refuses with a "no checks yet" message. Green checks are still required after the sync and before `gh pr merge`. `MergeTest` gained tests for a small conflict with no checks, a clean behind branch, a cancelled check and a protected-path conflict. `test_conflict_goes_to_needs_human` was edited to build a large conflict on `notes.txt`, because its old escalate-path file is now refused before any sync. `test_merge_resolves_and_leaves_an_escalate_pr_approved` in `tests/test_sync_base.py` also changed: it was renamed `test_merge_refuses_an_escalate_pr_before_syncing_it` and now asserts the refusal happens before the sync, with origin untouched, because paths are checked first. `checks.sh` is green. Round 2: the security review found that a base that moved after the conflict test left `sync_with_base` with nothing to push, so the merge could run with no green check. `cmd_merge` now requires green checks after the sync whenever the checks were not green before it, and a test covers it.

Round 3 (owner feedback): the one shared refusal text is split into three (a failing check; no checks yet or one still pending; a clean branch whose checks are not green yet). `merge-tree` failures name the git 2.38+ requirement. New tests cover the merge-tree failure, a large conflict with no checks (needs-human, not SMALL-CONFLICT), pending check runs and statuses with a conflict, and failing plus pending checks. The conflict size now derives from `conflicts.small_lines`.

Round 3 missed PR #186 (the owner merged it first), so it landed in a follow-up PR made outside the factory, with `.claude/skills/factory/SKILL.md` updated for the split messages (it is on `escalate_paths`). The spec's criteria 6 and 9 (the two refusal tests unchanged, messages unchanged) differ from the code on purpose: the owner asked for the split in feedback.

## 2026-12-13: step 28 added (status badges for builder, prose and resolver)

Added step 28. The card gets a `builder` and a `prose` badge that pulse while the stage runs and turn green on `STATUS: READY` or red otherwise, plus the resolver badge, all in one row under the rounds, above the risk, cost and time line. The drawer tags `resolver-<k>.md` too: green for `RESOLVED`, red `RESOLVE: BLOCKED` for a block, the why kept in the body. Decisions from the one-round grill: the prose-writer moves from `STATUS: DONE` to `STATUS: READY` to match the builder, which reaches `factory/bin/job`'s `build -> gate` check, the factory skill and a test fixture; the card shows `RESOLVE: BLOCKED` too, not only the drawer; docs need only a `CHANGELOG.md` line. The step touches the `ui` surface, so the owner turns `frontend` on first and the UX and UI reviewers get their first real run. The step can't be queued until the owner sets `frontend: true` in `factory/config.json` and installs `verify-in-browser`, or `preflight` fails. `cmd_advance` stops taking `STATUS: DONE` at once, so no job may be mid-`prose` when it merges. The `/code-review` of the plan found the original grep check could never pass (old job files keep `STATUS: DONE`), a test file the row missed, and criteria whose letters didn't match the deliverables.

## 2026-12-13: step 29 added (drop verify-in-browser)

Added step 29. `verify-in-browser` was a per-project skill file that this repo never shipped, so `preflight` failed for any project with `frontend: true` and no copy of it. The builder and the UX and UI reviewers stop reading it and use only the dev server and `agent-browser`, and `preflight` and the docs stop naming it. Decisions from the one-round grill: delete the blocks outright instead of making the check a warning; `trip-ai` keeps its own copy, which the agents now ignore; the builder block goes too, not only the reviewers'; a test checks preflight names no such skill; a CHANGELOG line says an installed project can delete its copy. Step 28's Needs the owner line and the Open line no longer ask for the skill, and step 28 waits for step 29 to merge, so the first run of the UX and UI reviewers doesn't fail `preflight`. The plan edits beyond the new row go past add-step's add-only rule, and the owner approved them.

## 2026-12-13: step 29 built (drop verify-in-browser, #202)

Removed the `verify-in-browser` bullet from the builder and the paragraph from the UX and UI reviewers, so all three use only the dev server and `agent-browser`. `preflight` lost its `frontend`-gated check and docstring mention, and the factory skill's "Before you start" list lost it too. `INSTALL.md` lost the frontend skill paragraph and its heading words, and `templates/README.md` item 7 keeps only what `frontend` does. `CHANGELOG.md` has one Unreleased line, and the released 1.6.0 entry is unchanged. The new `tests/test_preflight_skills.py` sets `frontend: true`, runs `preflight --offline` and asserts no output line names the skill. It fails against the old `preflight` and passes now. `checks.sh` is green. The PR edits `.claude/*`, so it waits for the owner.

## 2026-12-13: step 28 built (status badges for builder, prose and resolver, #199)

The prose-writer now writes `STATUS: READY`, and `cmd_advance` refuses anything else on `prose -> gate`, `STATUS: DONE` included. The factory skill's file listing and prose branch say READY. On the dashboard, one `stageBadge` helper draws the builder and prose badges, `card()` puts the builder and prose badges in a `B` row above the reviewer rows and each resolver attempt in its own `Res <n>` row below them, all in one aligned label column (the owner's feedback moved them from a single `badges` row), and `resolverBadge()` reads `RESOLVE: BLOCKED` for a blocked report. The chips truncate with an ellipsis. `tone()` colours `RESOLVED <sha>` and `BLOCKED:`, and the drawer tags a blocked report `RESOLVE: BLOCKED` with the why as the first paragraph. Tests edited: the `write_prose` default in `tests/test_prose.py` and the fixture in `tests/test_resolve.py` moved to READY, and two `DashboardResolverBadgeTest` pins changed because the label is now `esc(label)` and `card()` takes the resolver chip in a list instead of `${resolver}`. New tests drive `job advance` for READY and DONE and pin the dashboard text. `checks.sh` is green.

## 2026-12-13: steps 28a and 30 added (live merge state; PR body from the pr skill)

Added step 28a, a follow-up to 28: an Owner-column card and the drawer show whether the PR can merge (green `Merge`, red `Conflict`), and the `approved` flag follows the same state so `MERGE IT` never sits beside `Conflict`. The dashboard is a static page and nothing runs `job` while a PR waits, so `factory/bin/dashboard` gets one `GET /pr-state/<n>` endpoint backed by `gh pr view`, cached for `dashboard.pr_state_cache_seconds` (default 60, clamped to 30-300, checked by `preflight`). ADR 7 is amended for it. Added step 30: when `pr_body.enabled`, the orchestrator has a background agent write the PR body with a copied `pr` skill at the point where it spawns pr-tour, and `job pr-body` applies it after the brain leak check, with no owner confirmation. Decisions from the one-round grill: the key is the snake_case object `pr_body` (`enabled`, `model`), default off in the template; the `pr` skill is copied (MIT, credited in `NOTICE`) rather than linked, so the Decision on outside skills now reads "linked, or copied when MIT and credited"; a failure never blocks a job. The copy records its upstream version in its header and in `NOTICE`, so it can't drift unnoticed; a `preflight` warning on a newer upstream was left out for now. The `/code-review` of the plan added: the PR body is also scanned with gitleaks and the private-values patterns, `Closes #<issue>` is appended when missing, `UNKNOWN` and failure states are spelled out for 28a, failed `gh` calls are cached too, and 30 builds after 28a. The plan edits beyond the new rows (the Decision rewording) go past add-step's add-only rule, and the owner asked for that change.

## 2026-12-13: step 30 built (PR body written with the pr skill, #208)

Copied the upstream `pr` skill (mattpocock/skills, version 1.3.1) as `.claude/skills/pr-body/SKILL.md`: only the frontmatter name changed, and a header comment records the source, path and version. `manifest.json` lists it and `NOTICE` credits Matt Pocock, with the MIT text, and Dex Horthy of Humanlayer. The new `job pr-body <job>` takes an `approved` or `needs-human` job with a PR, reads `pr-body.md`, appends `Closes #<issue>` when it is missing and never removes text. It then runs the brain leak check (now one helper shared with `comment()`), gitleaks with the repo's `.gitleaks.toml` and `.githooks/private-values`, and only then runs `gh pr edit --body-file`. A hit, a missing scanner or a non-zero exit refuses with nothing posted, and the job's state is never changed. The factory skill spawns the pr-body agent on APPROVE (before `job merge`), on ESCALATE and on the `escalate_paths` refusal when `pr_body.enabled` is on, and a failure never blocks the job. The agent reads no brain. New `tests/test_pr_body.py` drives the command with a fake gitleaks, and `tests/test_pr_body_block.py` pins the skill text, the manifest and `NOTICE`. `checks.sh` is green. The Humanlayer license is not verified, so the owner should check it. Review round 1 found three holes, now closed: a git scissors line or a `gitleaks:allow` marker in the body would hide text from the scans, so `job pr-body` refuses both, and the `Closes` check now needs the line to start with it.

## 2026-12-13: steps 28b, 31 and 31a added (dashboard minimum width; plan-epic; update removes dropped files)

Added step 28b, a follow-up to 28a: the dashboard's columns and cards keep a 335px minimum width, so the reviewer chips never overflow a card, and the board scrolls sideways instead of squashing. The 1,100px breakpoint (4 wrapped columns) goes; the 640px one-column mobile layout stays and has no minimum. Added step 31: `planning-epic` becomes `plan-epic`, enhanced with `skill-creator`, with the grilling and domain-modeling skills still linked and `preflight --planning` still checking them. The orchestrator builds that step itself, since the builder has no Skill or Agent tool and `skill-creator` needs both; every other stage runs as normal. Added step 31a: `update` deletes core files a release dropped, so a later rename doesn't leave both skills in an installed project; for the release with step 31 itself, the upgrade note has the owner delete the old folder by hand. `docs/extraction/PLAN.md` and the DEVLOGs keep the old skill name as history.

## 2026-12-13: step 28b row fixed (an unescaped pipe)

The Done when check (d) of step 28b held a regex with a bare `|`, so the row had 7 cells and `sync-issues.py` refused the plan. The pipe is now written `\|`, as the table shape requires. `sync-issues.py`'s dry run is the check for any new row.

## 2026-12-13: step 31 built (planning-epic renamed to plan-epic)

The skill folder moved with `git mv` to `.claude/skills/plan-epic/`, with `name: plan-epic`, and every current mention follows: `manifest.json`, the `SKILLS` tuple in `factory/bin/preflight`, the `models` key in `templates/config.json`, the README, INSTALL and `templates/README.md`, `docs/assets/pipeline.html`, the add-step and factory skills, `builder.md` and the tests that named it. History keeps the old name. The orchestrator ran `skill-creator` itself, since the builder has no Skill tool. It rewrote the description to name planning a whole epic and to send a single step to `add-step`, and kept the body's 8 steps, every **Ask**, "never merge", the `/code-review` step and the filing step after `MERGED`. Its trigger test is in the PR body. New `tests/test_plan_epic.py` pins the folder, name, description length and manifest, and the gates in the body. The owner has to add `models.plan-epic` to `factory/config.json` on the base branch before the checks pass, and remove `planning-epic` after the merge. An installed project deletes `.claude/skills/planning-epic/` by hand, as the CHANGELOG says.

## 2026-12-13: step 28a built (live merge state on the card and drawer, #207)

`factory/bin/dashboard` serves `GET /pr-state/<n>` for digits only (any other `/pr-state` path is a 404 that runs nothing). It runs `gh pr view <n> --json state,mergeable` as an argument list from the project root with a 10-second timeout, and caches each answer, failures too, for `dashboard.pr_state_cache_seconds` clamped to 30-300 (60 when missing or not a number), with one `gh` call per PR at a time. `dashboard.html` gets `prState()` and `mergeTone()`: an Owner card's hint reads a green `Merge` or red `Conflict`, the `approved` flag is green `MERGE IT`, red `CONFLICT` or a neutral `MERGE IT` (a muted grey, my reading of the plan's "uncoloured", since today's flag is green), and the drawer shows a chip after the links. Only Owner cards with a PR and the open drawer fetch. `preflight` fails a key outside 30-300. ADR 7 is amended, and the README and CHANGELOG say what shows. The config key, template entry and README row already existed from #206 and were left alone. New tests: `tests/test_dashboard_server.py` (endpoint, cache, 404, failure, clamp, preflight) and `DashboardMergeStateTest` in `tests/test_dashboard.py`. No existing pin changed. `checks.sh` is green.

The board never waits on `gh`: `render()` draws the cards first, and `fillMergeStates()` then fills each Owner card's hint and `approved` flag when its own fetch resolves (owner feedback after a hung `gh` held the cards back 12 s). The last state per job is kept so a redraw does not blink, and an answer for a redrawn or removed card is dropped. Round 7 added one in-flight request per PR and a 15 s client floor in `prState`, after review found polls stacking fetches while gh is slow.

## 2026-12-13: step 31a built (update removes dropped core files, #216)

`update` now deletes each recorded core file the new manifest dropped, after the copy loop and only once the edited-file, writable and gitignore checks pass. The dry run prints `would remove <file>` and `--yes` prints `remove <file>`. Each path goes through `inside()` and is removed with `unlink`. Folders the file leaves empty are removed with `rmdir`, walking up and stopping at the first folder that holds anything, the target root, `.claude/` and `.claude/skills/`. `write_record` already left the dropped files out of the record. New tests in `tests/test_installer.py` cover a dropped file and a nested skill folder (dry run, then `--yes`), a folder that also holds a user's file, and an edited core file that blocks all removal. `test_update` follows the new output. `INSTALL.md` and `CHANGELOG.md` say that `update` removes dropped files, and that the release with the rename needs `.claude/skills/planning-epic/` deleted by hand. The PR waits for the owner because it edits `bin/software-factory` and public prose. Review round 1 found that an unwritable folder holding a dropped file failed after the copy loop and left a half-updated install, so `update` now checks those folders first and refuses with nothing changed.

## 2026-12-13: step 22a added (the prose-writer writes the public prose)

The owner saw that the prose-writer only rewords what the builder wrote, which means a whole new document is written twice. Added step 22a as a follow-up to step 22. The round settled, all on the recommended answers:

- The builder stops editing `prose_paths` files and writes a `## Docs brief` in `build.md` (files, sections, the facts to state). The prose-writer writes the files from the brief, the spec and the diff with the humanizer skill, so the builder stays accountable for what is true and the prose-writer writes every word.
- `job advance` refuses a round whose own commits change a prose file, and enters `prose` only when the brief names files on `prose_paths`. No brief and no prose change goes straight to gate.
- The builder may finish with check failures caused only by prose it hasn't written, naming each one. The prose-writer runs `checks.sh` and writes `STATUS: READY` only when it passes.
- Review findings on prose still go to the builder, who updates the brief, so the round loop is unchanged. The small-conflict path keeps the reword-only rule, since it has no brief.
- The prose-writer's rule changes from "never change a claim" to "state only claims the brief, the spec or the code supports".
- `models.prose-writer` stays `sonnet`.
- The owner also asked to rename `public_prose_paths` to `prose_paths`. `job` reads only the new key, so the owner renames it in `factory/config.json` (protected) on main before the step is queued.
- /code-review found that the rename window needs handling: `tests/test_readme_config.py` requires equal top-level keys, so adding both keys (the step 31 pattern, which works only for nested `models.*` keys) does not work, and the gate fails any branch commit to a protected path. The owner renames on main, the step is built with no other job in flight, `test_order_matches_factory_config` fails on main until it merges, and 22a's own build has no prose stage because the old `job` reads the old key. The Needs the owner line says so.

## 2026-12-13: step 22a built (the prose-writer writes the public prose, #220)

`public_prose_paths` is now `prose_paths` in `job`, `preflight`, the template, the tests and the docs, with `factory/config.json` left to the owner. The brief format is fixed so `job` can read it with `section()`: a `## Docs brief` in `build.md` that is `none` or one `### <path>` heading per file, backticks optional. A missing section counts as `none`, and any other body is refused at both `gate` and `prose`. `advance gate` refuses a round whose own commits change a prose file, and a brief that names files. `advance prose` needs a brief whose files all match `prose_paths`, refuses builder edits to prose too, and records the files as `prose.files`. `prose -> gate` checks the writer's commits against `prose.files`. The small-conflict path only changed its key name. `builder.md` forbids prose edits, adds the brief to its template and allows READY when only unwritten prose fails the checks. `prose-writer.md` has a brief mode (humanizer, supported claims, `checks.sh` before READY, BLOCKED for an unsupported item) and a conflict mode (reword only, picked by `prose.mode`). The factory skill's build branch goes to `prose` when the brief names files. New `ProseTest` cases cover (a) to (g), the malformed brief and the base-merge cases, `ProseConflictTest` borrows the `ResolveTest` setup, and text pins cover (j) and (k). The build had no prose stage, so the builder edited README, GLOSSARY, CHANGELOG and INSTALL directly. `test_order_matches_factory_config` fails until the owner's rename of `factory/config.json` reaches main.

Round 4 (owner feedback after four review agents): `start_prose` records `prose.mode` (`brief` or `conflict`), and the writer reads it, so a conflict round's writer with no commit no longer leaves a later brief round in reword-only mode. `docs_brief_files` now refuses a `## ` line that reads as a Docs brief heading but isn't exact (case, trailing space, extra text, CRLF), a path that can never match (glob characters, backslash, `./`, `/`, `..`), and a body that doesn't start with a `### ` heading (`none.`, `none` then a heading). `none` in backticks is accepted. New tests pin these, the round-two cases after a writer commit, and conflict mode's `prose.files` checks.

## 2026-12-13: steps 32 and 32a added (preflight checks agent-browser; dashboard browser smoke test)

The owner found the 28a "tone is not a function" crash by hand: a local `const tone` in `refreshDrawer()` shadowed `tone()`, and the drawer lost its files. It passed the UI and UX reviews of rounds 1 and 2 (the fix landed in round 3) because `reviewer-ui` and `reviewer-ux` never opened the page ("I did not run the dev server", "did not run it in a browser"), and `checks.sh` has no browser test. Neither reviewer was short of instructions: both tell it to use `agent-browser`. It was never installed, nothing checked for it, and a reviewer that couldn't look still wrote PASS. The builder's block names it too, and no build has used it.

Added step 32: when `frontend` is true, `preflight` fails without `agent-browser` on PATH and names the install commands, and a UI or UX reviewer that couldn't look at a page change never passes it from the diff alone: CHANGES when the branch is the cause, an ESCALATE from the approver when the environment is. Added step 32a, a follow-up: a Python unittest that drives `agent-browser` over the dashboard with committed fixture jobs and fails on any uncaught page error, so a crash like 28a's fails the gate. `factory/project.md` points the reviewers at the same fixtures.

Decisions from the one-round grill and its follow-ups: keep `agent-browser` rather than moving the agents to the Playwright plugin; `preflight` checks only PATH, since `agent-browser doctor`'s output isn't documented in its README; the builder's browser block stays as it is. The reviewers stay diff-only when the change isn't on a page, because browsing costs about $0.30-0.60 per reviewer per round against about $0.05 today (an estimate; the UI and UX review transcripts found for 28a's seven rounds cost $0.23 and $0.24). 32a covers this repo's dashboard only: a project like trip-ai already has Playwright e2e, which goes in its own `checks.sh` during its adoption epic. The gaps that epic must settle (no port from the gate, one shared e2e database, `npm run dev` reading a production `.env`) are in the owner's notes, not this plan.

The `/code-review` of the plan changed four things. A reviewer that couldn't look because of the environment no longer writes CHANGES: that would spend every round on a cause the builder can't fix, so the approver escalates instead. The smoke test checks uncaught page errors only, since the dashboard's expected 404 probes show up as console errors. Its `--session` name is unique to the run, so gates running at once don't share a browser. And 32a waits for 32's merge, a local install and the owner's CI edit.

## 2026-12-13: step 28b built (dashboard columns keep a minimum width, #217)

In `factory/dashboard.html`, `.board` is now `repeat(7, minmax(335px, 1fr))` with `overflow-x: auto`, and `.col` has `min-width: 335px`. Cards keep `width: 100%`, so they fill their column. The `max-width: 1100px` query (the four-column wrap) is deleted. It was the only rule hiding the "›" column arrows, so that rule moved into the 640px query, which also sets `.board` to `minmax(0, 1fr)` and resets `min-width: 0` on `.col` and `.card`. Round chips are now `flex: 1 0 auto` with 4px side padding and no ellipsis, so they grow to fill a row but never shrink, and `.round` wraps a row that can't fit. `.round .r`, `.chip.gate` and the drawer's `.links .chip` are unchanged. New `DashboardColumnWidthTest` pins these rules, and the chip-ellipsis test became `test_chips_stay_on_one_line_and_the_label_column_fits_res_10`, which keeps the 38px label pin. `checks.sh` is green. In the browser check at 1,024px with all six reviewers on, the board's `scrollWidth` is 2481 against a `clientWidth` of 1024, the narrowest `.col` and `.card` are 335px, no chip passes its card's right edge, and the R1 row shows `gate code spec adv ux ui sec` on one line. At 400px the page's `scrollWidth` equals its `clientWidth` (400), the board is one 368px column, the column arrows are hidden and no chip passes its card's right edge.

Review round 1 found that a resolver row's chip, which shows the first line of `resolver-<n>.md`, ran past its card once chips stopped shrinking. The resolver row now has the class `res`, and its chip alone shrinks and ends in an ellipsis, with the full line in its title. Review round 2 found that this alone didn't hold: `.rounds` is a grid, and each `.round` is a grid item whose automatic minimum width is its content, so a long resolver line widened the grid track and pushed the reviewer chips out of the card too. `.round` now has `min-width: 0`, so every row stays at the card's width and the resolver chip's clip applies. Tests pin both rules.

The orchestrator rechecked the final branch with Playwright at 1,024px, with fixture cards that have six reviewers and a resolver row whose first line is about 110 characters:
at 1,024px each card is 335px, `.rounds` and each resolver row are 309px, and the resolver chip is 267px and ends in an ellipsis. No chip passes its card's right edge, every reviewer row (gate plus six) is on one line, and the board's `scrollWidth` is still 2481 against a `clientWidth` of 1024. At 400px the page's `scrollWidth` equals its `clientWidth` (400), the board is one 368px column with the arrows hidden, the resolver rows are 342px, and no chip passes its card's right edge.

## 2026-12-13: step 32 built (preflight checks agent-browser, #227)

`factory/bin/preflight` now prints an `agent-browser on PATH` line when `frontend` is true: `ok` when `shutil.which` finds it, otherwise FAIL with `npm install -g agent-browser` and `agent-browser install`. With `frontend` false it prints nothing about it. `tests/test_preflight_agent_browser.py` runs `preflight --offline` for the three cases (a PATH built without any `agent-browser`, a fake one first on PATH, `frontend` false) and pins the phrase `not looked at in a browser` in the three agent files. `reviewer-ui` and `reviewer-ux` now never write PASS from the diff alone when a page change couldn't be looked at: CHANGES when the branch is the cause, and a Summary that starts with `not looked at in a browser: <why>` when the environment is. `approver.md` escalates on such a review even when its verdict is PASS. `INSTALL.md`, `templates/README.md` item 7 and the changelog name the requirement. The PR waits for the owner because it edits `.claude/agents/*`.

## 2026-12-13: step 32a built (dashboard browser smoke test, #229)

`tests/fixtures/dashboard-jobs/` has eleven fixture jobs that cover all seven columns, a needs-human job with a PR, and a first line for each of the 14 values `tone()` colours. `tests/test_dashboard_browser.py` copies `factory/dashboard.html` and the fixtures into a harness temp repo, serves them with the copied `factory/bin/dashboard`, and drives `agent-browser` with a session named after the temp folder. It opens every card's drawer and checks the file buttons, the drawer note and the status bar, then fails on any uncaught page error that isn't a 404. The page catches the 28a crash itself, so the drawer note and status bar checks are what make it fail. It fails, never skips, without `agent-browser`. `factory/project.md` says how to serve the fixtures, and `AGENTS.md` and the changelog name the requirement.

With the 28a bug put back (`const tone = ''` in `refreshDrawer()`), the test fails with `tone is not a function`. It passes on the branch. After both runs `agent-browser session list` shows no session and no `factory/bin/dashboard` process from the test is left. CI stays red until the owner adds `npm install -g agent-browser` and `agent-browser install --with-deps` to the protected `.github/workflows/ci.yml`.

## 2026-12-13: releases renumbered to 0.1.0 to 0.7.0

The owner wants the releases on 0.x, so `CHANGELOG.md` renumbers 1.0.0 to 1.6.0 as 0.1.0 to 0.7.0
with the same dates, and names no other numbers. The v1.x tags will be deleted and v0.1.0 to v0.7.0
cut on the same commits after this PR merges. `install.sh`'s `DEFAULT_REF` and `version` in
`factory/installed.json` are `v0.7.0`, so the one-line installer fails until that tag exists.

The changelog was also tightened: entries end with their PR link, the missing links were filled from
merge history (two old entries still have none), bold labels stay only on grouped entries, and repeated detail was cut (308 to
258 lines). Older entries in this devlog still name the 1.x numbers, because it is append-only history.

## 2026-12-13: README rewrite planned (steps 33 to 33c)

The owner wants the root README to show the whole workflow: every stage, the agent that runs it,
the commands, and screenshots. A grill settled the shape. Agents and skills get their own page,
`docs/agents.md`, not a `README.md` in `.claude/agents/`, because Claude Code loads every `.md` there
as an agent and `manifest.json` ships the folder. The full Configuration table moves to
`templates/README.md` (step 33a), which means moving `tests/test_readme_config.py` and the table's
`tests/config_literals.allow` entries with it. The root README keeps five keys and a link.

The workflow diagram is drawn now, in this plan PR, as `docs/assets/workflow.html` and `.png` in the
diagram-viz style on a 1280x980 frame, so the owner approves the picture before any job runs. It
covers planning, the stages to merged with PR extras (pr-tour, pr-body, each only when configured)
after approve, the fix round after a gate FAIL or review CHANGES, prose only with a Docs brief, the
parked states (ESCALATE lands in needs-human) and sync-base with the conflict-resolver. It
replaces `pipeline.png`, which still says planning-epic and has no prose stage, and step 33b deletes
the old files.

Step 33b leaves screenshot placeholders only; step 33c captures them from the step 32a dashboard
fixtures. Before 33 and 33a are queued, the owner adds `docs/agents.md` and `templates/README.md` to
`prose_paths`, so the prose-writer writes them. Left in Open: the `examples/` folder and a cost
section. No ADRs and no new glossary terms.

## 2026-12-14: Prose ownership planned (steps 34 and 34a)

Jobs 070 (step 33) and 071 (step 33a) showed the split between builder and prose-writer does not
hold up. The builder's acceptance criteria for the prose were left unticked, and nothing ticked them
after the prose-writer ran. In 070 round 3 the builder copied the old ticks forward. The builder
copied the Docs brief out of the spec almost word for word. `build.md` is rewritten each round, so
070's round-3 `none` erased the earlier briefs. `prose.md` was only a short summary, and each round
renamed the last one to `prose-<k>.md`.

Step 34 makes the split deterministic: the spec lists every file the job touches, `job owners`
sorts them by `prose_paths`, and that list, not the builder's headings, decides when prose runs.
The Docs brief moves into the spec, and the builder only appends code-derived facts in an addendum
it never clears. Step 34a tags each criterion `[build]` or `[prose]`, has each agent tick its own
with evidence every round, refuses `advance` on an unticked one, and gives `prose.md` the shape of
`build.md` with a Log, in one file. The plan review found that skipping prose on a later round
would leave round-1 prose ticks standing, so after 34a every round of a job with prose files runs
the prose-writer, which re-checks and commits only when needed. It also found that a missed prose
file had no way in, so an addendum heading on `prose_paths` adds the file to `owners.prose`. Two steps because each is one concern, built in order since
they edit the same files. Jobs 070 and 071 are rejected, and 33 and 33a run again after 34a. No
ADR. `GLOSSARY.md` gains Docs brief addendum and Owners in step 34.

## 2026-12-14: Prose ownership by script built (step 34, #243)

`job owners` now sorts the spec's `## Files` into `owners.prose` and `owners.build` in `job.json`, and
`advance spec → build` refuses a spec whose `## Docs brief` headings differ from the prose files. The Docs
brief moved into the spec. The builder only adds a `## Docs brief addendum` to `build.md`, never removes an
entry (`addendum_seen` records what the writer got), and `advance` routes to prose from `owners`, a
`VERDICT: CHANGES` review naming a prose file, or a new addendum entry. A gate failure whose log names a
prose file needs a new entry under that file. Jobs without `owners` keep the old rule. Tests in
`tests/test_prose.py` cover each path through the `job` CLI. The prose files (GLOSSARY, README, CHANGELOG) go
through the prose-writer under the old rule, since this job was specced before the step landed.
The adversarial review then caught a dropped duplicate entry and a `## Files` line with a note after
the path, so whitespace is refused in the new paths. The owner's PR review sent it back for a third
round: `VERDICT:CHANGES` without a space counts, a gate failure in `checks.md` counts and a missing
`checks.log` is refused, a repeated entry counts as new, paths match only as whole paths (so
`templates/README.md` isn't `README.md`), a malformed `owners` or `addendum_seen` is refused, a leftover
`## Docs brief`, an empty addendum heading and `none` in `## Files` are refused, and the old `build.md`
brief still allows a space in a path.
The round-3 adversarial review found that near-misses of the old heading, such as `## Docs Brief` or
`## Docs brief:`, still slipped through, so any heading containing "docs brief" other than the exact
addendum heading is now refused.
Round 4 widened that check too far: a `### <path>` heading such as `### docs/docs-brief.md` was refused
as a near-miss, so round 5 leaves headings that name a path out of the scan.
Round 5 still guessed a path from a `.` or `/`, so an extensionless prose file such as `DOCS_BRIEF` was
refused. After the owner's feedback, round 6 skips a `### ` heading only when its path is on
`prose_paths` or in `owners.prose`.

## 2026-12-14: step 34a gains brief-add

Job 072 (step 34, PR #243) took six rounds, and rounds 3 to 6 each found a new edge case in the
builder's `## Docs brief addendum`: a dropped entry that repeats, near-miss headings, and prose
files whose names look like the heading. Every check parses free markdown the builder wrote. Step
34a now replaces the addendum with `job brief-add <id> <path> <fact>`, which appends to `job.json`
and has no way to edit or remove an entry, so append-only holds by construction. Since 34a already
sends every round of a job with prose files through prose, routing no longer depends on the
addendum. `brief_add` feeds the prose-writer through `brief-add.md` and, in a job with `owners`,
the gate-failure rule, which reads the previous round's checks and wants an entry from the current
round. `advance` still reads `build.md`, only to refuse a leftover `## Docs brief` line. Step 34's
heading, near-miss, duplicate and dropped-entry checks, its addendum tests and `addendum_seen` go.
One fact per call. A job specced under step 34 that is still building when 34a merges would be
refused, so 34a starts only when nothing is in flight, as the Order section already says. No ADR.

## 2026-12-14: step 34a built (#245)

Job 073 built step 34a. The spec-writer now tags each acceptance criterion `[build]` or `[prose]`,
and `advance` reads those tags: `build → gate|prose` is refused while `build.md` leaves a `[build]`
criterion unticked or out, and `prose → gate` while `prose.md` does the same for a `[prose]` one.
`build → needs-human` never checks ticks, and a spec with no tagged criteria passes, so older jobs
keep moving. Every round of a job with prose files goes through prose. `prose.md` has `build.md`'s
shape and stays in place, and `prose → gate` wants a `### Round <N>` heading for the current round,
so an earlier round's READY can't be carried over. `job brief-add` replaces the addendum, and
`advance build → prose` writes the entries to `brief-add.md`. The addendum parsing, its tests and
`addendum_seen` are gone. `tests/test_resolve.py` needed the Log heading in its `prose.md` fixtures
too. `checks.sh` passed before review.
The round-1 adversarial review showed that a fact with a line break could add a fake `### <path>`
heading to `brief-add.md`, so round 2 refuses such a fact.
Round 2's review found that a line break could still come in through the path under a glob in
`prose_paths`, so round 3 refuses `\n` and `\r` in a path too.

## 2026-12-17: faster checks (step 35, #287)

`checks.sh` took 8:57 on the local machine. The syntax and JSON checks take under a second, so all of
it was the unit tests: 765 tests in 537s on one core, 0.7s each on average, with no slow test to
fix. Nearly all the time is subprocess calls (`git push`, `job advance`, `job next`). Two costs came
from the harness. Each test built the same base repo with seven git calls (0.22s), and each test
wrote a new fake `gh`, which macOS checks on its first run (about 150ms, against 16ms for a symlink
to a file that already ran).
Step 35 adds `tests/run.py`, which runs the discovered tests in one worker process per CPU and fails
unless the shards ran exactly the tests discovery found. The harness now keeps one fake `gh` and one
built base repo per process and gives each test a symlink and a copy. Measured with 8 workers:
parallel shards alone 2:25, all three changes 1:27 (778 tests on the current `main`). With parallel
shards alone, 4 and 8 workers took the same time. Turning off fsync and auto-gc in the tests' git
config made no difference and was left out. A planted failing test and a module with a broken import
both made the runner exit 1 with the traceback. On CI (Linux, 4 workers) the PR's own run took 48.5s
for the 778 tests.
`checks.sh` is a protected path, so the owner asked for this change in a session, not through a job.
`/code-review` found three things, all fixed. The gate runs the main checkout's `checks.sh` in the job's
worktree, so a branch cut before this step has no `tests/run.py` and would fail the gate: `checks.sh`
now falls back to `unittest discover` there (5:53 serial with the new harness). `free_ports` scanned
from the same port in every worker, so it now starts at a per-process port. The git-timeout test's
one-second timeout was tight with every core busy, so it is two seconds.
An adversarial run on the PR then proved that the template copy could fail: `git fetch` starts a
detached `git maintenance run`, and `copytree` listed its lock file before it went away. One run
alone passed, but two or three `checks.sh` runs at once failed every time, which is how the gate
runs when jobs overlap. The tests' git config now turns off background maintenance and gc, and the
copy skips lock files. The runner changed too. A worker used to load its tests again by id, which
failed a module that skips itself at import, a class made in a function and `load_tests` doctests,
and passed a failing class that shared its id with a passing one. Each worker now runs the same
discovery and takes every Nth test. It reports its result in a file, since a printed line that
looked like unittest's summary could change the count. No tests at all now fails, and `tests/` is
off the import path, as in `unittest discover`. The `FETCH_HEAD` rewrite never matched (git drops
`.git` from the origin's name there) and now does. `tests/test_run.py` covers these cases.
Left as they are: a test that leaves a child process running holds the runner until the child
exits, `chmod` through a test's `gh` link reaches the shared file, and a `FACTORY_TEST_JOBS` that is
not a number fails with a traceback.
After the fixes, three `checks.sh` runs at once passed eight times of nine (about 4:30 each). The
ninth failed in the dashboard browser test: its fixed half-second wait for the drawer to close was
too short with 24 workers on 8 cores. It now retries the click until the card can be reached.
With that change, nine more runs, three at once, all passed (about 5:00 each), and one run alone
took 1:37 for 789 tests.
A second adversarial run and a second `/code-review` found more. The click retry only retried "not
visible", and an open drawer gives "is covered by", so it now retries both. Five `checks.sh` runs at
once (the `concurrency` in `factory/config.json`) were all red after 9:18 each: 40 workers on 8
cores starved the browser test past its 20-second waits. A lower worker count per run would have
slowed a run alone, so a worker now runs only while it holds one of the machine's test slots, one
lock file per CPU. Five runs at once then passed in 6:50 to 8:09 each, and three at once in about
5:10. A module whose `load_tests` adds tests in another order in each process could leave a failing
test with no worker while the counts matched. Workers now sort the tests by id, and the parent
compares the ids the workers ran with the ones discovery found. Removing either count check left
`tests/test_run.py` green, so it gained tests that fail without them, and tests for the worker count
and the slots. A run alone took 1:44 to 1:55 for 793 tests with the machine busy; the previous
commit's runner took 1:46 right before it.
Left as they are: with `PYTHONIOENCODING=ascii` a failing test's traceback is lost, though the exit
code is right. A test module that claims a file or a port at import, or tests that need a set
order, can fail in the runner and pass serially; the suite has none. `tests/run.py` now decides the
unit-test verdict and a job's branch owns it, so it belongs on `escalate_paths` or
`protected_paths`; that is the owner's change, since `factory/config.json` is protected.

## 2026-12-17: ADR 11 and the runner on `escalate_paths` (after step 35)

The owner asked for an ADR on step 35 and for `tests/run.py` on `escalate_paths`, which closes the
last open point of the step 35 entry. Added `docs/adr/0011-unit-tests-run-in-parallel.md`. The threat
model said a branch can't change the checks it is judged by. That holds for `factory/checks.sh` only,
since the tests and their runner come from the branch, so it now says so.
`/code-review` found that listing `tests/run.py` doesn't stop a job from deciding the verdict: a
`tests/tempfile.py` that exits 0 loads in place of the standard library's, and `tests/__init__.py` runs
during discovery. Test code always runs in the runner, so this is documented in ADR 11 and in the threat
model's risk 4, not closed. It also found that `factory/config.json` leaves out the ADRs and public
prose that ADR 6 says `escalate_paths` covers. The owner decided to keep them off
the list, so ADR 6 now says this repo leaves them out on purpose.

## 2026-12-17: added step 36, escalation file rules come from config

Added step 36 so that which files escalate is set in `escalate_paths` alone, not also in the approver
prompt or a profile. The owner decided: judgment rules stay as they are; the profiles keep their
escalation section for judgment calls; this repo's public prose stays off `escalate_paths`, so it no
longer escalates once the approver's prose rule goes; and `.github/*` goes on both `protected_paths`
and `escalate_paths`, with the reason documented. PR #290, which reworded the profile section, was
closed and folded into the step.
Review found that dropping the two bullets would leave an installed repo, whose `config.json`
`update` never edits, with no rule for workflow changes. The row now adds a `preflight` warning, lists
`AGENTS.md` in the template's `escalate_paths`, and keeps the pipeline judgment call.

## 2026-12-17: step 36, escalation file rules come from config (#293)

The approver now escalates a file only when it matches `escalate_paths`. Its prompt lost the public
prose bullet and the CI half of the pipeline bullet, and keeps the pipeline judgment call. Both
profiles keep `## Approver escalations` for judgment calls only and name no files.
`templates/config.json` lists `.github/*` on both path lists and `AGENTS.md` on `escalate_paths`, and
`preflight` warns while `escalate_paths` has no `.github/*`. New tests read the prompt, the profiles
and the template config, and run `preflight` with and without the entry. ADR 6, the threat model and
the changelog say where file escalations come from and why `.github/*` is on both lists.
This repo's `factory/config.json` was left as it is, since it is protected. Adding `.github/*`,
`.githooks/*` and `.gitleaks.toml` to its `escalate_paths` is the owner's change, and `preflight` warns
here until `.github/*` is on it. The build-stage checks fail until the prose stage writes the README
rows the new allowlist entries and the README config test expect.
Review found that "escalate a file only when it matches `escalate_paths`" could read as a ban on the
judgment bullets firing through a file, such as a new dependency or migration. The approver now says
it is the only rule that escalates a file for its path, and that the other bullets judge what the
change does, whatever files it touches.

## 2026-12-17: CI, hook and secret-scan paths escalate here

At the owner's request, after #293 merged, this repo's `factory/config.json` lists `.github/*`,
`.githooks/*` and `.gitleaks.toml` on `escalate_paths` as well as on `protected_paths`. The gate
passes a new file under a protected path, so the approver now escalates a new workflow or hook instead
of `job advance approved` refusing it, and `preflight` no longer warns about `.github/*`. This closes
the owner's item for step 36.

## 2026-12-20: step 35, items left open (moved from PLAN.md)

PFX-1 (`docs/prefix-epic/PLAN.md`, step 1) removed the Not done column from the Steps table. Step 35 (#287) was
the only step with a filled cell, so its text moves here unchanged:

output of passing shards is not printed; a test that leaves a child process running holds the runner until the child exits; a `FACTORY_TEST_JOBS` that is not a number fails with a traceback; with `PYTHONIOENCODING=ascii` a failing test's traceback is lost (the exit code is right); `tests/run.py` is not on `escalate_paths` or `protected_paths` yet, which is the owner's change

## 2026-12-24: steps 33 to 33c moved to the public-prose plan

Steps 33, 33a, 33b and 33c (the agents guide, the config reference move, the README rewrite and the
screenshots) were never built, and the factory changed under them. Their rows and their Needs the
owner and Docs to update lines are removed from `PLAN.md`. They are rewritten as PBP-1 to PBP-6 in
`docs/public-prose/PLAN.md`. Their issues (#234 to #237) close when `sync-issues.py` is run on this
plan with `--yes` after the merge.
