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

The dashboard is a local page that shows every job as a card moving across the stages, with each
job's cost, PR status and the owner's flags. A drawer opens the job's reports. See
[docs/dashboard.md](docs/dashboard.md) for how it works.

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

The brain is off until `brain.path` is set. The [Configuration](templates/README.md#configuration) table lists its
settings, [INSTALL.md](INSTALL.md) has an optional step to turn it on, and item 17 in
[templates/README.md](templates/README.md) says what each setting does. `doctor` reports its state
(see the [Quick start](#quick-start)). What the brain does not protect against is in the
[threat model](docs/threat-model.md).

## Configuration

`factory/config.json` holds the factory's settings, and only the owner edits it: the gate fails a branch
that changes it. It controls how many jobs run at once, who merges, which model each reviewer runs on
and which paths a job may never change. [templates/README.md](templates/README.md#configuration) lists
every setting and its default.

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
