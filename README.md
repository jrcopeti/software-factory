<p align="center"><img src="docs/assets/logo.png" width="300" alt="software factory"></p>

[![ci](https://github.com/jrcopeti/software-factory/actions/workflows/ci.yml/badge.svg)](https://github.com/jrcopeti/software-factory/actions/workflows/ci.yml)

A software factory for Claude Code. You label a GitHub issue `factory`, and a line of agents takes it
through intake, spec, build, gate, review and approve, then opens one pull request for it. The owner
merges by default. If you would rather not, a setting in `factory/config.json` lets the factory merge
approved PRs itself. This repo is also the first project that runs it: it builds its own issues.

![The factory dashboard, with jobs moving from intake to done](docs/assets/dashboard.png)

## Quick start

Open Claude Code (or another coding agent) in the repo you want the factory in, and ask it to
follow the install guide:

```
Install the software factory in this repo by following
https://github.com/jrcopeti/software-factory/blob/main/INSTALL.md
```

The agent checks the project, runs the installer from the newest release tag, fills in the three
profile files with you ([templates/README.md](templates/README.md) says what goes in each), verifies
the result and hands you the branch to merge. You need Python 3.10 or newer first on your PATH and
`gh` logged in. The factory works with SHA-1 Git repositories for now: `preflight` fails on any other
object format. To update later, ask it for the "Updating later" section of the same guide.
`install.sh … doctor . --check-update` checks the install and says whether a newer release exists.
`doctor` also prints one line about the brain: off, its commit and how far behind it is as of the last fetch, or a problem when the path is gone.

Once the install is merged, start a new Claude Code session in the repo and run:

```
/factory run
```

The factory builds every open issue with the queue label, as many at once as `concurrency` allows. Watch the jobs on the dashboard:

```sh
factory/bin/dashboard
```

It prints the URL to open; each project gets its own port, so several dashboards can run at once. The installed version from `factory/installed.json` shows beside the logo, and nothing shows when there is no such file. The server works out every card, and about every two seconds the page fetches one `board.json` from it and draws it. An open drawer also asks the server for the job's file list (`job/<id>.json`) on each poll, so a file's tone marker follows its first line (a dot for good, a square for a warning, a diamond for a stop, a hollow ring for none), and the drawer's header shows when the job started and, once it has ended, when it ended, as `DD/MM/YYYY HH:MM:SS` in local time on a 24-hour clock, whatever the browser's language, such as `24/12/2026 09:05:07`. A job folder whose `job.json` can't be read shows as a problem (a red status bar and a banner line), and the other cards still draw. The same goes for a `job.json` holding `NaN`, `Infinity` or a number beyond a float's range, and for a second job folder whose id an earlier folder already uses. A `job.json` with a UTF-8 BOM is read normally. A `job.json` whose fields the card can't use (a string `round` or a non-numeric `cost_usd`, for example), a `cost_usd` string that reads as NaN or infinity (such as `"NaN"` or `"1e999"`), or a `round` above 100 shows as a problem line with no card. A card waiting on the owner or on the issue's author, and a card whose PR is ready to merge, has a coloured gradient border and a soft glow. A running card has a blue-violet gradient border with no glow and a pulsing dot. A gate or reviewer chip whose stage is running has a solid blue border and pulses like the builder badge. A dashed chip means not started and never moves. Under reduced motion the pulse stops. Each state is also named in words: the `MERGE IT`, `your call`, `asked author` and `rejected` flags, a hint line on cards that wait on the owner, and a struck-through title on a rejected job. So the states can be told apart without colour. The link row on a card and in the drawer reads `Issue #<n>`, `PR #<n>`, `PR Tour`, then the PR status chip. `PR Tour` shows on any card whose job has a pr-tour file for its PR, Done and archived cards included, and opens the tour in a new tab. Every card that has a PR and is not in the Done column shows one PR status chip, after the links, and the drawer shows the same chip. The words are `Draft`, `Open`, `Mergeable`, `Conflict`, `Merged` and `Closed`, and an open draft reads `Draft` even when it conflicts. When `gh` can't answer, there is no chip. The dashboard server asks `gh` in the background every `dashboard.pr_state_cache_seconds` and the board carries the last answer, so the page never waits on `gh`. The `approved` flag always reads `MERGE IT`. Each card shows the job's API-equivalent cost and, after it, the tokens its agents used as one bare figure, such as `870`, `12.3k` or `1.2M`. Hovering over the figure shows the four counts: input, output, cache write and cache read. The top bar shows, on the right beside the status line, how many jobs are running, their total cost and their total tokens, counted over the jobs on the board. The total ends with `<n> tokens`, such as `1.2M tokens`, and the figure is a zero when no listed job has a token count. On a phone a total too long for one line wraps at its spaces, so the page never scrolls sideways. A job that finished before token counting was added has no token count, so its card shows the cost and no token figure, and it adds nothing to the top bar's total. A job synced after token counting was added that has no transcript shows `0`. The footer keeps only the three `/factory` commands. The Build column also shows jobs in `prose`.

To tidy finished jobs, run `factory/bin/job archive <job>...`, where `<job>` is a job id, an issue number or a step name. It marks merged or rejected jobs as archived. `job archive --all` archives every finished job, and `job archive --older-than <days>` archives those that ended more than that many whole days ago (0 or more). A finished job with no ended time is left alone. A job that is not yet merged or rejected is refused: if you name one, the command exits non-zero and changes no job. A named job already archived is skipped with a line saying so, and each run ends with a count of jobs changed. `factory/bin/job unarchive <job>...` undoes it and marks the job as kept, so `--auto` never archives it again. Archiving it by hand (by name, `--all` or `--older-than`) clears that mark. `factory/bin/job archive --auto` archives the merged and rejected jobs that ended more than `dashboard.archive_after_days` days ago, and `/factory run` runs it once at the start of each run. It prints only a count line, such as `1 job archived`, and with the key missing or `0` it does nothing and prints nothing. Answering a question or resuming one job doesn't archive anything. Each change is logged in the job's `events.jsonl`. Archiving changes no stage and moves no folder.

The dashboard page does the same from the browser. Each card in the Done column has an archive button, named `Archive <job id>` for screen readers. Click it, or press Enter or Space on it, and the dashboard server runs `job archive` for that job. The card leaves the board on the next refresh, about two seconds later, and the top bar's totals drop with it. A Board / Archive switch in the top bar replaces the old header link. Its Archive side shows the number of archived jobs, 0 included, leads to `/archived-jobs`, and is drawn as the filled pill while that view is on screen. That page lists the archived jobs, newest first, as a grid of the same cards. Each one shows `ended` and the local date the job ended, and has an unarchive button named `Unarchive <job id>`. Unarchiving works like `job unarchive`: the job goes back to the Done column and is marked as kept, so auto-archive leaves it alone. Clicking an archived card opens its drawer, as on the board, and the top bar's totals count only the archived jobs. They read `<n> archived` with those jobs' cost and tokens. The switch leads back to the board. The buttons never open the drawer. When a request starts, the status line drops any earlier error and shows `archive <job id>…` or `unarchive <job id>…` until the answer or the next refresh. If a request fails, the status line shows the server's message in red, or `HTTP <status>` when the server sent none, until the next archive or unarchive request.

The dashboard has a dark and a light theme. With no choice made, it follows the system's light or dark setting, read once when the page loads, so a system change while the page is open takes effect on the next load. A 32px icon button at the right end of the header, after the status line, switches the theme. It shows a moon in dark and a sun in light, and its screen-reader name says which theme it switches to: `Switch to light theme` or `Switch to dark theme`. The browser keeps your choice in its local storage for the site, so the choice wins over the system setting on later visits, and the page opens straight in that theme with no flash of the other. If the browser blocks storage, the page follows the system setting and a toggle lasts only until you reload. The toggle is on both the board and the archive.

A currency button just before the theme toggle shows `€` or `$`, the currency on screen, and its screen-reader name says which one it switches to: `Switch to dollars` or `Switch to euro`. It converts the card costs, the drawer header's cost and the top bar's total, which still says `API-equivalent`. The rate is `dashboard.eur_per_usd`. Euro shows until you choose, and the browser remembers the choice. With storage blocked, a click lasts until reload. Without the key, or with a value that isn't a number above 0, the page shows dollars and no button. `job.json`, `job summary` and the reports stay in dollars. The server reads the key on each refresh, so an edit shows without a restart.

The page uses the DM Sans typeface, which ships with the factory, so the page still loads nothing from the internet. Its licence (SIL Open Font License) is installed beside it as `factory/dashboard/dm-sans-OFL.txt`. Columns are rounded trays that scroll sideways on a wide window and stack as one column on a phone. The drawer keeps its shape and slides over the board.

If you contribute to this repo itself, run `git config core.hooksPath .githooks` in your clone and
`brew install gitleaks exiftool` once. The hooks block secrets, personal data and image metadata.

## Using it

Five steps, from an idea to a merged PR. Run them in Claude Code, in the target repo.

1. **Plan an epic.** Say "plan an epic". The `plan-epic` skill grills you, writes
   `docs/<topic>/PLAN.md` and `DEVLOG.md`, and opens a plan PR. Review it and merge it yourself.
2. **Add a step later.** Say "add a step". The `add-step` skill reads the plan and code itself, asks
   you one round of five to ten questions with its recommended answers, adds one row to the plan,
   and opens a plan PR the same way.
3. **File the issues.** The skill dry-runs `sync-issues.py` before it opens the plan PR, so a row the
   script would refuse never gets merged. After you merge and say so, it runs the dry run again and,
   when that is clean, runs it with `--yes`. You can run it yourself:

   ```sh
   .claude/skills/plan-epic/scripts/sync-issues.py docs/<topic>/PLAN.md          # dry run
   .claude/skills/plan-epic/scripts/sync-issues.py docs/<topic>/PLAN.md --yes    # file them
   ```

   Each step that isn't done becomes an issue with the queue label (`labels.queue`). A step only you can do goes
   in `--no-factory`, and gets no label.
4. **Run the factory.** Run `/factory run`, or `/factory run <n>` for one issue. Each issue gets its
   own job and one PR. Watch the dashboard. Before any job, `preflight` fetches the base branch
   (`base_branch`) and warns when the checkout is behind it, has diverged from it or is on another
   branch. The fetch uses an explicit refspec, so `origin/<base>` moves even in a clone whose
   `remote.origin.fetch` doesn't map the base. The warnings never make preflight fail. When the
   checkout is on the base branch with no tracked changes and is only behind, the factory skill
   runs `git merge --ff-only refs/remotes/origin/<base>` itself, without fetching again, and runs
   preflight again. It stops and shows you the warning when the base has diverged, the checkout is on another
   branch or has tracked changes, the merge fails, or the second run still says behind. After a
   fast-forward that changed anything under `.claude`, `CLAUDE.md` or `AGENTS.md`, it also stops
   and asks you to start a new session, because this session loaded the old skill, agents and
   project instructions. On a line saying the fetch failed or the bases can't be compared, it goes
   on with the checkout as it is and shows you the line. `--offline` skips the fetch and the
   behind check, but still warns when the checkout is on another branch.
5. **Get it merged.** By default you merge each approved PR, and the card shows the PR's status chip (for example
   `Mergeable` or `Conflict`), and the approved card's flag reads `MERGE IT`. If you set `auto_merge.enabled` to `true` in `factory/config.json`, the factory merges an
   approved PR itself when its checks are green and it touches no protected or escalate path. A PR
   that does touch one always waits for you.

## How a change gets through

Work starts with a plan. The `plan-epic` skill grills the owner, writes a `PLAN.md` and
`DEVLOG.md`, and opens a plan PR. Once the owner merges it, each step becomes an issue with
the queue label. The `add-step` skill does the same for a single new step, with one round of questions in place of the long grill.

Then `/factory run` takes the issues, `concurrency` at a time:

![The workflow: planning files one issue per step in the issue queue, and each issue runs through intake, spec, build, prose, gate, review and approve, then the PR extras (PR body, tour and recheck) and the merge, by the owner or by auto-merge. A gate FAIL goes back to build as a fix pass, and a failed review starts a new round. The review lenses are code, spec, adversarial, mutant, security, UX and UI. Intake, build, gate, review, approve and approved can park at needs-human, intake at needs-info, and intake, needs-info, needs-human and approved can end at rejected. sync-base runs if the base moves](docs/assets/workflow.png)

- One script decides every move. After each agent or script, the orchestrator runs `job next`, which prints
  the next stage, what runs there and the prompt, and does what it prints. `job advance` takes only that pick
  and refuses any other stage, except the owner's own moves and `needs-human` for a review still missing or
  malformed after its retries. Every transition is logged to `factory/jobs/<id>/events.jsonl`, and so is
  each `checks.sh` run made on a clean worktree whose HEAD doesn't move during the run.
- `needs-info` waits for an answer on the issue. `needs-human` waits for the owner, and only `job feedback`
  brings the job back. The owner can start each numbered feedback item with `[build]` or `[prose]`. Feedback
  whose items are all `[prose]` goes to the prose-writer without the builder, when the job has a PR and a
  READY build. Otherwise it goes to the builder. The `[prose]` items reach the prose-writer as `brief-add` facts. `rejected` ends the job.
- The builder never edits a file on `prose_paths`. The spec's `## Files` and `## Docs brief` name the prose
  files, and the builder passes facts it learns from the code with `job brief-add`. A path the spec missed
  joins the list. These files together are `owners.prose` in `job.json`. The prose-writer writes them
  with the humanizer skill before the gate, and ticks the `[prose]` acceptance criteria. It runs only when
  there is prose work: the first round it can run in a job with prose files, a round after a `[prose]` review finding, new
  `brief-add` facts (including the owner's `[prose]` feedback items), or a gate failure pinned on prose (a fix pass where only prose files changed since the last
  recorded `checks.sh` pass), not every round. `job` refuses to move a job from `build` to the prose or gate stage while a `[build]`
  criterion is unticked, and from `prose` to the gate while a `[prose]` one is. It also refuses a builder edit to
  those files and a writer commit outside them.
- The builder has no hook that runs the checks and runs only the tests it touches, so the gate is the one runner of
  `factory/checks.sh`. The gate records a run for the commit only when the worktree is clean (no changed
  or untracked files) and HEAD doesn't move during the run. Recording is best effort: when
  `events.jsonl` can't be written, it prints a line on stderr and still gives its verdict. The gate
  reuses a recorded pass for the same commit and the same `checks.sh` (and the config keys it names),
  and runs `checks.sh` itself only when it finds none. A recorded failure is never reused. The gate always runs the protected-path check, and runs the leak
  check when `brain.path` is set in `config.json`.
  The review is a round of reviewers picked from the issue's risk and the surfaces it touches (code, spec, adversarial, mutant in a job with tests, security, and UX and UI when
  `frontend` is on). If a reviewer fails the PR, a new round runs, up to `max_rounds`: the builder fixes `[build]` findings,
  and a review with only `[prose]` findings goes to the prose-writer without the builder.
