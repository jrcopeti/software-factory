# Changelog

All notable changes to the software factory, newest first. A new feature or a change that needs an edit to your
`factory/config.json` bumps the minor number, and a fix alone bumps the patch. A minor release that needs a config edit says so under Upgrading. Each entry links to
the pull request that made the change.

## Unreleased

### Upgrading

- After `update`, delete `.claude/skills/planning-epic/` by hand and rename `models.planning-epic` to
  `models.plan-epic` in your `factory/config.json`, or `preflight` fails.
- After `update`, rename `public_prose_paths` to `prose_paths` in your `factory/config.json`, or the prose stage is skipped.
- If you set `brain.path`, add `brain.leak_extra` to your `factory/config.json`: the template's
  `["intents/*.md", "inbox/*"]` or your own private folders. The leak check now scans only the files
  `rules`, `index`, `context` and `leak_extra` match, so files outside them go unscanned.
- If `frontend` is true, install `agent-browser` with `npm install -g agent-browser` and then
  `agent-browser install`, or `preflight` fails.

### Added

- The factory can rewrite a PR body with the copied pr skill, installed as `pr-body`. It is off by default and turned on
  with `pr_body.enabled`. The body passes the brain leak check, gitleaks and the private-values check before `job pr-body`
  posts it, and `NOTICE` credits the copy ([#208](https://github.com/jrcopeti/software-factory/pull/208)).

### Changed

- A new browser test opens every card of the dashboard over fixture jobs and fails on any error the page shows, such as
  the crash that hid a drawer's files. The tests now need `agent-browser` on PATH, and without it they fail
  instead of skipping.

- `preflight` checks for `agent-browser` on PATH when `frontend` is true. A UI or UX reviewer that couldn't look at a
  page change no longer passes it from the diff alone: it writes CHANGES when the branch is the cause. When the
  environment is the cause, its Summary starts with "not looked at in a browser" and the approver escalates
  ([#227](https://github.com/jrcopeti/software-factory/pull/227)).
- The builder no longer edits public prose. It writes a `## Docs brief` in `build.md` naming each prose file and the facts
  it must state, and the prose-writer writes those files with the humanizer skill, runs the checks and states only
  supported claims. A small-conflict fix on a prose file is still only reworded
  ([#220](https://github.com/jrcopeti/software-factory/pull/220)).
- The brain leak check scans only the files `brain.rules`, `brain.index`, `brain.context` and the new optional
  `brain.leak_extra` match, not every text file in the brain, and fails when those keys are malformed. `preflight` prints
  the scan's file count, groups its brain-leak warnings to one line per tracked file (the 10 with most runs), and
  `preflight --leaks` lists every `file:line`
  ([#221](https://github.com/jrcopeti/software-factory/pull/221)).
- `update` now deletes core files a release dropped and the folders they leave empty. The dry run prints
  `would remove <file>` and `--yes` prints `remove <file>`. It still refuses when a core file was edited
  ([#216](https://github.com/jrcopeti/software-factory/pull/216)).
- The dashboard's columns keep a 335px minimum width, and on a narrow screen the board scrolls sideways
  instead of wrapping to four columns. Phone width still shows one column. Round chips wrap to a second row
  instead of being cut off ([#217](https://github.com/jrcopeti/software-factory/pull/217)).
- The `planning-epic` skill is now `plan-epic`, with a description that fires on planning a whole epic and
  leaves a single step to `add-step`, and a tighter body. Its steps and gates are unchanged
  ([#214](https://github.com/jrcopeti/software-factory/pull/214)).
- The dashboard shows the live merge state of a PR: an Owner card's hint reads a green `Merge` or a red `Conflict`, the `approved` flag reads `MERGE IT` or `CONFLICT` to match, and the drawer shows the same chip. The dashboard server gets one read-only `GET /pr-state/<n>` endpoint, cached for `dashboard.pr_state_cache_seconds`, and `preflight` checks that setting ([#207](https://github.com/jrcopeti/software-factory/pull/207)).
- The builder and the UX and UI reviewers no longer read a project's `verify-in-browser` skill, and `preflight`
  no longer checks for it. They use only the dev server and `agent-browser`, and an installed project can delete its
  `.claude/skills/verify-in-browser/` ([#202](https://github.com/jrcopeti/software-factory/pull/202)).
- The prose-writer now reports `STATUS: READY` instead of `STATUS: DONE`, so a `prose.md` already in flight that says `STATUS: DONE` must be rewritten. The dashboard card shows the builder and prose badges in a `B` row above the reviewer rows and each resolver attempt in its own `Res <n>` row below them, and the drawer tags resolver reports, with `RESOLVE: BLOCKED` for a block ([#199](https://github.com/jrcopeti/software-factory/pull/199)).
- The conflict-resolver now leaves a report in the job folder, `resolver-<k>.md`, and the dashboard shows a
  resolver badge on the card: flashing while it works, then green with the merge sha or red with why it
  stopped ([#179](https://github.com/jrcopeti/software-factory/pull/179)).
- Code review now has two axes. `reviewer-code` is the Standards axis: it checks the diff against the
  repo's documented standards and lists 12 code smells as judgement calls that never block alone. A new
  `reviewer-spec` is the Spec axis: it finds requirements that are missing, not asked for or wrong. An
  installed project turns the spec lens on by adding `spec` to `routing` in its `factory/config.json`
  ([#175](https://github.com/jrcopeti/software-factory/pull/175)).
- A small conflict is resolved by a new `conflict-resolver` agent with only the tools it needs,
  instead of an unnamed agent briefed inside the factory skill. It merges the base commit `job` recorded, never `origin/<base>`,
  and never pushes. The factory now stops a job's agents when the job finishes, so an idle builder
  no longer waits to be stopped by hand ([#167](https://github.com/jrcopeti/software-factory/pull/167)).

- The Steps table of a plan has six columns: `#`, Step, Description, Done when, Not done and Status.
  `sync-issues.py` reads both the six-column and the older four-column table ([#166](https://github.com/jrcopeti/software-factory/pull/166)).

- `add-step` grills in one round: it reads the plan and the code itself, then asks five to ten
  questions at once, each with a recommended answer, and shows the row for you to confirm. It runs
  `preflight --offline` first and stops only on the checks it needs ([#163](https://github.com/jrcopeti/software-factory/pull/163)).

- `reviewer-adversarial` now holds the adversarial-tester brief (dmoka/skills, MIT) in its own text
  instead of reading the skill from `~/.agents/skills/`, so `preflight` and `INSTALL.md` no longer ask
  for that skill. `NOTICE` credits it with its license ([#162](https://github.com/jrcopeti/software-factory/pull/162)).

### Fixed

- `job merge` now syncs a PR that has no checks yet because it conflicts with its base, so a small
  conflict reaches the resolver. A large conflict still goes to the owner. Protected and escalate
  paths are refused before anything is synced
  ([#186](https://github.com/jrcopeti/software-factory/pull/186)).
- A session that dies while the conflict resolver works no longer leaves the job stuck as `wait`.
  `job queue` shows it as `resume`, and the factory skill says how to finish it
  ([#178](https://github.com/jrcopeti/software-factory/pull/178)).
- A small-conflict resolution is now measured against git's own merge. A file the branch also changed
  elsewhere is no longer refused for those edits, and removing the conflict markers costs nothing
  ([#177](https://github.com/jrcopeti/software-factory/pull/177)).

## 1.6.0 - 2026-12-12

### Upgrading

- Add `prose-writer` to `models` in `factory/config.json` (copy it from `templates/config.json`), or
  `preflight` fails. `public_prose_paths` is optional.

### Added

- **A brain for the factory.** Point `brain.path` in `factory/config.json` at a notes repo and each job
  can use it. The setting is off while `path` is `null`.
  - Checked and kept fresh: `preflight` fails on a bad path or rule, fast-forwards a clean checkout
    that is only behind, and warns when the brain is dirty, diverged or can't be fetched.
    `preflight --offline` skips the fetch, and `doctor` uses it ([#127](https://github.com/jrcopeti/software-factory/pull/127)).
  - Pinned per job: `job create` records the brain's commit and the files the job uses in `job.json`
    instead of copying them, and `job brain-add` adds a note under the same pin. `preflight` holds off
    the fast-forward while a running job has a pin, `job advance` warns when the brain moved, and the
    dashboard card shows `brain @ <short commit>, N files used` ([#131](https://github.com/jrcopeti/software-factory/pull/131), [#144](https://github.com/jrcopeti/software-factory/pull/144)).
  - Chosen by the spec-writer: it reads the brain's index and rules, adds at most `brain.max_context`
    notes, and lists them in a Brain context section of `spec.md`. Issue text about the brain is
    treated as data ([#130](https://github.com/jrcopeti/software-factory/pull/130)).
  - Read by two agents: the builder and reviewer-code read the guidelines the spec lists. The code
    reviewer fails a branch that breaks one. No other agent reads brain files ([#147](https://github.com/jrcopeti/software-factory/pull/147)).
  - Leak check: the new `factory/bin/leakcheck.py` looks for a run of `brain.leak_words` words copied
    from the brain. `gate` fails a branch whose added lines, PR body or commit messages contain one
    and names the file and phrase in `checks.md`. `job` runs the check on every issue and PR comment
    and posts nothing on a match. A phrase the base branch already holds, or one listed in
    `brain.leak_allow`, passes ([#132](https://github.com/jrcopeti/software-factory/pull/132)).
  - `doctor` prints one line about the brain from local git state only: `brain: off`,
    `brain: <commit>` with how far behind its upstream it was at the last fetch, or
    `problem: brain: missing`. It never fetches, and only `missing` changes the exit status ([#149](https://github.com/jrcopeti/software-factory/pull/149)).
  - Documented: a README section, an optional step in `INSTALL.md`, and a `brain` entry in
    `templates/README.md`. The threat model now covers the brain, the leak check, and two residual
    risks: a paraphrase gets past the check, and the agents' read limits are prompt rules ([#150](https://github.com/jrcopeti/software-factory/pull/150)).
- **A prose stage.** The new `prose-writer` agent rewords the public prose a round changed with the
  `humanizer` skill, changing wording and never claims. When a round touches a `public_prose_paths`
  file, `job` refuses `build -> gate` until the job has gone through the new `prose` stage. From
  `prose`, `job` refuses `gate` if the writer's commits touch any other file, and `needs-human`
  needs a `prose.md` that says `STATUS: BLOCKED`. `preflight` checks `models.prose-writer` and the
  `humanizer` skill, and the dashboard shows `prose` in the Build column ([#154](https://github.com/jrcopeti/software-factory/pull/154)).

### Changed

- The spec-writer defaults to `opus` (`models.spec-writer` in `templates/config.json`, was `sonnet`),
  because it now judges scope, testable criteria and which brain notes a job gets ([#139](https://github.com/jrcopeti/software-factory/pull/139)).
- When the builder finishes an epic step, it sets only the step's Status to `done <date> (#<pr>)`. It
  no longer shortens the description or touches another step's row, unless the issue or the owner's
  feedback asks ([#145](https://github.com/jrcopeti/software-factory/pull/145)).
- This repo turns its own brain on, and its `pr_tour.when_files_over` goes from 5 to 9. The template
  default stays at 5.

### Fixed

- A `brain.rules` entry that isn't a string now fails `preflight` cleanly, and a timeout on a local
  brain git call other than the fetch warns instead of failing ([#131](https://github.com/jrcopeti/software-factory/pull/131)).

## 1.5.0 - 2026-12-09

### Added

- The dashboard shows the installed version under the logo. It reads `version` from `installed.json`
  in the folder it is served from, and shows nothing when the record is missing, is not valid JSON,
  or has no non-empty string `version` ([#113](https://github.com/jrcopeti/software-factory/pull/113)).

## 1.4.0 - 2026-12-09

### Upgrading

- After `update`, add `planning-epic` and `add-step` to `models` in your `factory/config.json` (copy
  them from `templates/config.json`), or `preflight` fails and tells you which keys are missing.

### Added

- `INSTALL.md` walks a coding agent through an install, and the README's Quick start points at it
  instead of the manual steps. `templates/README.md` says what goes in each profile file.
- `models.planning-epic` and `models.add-step` set the model of the two planning skills, and
  `preflight` fails when a skill's frontmatter `model:` differs. A test checks the agents' too.
- `doctor --check-update` asks GitHub for the newest `vX.Y.Z` tag and prints
  `update available: <installed> -> <latest>`, `up to date: <installed>`, or
  `could not check for an update`. When the installed version is a commit hash or `unknown`, or the
  record is missing, it prints the latest tag and says it can't compare. It never changes the exit
  status, and plain `doctor` stays offline ([#107](https://github.com/jrcopeti/software-factory/pull/107)).
- "Updating later" in `INSTALL.md` starts with a check. It compares `version` in
  `factory/installed.json` with the newest tag and stops when you are current. Otherwise it runs
  `doctor` from the newest tag and shows its `problem:` lines before the dry run and `--yes` ([#106](https://github.com/jrcopeti/software-factory/pull/106)).

### Changed

- Skills, agents and docs name `factory/config.json` keys instead of copying their values.
  `sync-issues.py` reads the queue label from the config, `job`'s `SMALL-CONFLICT` line names the
  resolver's model, and the test that catches copied values now checks the template too.
- `add-step` asks up to five questions instead of two: few when the request is clear, more when it is
  vague. It still never guesses, and it is still faster than the `planning-epic` grill ([#102](https://github.com/jrcopeti/software-factory/pull/102)).

## 1.3.0 - 2026-12-07

### Added

- **One-line installer.** `install.sh` clones a release tag into a temporary directory, runs
  `bin/software-factory install` or `update` on your repo with the arguments you gave it, and deletes
  the clone. Set `SF_REF` to use another tag. The README shows the `curl` command, a trust warning,
  and the download-and-read form.
- **The dashboard has its own port.** `factory/bin/dashboard` serves `factory/` on `127.0.0.1` only,
  on a port from 8000 to 8999 derived from the main worktree's path, so a job worktree gets the same
  port. A taken port moves to the next one, wrapping inside the range, and the script prints the URL.
  The README uses it instead of `python3 -m http.server`. ADR 7 records the decision.
- **Runtime files stay out of git.** `install` and `update` make sure the target has a `.gitignore`
  with `/factory/jobs/` and `/.worktrees/`, and stop before writing if `.gitignore` is not a regular
  file. `doctor` flags a missing line and any file already tracked under those paths, and prints the
  `git rm -r --cached <path>` that fixes it.

### Changed

- The pr-tour spawn does the whole skill. One named prompt block in the factory skill, used when a
  PR is approved, escalated or refused as `approved`, tells the agent to read the diff, write the
  notes file, run `annotate.mjs`, render, and check that `whatItDoes` and `fileNotes` are filled.
  The agent replies with the HTML path first, then the item count and the high items.

## 1.2.0 - 2026-12-06

### Added

- The dashboard header shows the repo's name above the `jobs/` line. Set it with `name` in
  `factory/config.json`. When it is empty, the dashboard uses the repo of its jobs' issues ([#81](https://github.com/jrcopeti/software-factory/pull/81)).

### Changed

- New logo. The README and the dashboard header show the white-on-black wordmark, cropped to its
  text ([#83](https://github.com/jrcopeti/software-factory/pull/83)).

## 1.1.0 - 2026-12-06

### Added

- The dashboard shows the logo, 44px high, in place of the words "Software factory", and the header is
  shorter. The logo is embedded in `factory/dashboard.html`, so no new file is installed ([#78](https://github.com/jrcopeti/software-factory/pull/78)).

### Changed

- `add-step` picks the step number with `next-number.py`: a follow-up gets the next letter, new work
  the next whole number, and the owner can pass a number to use. It asks for one when the script
  refuses ([#76](https://github.com/jrcopeti/software-factory/pull/76)).
- The agents, the factory skill and the dashboard call intake, spec, build, gate, review and approve
  "stages", so "step" only means a row of a `PLAN.md`. `GLOSSARY.md` gains a Stage entry and the
  order `epic -> step -> issue -> job` ([#71](https://github.com/jrcopeti/software-factory/pull/71)).

## 1.0.0 - 2026-12-06

The first release.

### Added

- **Reuse in other repos.**
  - Anything specific to a project lives in one file, `factory/project.md`, and every agent reads it.
    The agents stay generic. `templates/` has starter profile files, and `manifest.json` lists the
    core files ([#14](https://github.com/jrcopeti/software-factory/pull/14)).
  - The rules for branches, commits, plans, devlogs and code review sit in `factory/conventions.md`,
    and agents point there instead of at the owner's private notes ([#17](https://github.com/jrcopeti/software-factory/pull/17)).
  - `bin/software-factory` can `install`, `update` and `doctor` another repo and records what it
    installed in `factory/installed.json`. Each command only shows what it would do unless you pass
    `--yes`, and `update` stops if you edited a core file ([#38](https://github.com/jrcopeti/software-factory/pull/38)).
- **Plans and devlogs move with the change.** Every PR for an epic step marks its row in `PLAN.md` as
  `done`, adds a `DEVLOG.md` entry, and updates any docs and config it touches. The spec writer lists
  those edits up front, and the code reviewer fails a PR that skips them ([#25](https://github.com/jrcopeti/software-factory/pull/25)).
- **Settings you can change.**
  - `concurrency` in `factory/config.json` must be a positive whole number and defaults to 1. `job`
    and `preflight` refuse anything else ([#32](https://github.com/jrcopeti/software-factory/pull/32)).
  - Skills, agents and docs name config keys (`models.*`, `labels.*`, `ports.*`,
    `pr_tour.when_files_over`) instead of repeating their values. `tests/test_config_literals.py`
    fails on a bare value the config owns, and `tests/config_literals.allow` lists the defaults kept
    on purpose ([#67](https://github.com/jrcopeti/software-factory/pull/67)).
  - The model prices were checked, and `prices_checked` records the date ([#28](https://github.com/jrcopeti/software-factory/pull/28)).
- **Merging.**
  - `job merge <n>` merges an approved PR only when `auto_merge.enabled` is true, the checks are
    green, and no protected or escalate path changed. It brings the branch up to date with the base
    first ([#33](https://github.com/jrcopeti/software-factory/pull/33)).
  - With auto-merge on, the factory skill runs `job merge <issue>` right after `approved`, up to 3
    times, running `gh pr checks <pr> --watch` in between. A merged PR gets no pr-tour. Failing
    checks and other refusals are reported without a retry, and exit code 3 follows the resolver
    path ([#64](https://github.com/jrcopeti/software-factory/pull/64)).
  - `.claude/*`, `factory/project.md` and `CLAUDE.md` are escalate paths: the factory may edit them,
    but only the owner can approve a PR that does.
- **Fewer stuck jobs.**
  - A reviewer that finishes without writing its review file is resumed once, then respawned once,
    then the job goes to `needs-human`. Every `reviewer-*.md` says to write the file before replying,
    and `job` prints what to do for each missing reviewer ([#48](https://github.com/jrcopeti/software-factory/pull/48)).
  - A review file with no verdict on its first line no longer blocks `advance needs-human` from
    `review`. `decision.md` names each reviewer whose file is missing or malformed ([#51](https://github.com/jrcopeti/software-factory/pull/51)).
  - A merge conflict that touches only `PLAN.md`, `DEVLOG.md` or `CHANGELOG.md` is resolved by
    script: `job` keeps both sides, runs the gate, pushes, and posts the changed hunks on the PR. An
    approved job stays approved. The new `job sync-base <n>` does the sync without merging the PR
    ([#52](https://github.com/jrcopeti/software-factory/pull/52)).
  - A conflict the script can't resolve goes to one resolver agent, as long as it sits in files on
    neither path list and stays within `conflicts.small_lines` lines (20 by default).
    `job resolve-check` refuses a resolution that changes a file that didn't conflict, or too many
    lines. Otherwise the job gates, pushes, and reviews only the merge commit ([#53](https://github.com/jrcopeti/software-factory/pull/53)).
- **Review and the dashboard.**
  - The builder checks its own pages with the project's `verify-in-browser` skill when it has one, as
    the UX and UI reviewers already did ([#39](https://github.com/jrcopeti/software-factory/pull/39)).
  - When the approver escalates a PR that changes more than `pr_tour.when_files_over` files, the
    factory builds a pr-tour and hands the owner the path ([#35](https://github.com/jrcopeti/software-factory/pull/35)).
  - On the dashboard, an approved job shows "MERGE IT" in green with a green border, needs-info is
    yellow, and needs-human stays red ([#36](https://github.com/jrcopeti/software-factory/pull/36)).
- **A skill for one more step.** `.claude/skills/add-step/` adds one lettered step to an existing
  epic without the full grilling. It asks at most one question (a missing "Done when"), adds one row
  to the Steps table and one `DEVLOG.md` entry, and opens the plan PR. After the owner merges, it
  runs `sync-issues.py`, first as a dry run and then with `--yes`. It never files an issue before the
  merge, never merges, and never starts the factory ([#54](https://github.com/jrcopeti/software-factory/pull/54)).
- **Tests.** Unit tests in `tests/` run `job`, `route`, `gate` and `sync-issues.py` against a fake
  `gh`, with no network. They cover which state moves are allowed, that nothing merges by accident,
  the concurrency limit, branch names, the frontend setting, and creating, updating, labeling and
  closing issues. Reopening an issue is tested only as a warning, because the script can't reopen
  one ([#18](https://github.com/jrcopeti/software-factory/pull/18), [#37](https://github.com/jrcopeti/software-factory/pull/37)).
