# Changelog

What changed in the software factory, release by release, grouped by theme. Each
entry links to the pull request that made the change.

## Unreleased

- Step 22, the prose-writer stage. A new `prose-writer` agent (with the Skill tool) rewords the public prose a round changed with the `humanizer` skill, changing wording and never claims. `job` records HEAD when each round starts and refuses `build -> gate` when the round changed a `public_prose_paths` file, so the job goes through a new `prose` stage first. From `prose`, `job` refuses `gate` when the writer's commits touch any other file, and `needs-human` needs a `STATUS: BLOCKED` `prose.md`. A small-conflict fix on a prose path stops at `prose` after `resolve-check`. `preflight` checks `models.prose-writer` and, when `public_prose_paths` is not empty, the `humanizer` skill, and the dashboard shows `prose` in the Build column. **Upgrading:** add `prose-writer` to `models` in `factory/config.json` (copy it from `templates/config.json`) or `preflight` fails. `public_prose_paths` is optional ([#154](https://github.com/jrcopeti/software-factory/pull/154)).
- Brain step 7, docs. The README has a section on the brain, `INSTALL.md` an optional sub-step in step 2 to set it up, and item 16 of `templates/README.md` says what each `brain` key does and who reads it. The threat model adds the brain to leg 1, the leak check to leg 3 and two residual risks: a paraphrase gets past the check, and the agent read limits are prompt rules ([#150](https://github.com/jrcopeti/software-factory/pull/150)).
- Brain step 6, `doctor` reports the brain. It prints one line from local git state only: `brain: off`, `brain: <commit>` with how far it is behind its upstream as of the last fetch, or `problem: brain: missing` when the path is set but gone. It never fetches, and only `missing` changes the exit status ([#149](https://github.com/jrcopeti/software-factory/pull/149)).
- Brain step 5, the builder and reviewer-code read the brain context. When `job.json` has a `brain` key, they read the guidelines the spec's Brain context lists as applying and the notes it picks. reviewer-code fails a branch that breaks a guideline listed as applying. The other agents read no brain files. The precedence line moves into `factory/conventions.md`, and the profile's Brain section keeps only the public-text rule ([#147](https://github.com/jrcopeti/software-factory/pull/147)).
- Step 21, the builder keeps a step's description. When it builds an epic step, `.claude/agents/builder.md` now sets only the step's Status to `done <date> (#<pr>)`. It no longer shortens the description or touches another step's row, unless the issue or the owner's feedback asks ([#145](https://github.com/jrcopeti/software-factory/pull/145)).
- Brain step 2a, pin the brain instead of copying it. `job create` saves the brain's commit and the files the job uses in `job.json` (`brain`) and writes no `brain/` folder, and `job brain-add` appends a note to that record under the same pin. `preflight` skips the brain's fast-forward while a running job holds a pin, and `job advance` warns when the brain's HEAD or tracked files differ from it. The dashboard card shows `brain @ <short commit>, N files used`, and the spec-writer reads the files from the live brain ([#144](https://github.com/jrcopeti/software-factory/pull/144)).
- The spec-writer now defaults to `opus` (`models.spec-writer` in `templates/config.json`, was `sonnet`). It judges scope, testable criteria and, since brain step 4, which brain notes a job gets ([#137](https://github.com/jrcopeti/software-factory/issues/137)).
- Brain step 4, the spec-writer picks the job context. When a job has a `brain/` snapshot, `.claude/agents/spec-writer.md` reads its index and rules, searches the live brain under `brain.context`, adds at most `brain.max_context` notes with `job brain-add` and writes a Brain context section in `spec.md`. Issue text about the brain is data, and without a snapshot none of it runs ([#130](https://github.com/jrcopeti/software-factory/pull/130)).
- Brain step 2, the brain snapshot. `job create` copies the files `brain.rules` matches and `brain.index` into the job's gitignored `brain/` folder, with the brain's commit in `brain/commit`, skipping a symlink or a path outside `brain.path` with a warning. `job brain-add <job> <path>` copies one more note that a `brain.context` glob allows, up to `brain.max_context`, and records its commit in `brain/added.json`. With no brain set, neither writes anything. Two `preflight` fixes: a non-string `brain.rules` entry FAILs cleanly, and a timeout on a local brain git call other than the fetch warns ([#131](https://github.com/jrcopeti/software-factory/pull/131)).
- Brain step 3, the leak check. A new shared `factory/bin/leakcheck.py` (listed in `manifest.json`) finds a run of `brain.leak_words` words from any text file in the brain, after lowercasing and collapsing whitespace, unless the base branch's tracked files already hold it or it holds a `brain.leak_allow` phrase. `gate` fails a branch whose added lines, PR body or commit messages hold one and names the brain file and phrase in `checks.md`. `job` runs it on every issue and PR comment and posts nothing on a match. `preflight` only warns about such runs already in the base branch. With no brain set none of them does anything ([#122](https://github.com/jrcopeti/software-factory/issues/122)).
- This repo turns its own brain on and raises its pr-tour threshold. `factory/config.json` gets the `brain` block with `path` set, and `pr_tour.when_files_over` goes from 5 to 9 here (the template default stays 5). The key-order test now compares the two configs in full.
- Brain step 1, the `brain` setting and its freshness. `templates/config.json` gets an optional `brain` block, off while `path` is `null`. `preflight` FAILs on an absolute path, a missing directory or a `rules` glob that matches nothing, fetches the brain and fast-forwards a clean checkout that is only behind, and warns when it is dirty, diverged or the fetch fails. `preflight --offline` skips the fetch, and `doctor` passes it (falling back for older installs) ([#127](https://github.com/jrcopeti/software-factory/pull/127)).

## v0.1.5

Released 2026-12-09 (tag `v0.1.5`).

- Step 20, the dashboard shows the installed version under the logo. It reads `installed.json` from the folder it is served from and shows `version` as recorded; a missing record, invalid JSON or a `version` that is not a non-empty string shows nothing ([#113](https://github.com/jrcopeti/software-factory/pull/113)).

## v0.1.4

Released 2026-12-09 (tag `v0.1.4`).

- Step 18, one source for settings, and install docs for an agent. Skills, agents and docs name `factory/config.json` keys instead of copying values. `sync-issues.py` reads the queue label from the config, `job`'s `SMALL-CONFLICT` line names the resolver's model, and the literal test checks the template's values too. New `INSTALL.md` walks a coding agent through an install, and the README's Quick start points at it in place of the manual install. `templates/README.md` says what goes in each profile file, and that a frontmatter `model:` must match the config; a test checks the agents'. `models.planning-epic` and `models.add-step` set the planning skills' model, and `preflight` fails when a skill's frontmatter differs. **Upgrading:** after `update`, add `planning-epic` and `add-step` to `models` in your `factory/config.json` (copy them from `templates/config.json`), or `preflight` fails and says which keys to add.
- Step 18b, `add-step` asks up to five questions ([#102](https://github.com/jrcopeti/software-factory/pull/102)). The limit goes from two to five, scaled to the request: few when it is clear, more when it is vague and unclear. It never guesses, and stays faster than the `planning-epic` grill.
- Step 19a, update check in the install guide ([#106](https://github.com/jrcopeti/software-factory/pull/106)). `INSTALL.md`'s "Updating later" starts with a check: it compares `version` in `factory/installed.json` with the newest tag and stops when the factory is already current, says so when the version is not a tag, and runs `doctor` from the newest tag and shows its `problem:` lines before the dry run and `--yes`.
- Step 19b, `doctor --check-update` ([#107](https://github.com/jrcopeti/software-factory/pull/107)). The opt-in flag asks GitHub for the newest `vX.Y.Z` tag and prints `update available: <installed> -> <latest>`, `up to date: <installed>`, or `could not check for an update` when the lookup fails; when the installed version is a commit hash or `unknown`, or the record is missing, it prints the latest tag and says it can't compare. It never changes the exit status, and plain `doctor` stays offline.

## v0.1.3

Released 2026-12-07 (tag `v0.1.3`).

- Step 17, dashboard on its own port. `factory/bin/dashboard` serves `factory/` with `http.server` on `127.0.0.1` only, on a port from 8000 to 8999 taken from a sha256 of the main worktree's path, so a job worktree gets the same port. A taken port moves to the next one, wrapping inside the range, and the script prints the dashboard URL. The README uses it in place of `python3 -m http.server`. ADR 7 records the decision.
- Step 16, install keeps runtime files out of git. `install` and `update` make sure the target has a `.gitignore` and append `/factory/jobs/` and `/.worktrees/` when missing (the unanchored forms count as present), and stop before writing if `.gitignore` is not a regular file. `doctor` flags a missing line and any file tracked under those paths, and prints `git rm -r --cached <path>` as the fix.
- Step 15a, the pr-tour spawn does the whole skill. One named pr-tour prompt block in the factory skill, used by the APPROVE bullet, the ESCALATE bullet and the refused-`approved` paragraph, tells the agent to read the diff, write the notes file, run `annotate.mjs`, render, and check `whatItDoes` and `fileNotes` are filled. It replies with the HTML path first, then the item count and the high items.
- Step 15, one-line installer. `install.sh` clones a release tag into a temporary directory, runs `bin/software-factory install` or `update` on the target with the arguments it was given, and deletes the clone. Set `SF_REF` to pick another tag. The README shows the `curl` command, the trust warning and the download-and-read form.

## v0.1.2

Released 2026-12-06 (tag `v0.1.2`).

- New logo ([#83](https://github.com/jrcopeti/software-factory/pull/83)). The README and the dashboard header show the new white-on-black wordmark, cropped to its text. The old `docs/assets/logo.png` is replaced and the copy embedded in `factory/dashboard.html` is updated.
- Step 14, dashboard shows the repo name ([#81](https://github.com/jrcopeti/software-factory/pull/81)). The dashboard header shows the repo's name above the `jobs/` line. Set it with `name` in `factory/config.json`; when it is empty the dashboard uses the repo of its jobs' issues.

## v0.1.1

Released 2026-12-06 (tag `v0.1.1`).

- Step 8j, add-step picks the number ([#76](https://github.com/jrcopeti/software-factory/pull/76)). `add-step` runs `next-number.py`: a follow-up gets the next letter, new work the next whole number, and the owner can pass a number to use. It asks at most two questions, and asks for a number when the script refuses.
- Step 8i, stage is a pipeline phase, step is a plan row ([#71](https://github.com/jrcopeti/software-factory/pull/71)). The agents, the factory skill and the dashboard comment now call intake, spec, build, gate, review and approve "stages", so "step" only means a row of a `PLAN.md`. `GLOSSARY.md` has a Stage entry and the order `epic → step → issue → job`.
- Logo in the dashboard header ([#78](https://github.com/jrcopeti/software-factory/pull/78)). The dashboard shows the logo, 44px high, instead of the words "Software factory", and the header is shorter than before. It is embedded in `factory/dashboard.html`, so no new file is installed.

## v0.1.0

Released 2026-12-06 (tag `v0.1.0`).

### Making it reusable

- Step 2, core vs profile ([#14](https://github.com/jrcopeti/software-factory/pull/14)). Anything specific to this project now lives in one file, `factory/project.md`, and every agent reads it. The agents themselves stay generic. `templates/` has starter profile files, and `manifest.json` lists which files are the core.
- Step 2a, prices and escalate paths ([#28](https://github.com/jrcopeti/software-factory/pull/28)). The model prices were checked, and `prices_checked` records the date. `.claude/*`, `factory/project.md` and `CLAUDE.md` are now escalate paths: the factory may edit them, but only the owner can approve a PR that does.
- Step 3, conventions ([#17](https://github.com/jrcopeti/software-factory/pull/17)). The rules for branches, commits, plans, devlogs and code review sit in `factory/conventions.md`. Agents and skills point there instead of at the owner's private notes.
- Step 6, installer ([#38](https://github.com/jrcopeti/software-factory/pull/38)). `bin/software-factory` can `install`, `update` and `doctor` another repo, and it records what it installed in `factory/installed.json`. Each command only shows what it would do unless you pass `--yes`, and `update` stops if you have edited a core file.

### Tests

- Step 4, tests for the job scripts ([#18](https://github.com/jrcopeti/software-factory/pull/18)). Unit tests in `tests/` run `job`, `route` and `gate` against a fake `gh`, with no network. They check which state moves are allowed, that nothing can merge by accident, the concurrency limit, branch names and the frontend setting.
- Step 5, tests for sync-issues ([#37](https://github.com/jrcopeti/software-factory/pull/37)). The same approach for `sync-issues.py`: creating, updating, labeling and closing issues, and the dry run. Reopening is tested only as a warning, because the script has no way to reopen an issue.

### Plans, settings and merging

- Step 4a, the plan and devlog move with the change ([#25](https://github.com/jrcopeti/software-factory/pull/25)). Every PR for an epic step marks its row in `PLAN.md` as `done`, adds a `DEVLOG.md` entry, and updates any docs and config it touches. The spec writer lists those edits up front, and the code reviewer fails a PR that skips them.
- Step 4b, concurrency is a setting ([#32](https://github.com/jrcopeti/software-factory/pull/32)). `concurrency` in `config.json` must be a positive whole number and defaults to 1. `job` and `preflight` refuse anything else. ADR 5 was rewritten around it.
- Step 4c, auto-merge is opt-in ([#33](https://github.com/jrcopeti/software-factory/pull/33)). `job merge <n>` merges an approved PR only when `auto_merge.enabled` is true, the checks are green, and no protected or escalate path changed. It brings the branch up to date with the base first. ADR 4 was amended and ADR 6 added.

### Reviewing and the dashboard

- Step 7, the builder uses verify-in-browser ([#39](https://github.com/jrcopeti/software-factory/pull/39)). If the target project has `.claude/skills/verify-in-browser/`, the builder checks its own pages with it, as the UX and UI reviewers already did.
- Step 7a, pr-tour on escalation ([#35](https://github.com/jrcopeti/software-factory/pull/35)). When the approver escalates a PR that changes more than `pr_tour.when_files_over` files, the factory builds a pr-tour and hands the owner the path to it.
- Step 7b, dashboard status colors ([#36](https://github.com/jrcopeti/software-factory/pull/36)). An approved job now shows "MERGE IT" in green with a green border, and needs-info is yellow. Needs-human stays red.

### Fewer stuck jobs

- Step 8a, a missing review file no longer stalls a job ([#48](https://github.com/jrcopeti/software-factory/pull/48)). If a reviewer finishes without writing its `review-<r>.md`, the factory resumes it once, then respawns it once, then sends the job to `needs-human`. Every `reviewer-*.md` now says to write the file before replying, and when `job` refuses to continue it prints what to do for each missing reviewer.
- Step 8b, plan, devlog and changelog conflicts resolve by script ([#52](https://github.com/jrcopeti/software-factory/pull/52)). When a merge conflict touches only `PLAN.md`, `DEVLOG.md` or `CHANGELOG.md`, `job` keeps both sides, runs the gate, pushes, and posts the changed hunks on the PR. An approved job stays approved. The new `job sync-base <n>` does this sync without merging the PR, and the factory skill uses it when a PR conflicts.
- Step 8c, small conflicts skip the rebuild ([#53](https://github.com/jrcopeti/software-factory/pull/53)). A conflict the script can't resolve goes to one resolver agent, as long as it sits in files on neither path list and stays within `conflicts.small_lines` lines (20 by default). `job resolve-check` refuses a resolution that changes a file that didn't conflict, or too many lines. Otherwise the job gates, pushes, and reviews only the merge commit. `job` and `preflight` check the new `conflicts` block, and `templates/config.json` includes it.
- Step 8e, a malformed review file has a way out ([#51](https://github.com/jrcopeti/software-factory/pull/51)). A review file with no verdict on its first line no longer blocks `advance needs-human` from `review`. `decision.md` names each reviewer whose file is missing or malformed.

### Skills, auto-merge and config

- Step 8d, the add-step skill ([#54](https://github.com/jrcopeti/software-factory/pull/54)). `.claude/skills/add-step/` adds one lettered step to an existing epic without the full grilling. It asks at most one question (a missing "Done when"), adds one row to the Steps table and one `DEVLOG.md` entry, and opens the plan PR. After the owner merges, it runs `sync-issues.py`, first as a dry run and then with `--yes`. It never files an issue before the merge, never merges, and never starts the factory. `planning-epic` points to it for a single step.
- Step 8g, the orchestrator merges after approval when auto-merge is on ([#64](https://github.com/jrcopeti/software-factory/pull/64)). With `auto_merge.enabled` true, the factory skill runs `job merge <issue>` right after `approved`. It calls it at most 3 times, running `gh pr checks <pr> --watch` in between. A PR it merged gets no pr-tour, while an unmerged or `needs-human` PR gets one as usual. Failing checks and other refusals are reported without a retry, and exit code 3 follows the resolver path.
- Step 8h, values come from `factory/config.json` ([#67](https://github.com/jrcopeti/software-factory/pull/67)). Skills, agents and docs now name config keys (`models.*`, `labels.*`, `ports.*`, `pr_tour.when_files_over`) instead of repeating their values, and `conflicts` is documented as optional. `tests/test_config_literals.py` fails on a bare value that the config owns, and `tests/config_literals.allow` lists the defaults kept on purpose.