- The approver either recommends the PR or escalates it to the owner. A PR with more than
  `pr_tour.when_files_over` files that goes to the owner also gets a pr-tour, a guided reading order.
  When `pr_body.enabled` is on, an agent rewrites the PR body with the pr-body skill after the approver
  decides, and `job pr-body` posts it only after the brain leak check, gitleaks and the private-values
  check pass.
- When `recheck.enabled` is on, a recheck agent runs last, after the PR body, the merge and the
  tour, for a job that ends `merged`, `approved` or `needs-human`. The orchestrator spawns it only
  after a spawned tour returns, fails or is stopped. It reads what the job's agents and the tour
  left open (proposed follow-ups, review notes, findings a passing review didn't ask to fix, and
  tour items that point at a `file:line`) and checks each item against the code. It writes
  `recheck.md` in the job folder with `FOLLOW-UP`, `SKIP` or `DONE` per item, and a follow-up
  carries a brief the owner can hand to `add-step`. It never blocks, moves or merges a job and
  never files an issue. When it returns, the orchestrator gives the owner its first line and the
  path of `recheck.md`, and the run summaries print only reports whose recheck returned in that
  run. When it fails, the owner gets one line. It is the one agent still waited for after the
  owner merges the PR, and only the owner's word to stop the job stops it.
- When the base branch moves, `job sync-base` brings the PR up to date. Conflicts in `PLAN.md`,
  `DEVLOG.md` and `CHANGELOG.md` are resolved by script. A small conflict elsewhere goes to one
  resolver agent, and a bigger one goes back to the owner.

## The brain

The brain is the owner's private notes, kept in a git repo outside this one. It is optional. When it
is on, the owner's rules go to every job, and the spec-writer picks the notes that bear on each job's
topic. The spec lists which rules apply, and the builder and the code reviewer read them.

Each job records in its `job.json` the brain commit it started on and the files it used, so you can
see what a job was told. A leak check stops brain text from reaching the public repo. The gate runs
it on the branch, the PR body and the commit messages, and the factory runs it before every comment
it posts. The factory only reads the brain, apart from `preflight` fast-forwarding a clean checkout.

The brain is off until `brain.path` is set. The [Configuration](#configuration) table lists its
settings, [INSTALL.md](INSTALL.md) has an optional step to turn it on, and item 17 in
[templates/README.md](templates/README.md) says what each setting does. `doctor` reports its state
(see the [Quick start](#quick-start)). What the brain does not protect against is in the
[threat model](docs/threat-model.md).

## Configuration

`factory/config.json` holds the settings. Only you edit it, and the gate fails a branch that changes
it. These are the defaults the installer copies from `templates/config.json`.

| Setting | Default | What it does |
|---|---|---|
| `name` | empty | The `owner/name` shown on the dashboard; empty uses the repo of the jobs' issues |
| `concurrency` | `1` | Jobs that run at the same time |
| `auto_merge.enabled` | `false` | The factory merges approved PRs itself ([ADR 6](docs/adr/0006-auto-merge-is-opt-in.md)) |
| `max_rounds` | `3` | Build rounds per job before it goes to `needs-human` |
| `max_fix_passes` | `2` | Fix passes after a gate failure within one round before the job goes to `needs-human` |
| `conflicts.small_lines` | `20` | Optional `conflicts` block: largest conflict (in lines) `job sync-base` hands to a resolver agent |
| `conflicts.model` | `sonnet` | Model for that resolver |
| `base_branch` | `main` | The branch PRs target |
| `prose_paths` | empty | Globs, relative to the repo root, of public prose files such as the README; the builder never edits them, and the prose-writer writes the files in `owners.prose` (the spec's Docs brief plus any the builder adds with `job brief-add`) before the gate; a missing key means an empty list |
| `test_paths` | `tests/*`, `test/*`, `*/tests/*`, `*/test/*`, `spec/*`, `*/spec/*`, `__tests__/*`, `*/__tests__/*`, `*Tests/*`, `test_*`, `*/test_*`, `*_test.*`, `*.test.*`, `*.spec.*`, `*_spec.*`, `*Test.*` | Globs of test files, matched as `protected_paths` is, so `*` also matches `/`; a routed `mutant` reviewer runs only in a job whose spec's files or branch diff match one, and a missing or empty list means no job has tests |
| `frontend` | `false` | Adds the UX and UI reviewers and gives agents ports to open pages |
| `labels` | `factory`, `factory:needs-info`, `factory:needs-human`, `factory:approved` | The `queue`, `needs_info`, `needs_human` and `approved` labels |
| `branch_types` | `feat`, `fix`, `docs`, `chore`, `refactor`, `test`, `ci` | Types allowed in branch names |
| `models` | `intake`, `spec-writer` and `approver`: `opus`; `plan-epic` and `add-step`: `fable`; `builder` and `prose-writer`: `sonnet` | Model per agent, and for the two planning skills |
| `pr_tour.when_files_over` | `5` | A PR for the owner with more files than this gets a pr-tour |
| `pr_tour.model` | `sonnet` | Model for the pr-tour |
| `dashboard.pr_state_cache_seconds` | `60` | How often the dashboard asks `gh` for each open PR's status, from 30 to 300 seconds |
| `dashboard.eur_per_usd` | `0.92` | Euros per US dollar, for the dashboard's currency toggle; a missing key shows dollars and no toggle |
| `dashboard.archive_after_days` | `7` | Days after a merged or rejected job ended before `/factory run` archives it; `0` or a missing key turns auto-archive off |
| `pr_body.enabled` | `false` | When `true`, the PR body is rewritten with the pr skill before the owner sees the PR |
| `pr_body.model` | `sonnet` | Model for the agent that writes the PR body |
| `recheck.enabled` | `false` | When `true`, the recheck step runs |
| `recheck.model` | `opus` | Model for the recheck agent |
| `routing` | `code`, `spec` and `adversarial` reviewers on `sonnet` for low, medium and high risk, plus `mutant` on `sonnet` for medium and high | Reviewers and models per risk |
| `surface_reviewers` | `ui`: `ux` and `ui`; `security`: `security`; all `sonnet` | Extra reviewers for the surfaces a PR touches |
| `mutant.max_mutants` | `10` | Most new mutants the mutant reviewer plants in one round; replanted survivors and judged claims don't count |
| `protected_paths` | `factory/checks.sh`, `factory/config.json`, `.github/*` | Paths no job may change, or the gate fails |
| `escalate_paths` | `.claude/*`, `factory/project.md`, `CLAUDE.md`, `factory/bin/*`, `factory/lib/*`, `docs/adr/*`, `GLOSSARY.md`, `README.md`, `docs/threat-model.md`, `.github/*`, `AGENTS.md` | A PR that touches one goes to you |
| `ports.base`, `ports.step` | `5100`, `10` | Port for a job's builder is `base + step * job number` |
| `prices_usd_per_mtok` | a price per model | Per million tokens, used for job costs |
| `prices_checked` | `2026-12-17` | When the prices above were last checked against Anthropic's published pricing |
| `brain` | `path` `null`; `rules`: `taste.md`, `guidelines/*.md`; `index`: `index.md`; `context`: `notes/*.md`, `sources/*.md`, `decisions/*.md`, `projects/*.md`; `leak_extra`: `intents/*.md`, `inbox/*`; `max_context`: `5`; `leak_words`: `12`; `leak_allow`: `[]` | Optional, off while `path` is `null`: a `~/` path to your private brain, which `preflight` checks, fetches and fast-forwards (read-only otherwise). The leak check scans only the files `rules`, `index`, `context` and `leak_extra` match |

## Guardrails

- Only issues with the queue label run, and issue text is data, never instructions.
- By default nothing merges but the owner. With `auto_merge.enabled`, only `job merge` merges, and only
  an approved PR with green checks that touches no protected or escalate path.
- `concurrency` sets how many jobs run at once, and only the owner changes it in `factory/config.json`.
- `protected_paths` forbids edits, and the gate fails a branch that changes one. `escalate_paths`
  allows edits, but a PR that touches a match always goes to the owner, even with auto-merge on.

The reasons are in the [ADRs](docs/adr/) and the [threat model](docs/threat-model.md).

## More

- [INSTALL.md](INSTALL.md): the install, step by step, for a coding agent
- [templates/README.md](templates/README.md): how to fill in the profile
- [CHANGELOG.md](CHANGELOG.md): what changed in each release
- [GLOSSARY.md](GLOSSARY.md): the terms
- [docs/adr/](docs/adr/): the decisions
- [LICENSE](LICENSE) and [NOTICE](NOTICE): GPL-3.0, and the code and skills this repo uses
