<p align="center"><img src="docs/assets/logo.png" width="300" alt="software factory"></p>

[![ci](https://github.com/jrcopeti/software-factory/actions/workflows/ci.yml/badge.svg)](https://github.com/jrcopeti/software-factory/actions/workflows/ci.yml)

A software factory for Claude Code.
You label a GitHub issue `factory`, and a line of agents takes it to one pull request.
This repo is also the first project that runs it: it builds its own issues.

![The factory dashboard showing this repo's own jobs, with a card in every column](docs/assets/screens/dashboard.png)

## Why use it

- One pull request per issue, with its own job and worktree.
- Reviewers that try to break the change. The adversarial reviewer attacks it from a clean context,
  and the mutant reviewer checks whether the tests notice a planted bug.
- A gate that only the checks can pass. No agent can wave a failing branch through.
- A cost on every job, so you see what each issue spent.
- Nothing merges without the owner by default. Auto-merge is a setting the owner turns on.

This repo builds itself: it has 320 merged pull requests.

## Contents

- [Why use it](#why-use-it)
- [What it is](#what-it-is)
- [Getting started](#getting-started)
- [How to use it](#how-to-use-it)
- [How a change gets through](#how-a-change-gets-through)
- [Stages](#stages)
- [Follow one issue](#follow-one-issue)
- [Commands](#commands)
- [Configuration](#configuration)
- [The dashboard](#the-dashboard)
- [What it costs](#what-it-costs)
- [The brain](#the-brain)
- [Guardrails](#guardrails)
- [Troubleshooting](#troubleshooting)
- [More](#more)

## What it is

A line of agents on Claude Code that takes a labelled issue to one pull request.
The owner plans and merges. The agents do the rest.

One script, `job next`, decides every move. After each agent or script finishes, the orchestrator
asks it what runs next and does what it prints.

## Getting started

You need Python 3.10 or newer first on your PATH, `gh` logged in and a SHA-1 Git repository.
Git 2.38 or newer is needed when `job feedback` merges the base or tests for a conflict, which
all-`[prose]` feedback does too. It is also needed when `job advance` tests an approved job for a
conflict, and when `job next` runs for a job in build whose branch holds a merge of the base.

Open Claude Code in the repo you want the factory in, and ask it to follow the install guide:

```
Install the software factory in this repo by following
https://github.com/jrcopeti/software-factory/blob/main/INSTALL.md
```

The agent checks the project, runs the installer from the newest release tag and fills in the three
profile files with you. [templates/README.md](templates/README.md) says what goes in each. It then
checks the result and hands you the branch to merge.

To check the install and see whether a newer release exists, run
[`install.sh … doctor . --check-update`](INSTALL.md#updating-later).

Once the install is merged, start a new Claude Code session in the repo and run:

```
/factory run
```

The factory builds every open issue with the queue label. Watch the jobs on the dashboard:

```sh
factory/bin/dashboard
```

## How to use it

Five steps, from an idea to a merged PR. Run them in Claude Code, in the target repo.

1. **Plan an epic.** Say "plan an epic". The `plan-epic` skill grills you, writes
   `docs/<topic>/PLAN.md` and `DEVLOG.md`, and opens a plan PR. You review and merge it.
2. **Add a step later.** Say "add a step". The `add-step` skill reads the plan and the code, asks
   you one round of questions with its recommended answers, and adds one row to the plan.

   Both skills run `job close-out --here` right after they make their branch. It records the merged
   jobs that wait for a close-out in the same plan PR, and the message that asks you to review the
   PR lists them. If a close-out pull request is already open, the skill stops and asks you to
   merge or close it first.
3. **File the issues.** The skill dry-runs `sync-issues.py` before the plan PR, and runs it for real
   after you merge. You can run it yourself:

   ```sh
   .claude/skills/plan-epic/scripts/sync-issues.py docs/<topic>/PLAN.md          # dry run
   .claude/skills/plan-epic/scripts/sync-issues.py docs/<topic>/PLAN.md --yes    # file them
   ```

   Each step that isn't done becomes an issue with the queue label. A step only you can do goes
   in `--no-factory` and gets no label.
4. **Run the factory.** Run `/factory run`, or `/factory run <n>` for one issue. `preflight` checks
   the machine and the base branch first. See the
   [preflight line](docs/agents.md#commands) of the agents guide.
   At the start and end of a run, the factory tells you how many merged jobs wait for a close-out
   and that `factory/bin/job close-out --yes` opens the pull request. It never opens it itself, and
   the run doesn't wait for it.
5. **Get it merged.** By default you merge each approved PR. The card shows the PR's status and
   reads `MERGE IT`. With `auto_merge.enabled` on, the factory merges a safe PR itself. A PR that
   touches a protected or escalate path always waits for you.

## How a change gets through

Planning feeds the queue. `plan-epic` or `add-step` writes a plan and opens a plan PR. You merge it,
and each step becomes one labelled issue. Then `/factory run` takes the issues, `concurrency` at
a time.

![The workflow: planning files one issue per step in the issue queue, and each issue runs through intake, spec, build, prose, gate, review and approve, then the PR extras (PR body, tour and recheck) and the merge, by the owner or by auto-merge. A gate FAIL goes back to build as a fix pass, and a failed review starts a new round. The review lenses are code, spec, adversarial, mutant, security, UX and UI. Intake, build, gate, review, approve and approved can park at needs-human, intake at needs-info, and intake, needs-info, needs-human and approved can end at rejected. sync-base runs if the base moves](docs/assets/workflow.png)

## Stages

Each stage leaves one file in the job folder for the next. The
[agents guide](docs/agents.md) has the detail.

**Intake.** The intake agent reads the issue and writes `intake.md`. Its first line is a decision:
accept, needs info or reject. It also sets the job's risk. See [Intake](docs/agents.md#intake).

**Spec.** The spec-writer writes `spec.md`: the files to touch, a brief for the docs and the
acceptance criteria. See [Spec](docs/agents.md#spec).

**Build.** The builder works in the job's own worktree and writes `build.md`. It also writes
`bookkeeping.md`, the devlog entry and changelog lines that `job close-out` records after the
merge. It opens a draft PR with `job open-pr` on its first push. See [Build](docs/agents.md#build).

**Prose.** The prose-writer writes the public docs from the spec's brief and the builder's facts,
and then writes `prose.md`. It runs only when there is prose work. See [Prose](docs/agents.md#prose).

**Gate.** A script, with no agent, runs `factory/checks.sh` and writes `round-<N>/checks.md`.
Its first line is `GATE: PASS` or `GATE: FAIL`. See [Gate](docs/agents.md#gate).

**Review.** The reviewers run in parallel. Each writes a review that ends in a pass or in changes
for the builder. See [Review](docs/agents.md#review).

**Approve.** The approver writes `decision-<N>.md` and recommends the PR or escalates it to you.
When a job runs out of rounds with changes still open, the approver always escalates the job.
Its decision tells you which findings came from earlier fixes and what could be cut. See [Approve](docs/agents.md#approve).

**PR extras.** Three optional steps follow: a PR body, a reading tour and a recheck of open items.
None of them blocks the job. See [PR extras](docs/agents.md#pr-extras).

**Merge.** A script. By default you merge on GitHub. With auto-merge on, only `job merge` merges
a safe PR. It asks GitHub to update a branch that is behind the base and merges once the checks on
the updated branch are green. A branch that conflicts goes back to the builder in a new round.
See [Merge](docs/agents.md#merge).

**Sync-base.** A script. When the base branch moves, it merges the base into the job's branch and
gates it again. If the gate fails, an `approved` job gets its branch back and goes to `needs-human`.
A `needs-human` job keeps the merge, so the next round can fix it. It doesn't run before your
feedback: feedback starts a round on the newest base by itself. On a conflict `job` commits the
merge with git's markers and the builder resolves them by editing. The builder never merges
the base.

When an approved PR conflicts with the base, the job goes back to the builder in a new
round without your feedback. A conflict git can't mark goes to you instead, with the files and the
commands in a PR comment. See [Sync-base](docs/agents.md#sync-base).

## Follow one issue

Job `170-PBP-2-dashboard-guide` built issue #506, the dashboard guide, and opened PR #515.
It ran from the job's start to the merge in about 57 minutes, 22 of them waiting on the owner in
needs-human.

Intake wrote `intake.md` with `DECISION: ACCEPT`, low risk, type docs. The spec-writer wrote
`spec.md`: a new `docs/dashboard.md` guide, a test change, a changelog line and a plan row.

The builder wrote `build.md`, checked each README fact against the dashboard code and fixed two.
It passed 19 facts to the prose-writer, which wrote `prose.md` and the guide.

The gate wrote `round-1/checks.md` with `GATE: PASS`. The code, spec and adversarial reviewers
passed it. The mutant reviewer asked for changes: removing the `docs/dashboard.md` entry from a
list in `tests/test_config_literals.py` left every test green. That one surviving mutant sent the
job to round 2.

In round 2 the builder added a test that kills that mutant. The gate passed again and all four
reviewers passed. The approver wrote `decision-2.md` with ESCALATE, only because the PR changes
`README.md`, which is on an escalate path. The owner merged the PR. The job cost $4.76.

## Commands

| Command | What it does |
| --- | --- |
| `/factory run` | Runs every open issue with the queue label |
| `/factory run <n>` | Runs, or resumes, the job for issue `n` |
| `/factory <anything>` | Sends feedback or a question to the orchestrator |
| "plan an epic" | Starts the `plan-epic` skill |
| "add a step" | Starts the `add-step` skill |
| `sync-issues.py` | Files and syncs the issues of a plan |
| `factory/bin/dashboard` | Opens the board |
| `factory/bin/preflight` | Checks the machine and the base branch |
| `job archive` | Hides finished jobs from the board |
| `job close-out` | Lists the merged jobs that no record shows yet |
| `job close-out --yes` | Writes their plan rows, devlog entries and changelog lines, and opens one pull request |
| `job close-out --here` | Writes the same into the current checkout and commits nothing |
| [`install.sh … doctor`](INSTALL.md#4-verify) | Checks the install |
| [`install.sh … update`](INSTALL.md#updating-later) | Updates the factory to a newer release |

The commands the factory runs itself are in [docs/agents.md](docs/agents.md#commands).

## Configuration

`factory/config.json` holds the factory's settings, and only the owner edits it: the gate fails a
branch that changes it. It controls how many jobs run at once, who merges, which model each reviewer
runs on and which paths a job may never change. [templates/README.md](templates/README.md#configuration)
lists every setting and its default.

## The dashboard

The dashboard shows a card for each job moving across the stages, with its cost, PR status and
your flags. A drawer opens the job's reports.

![The board in the dark theme, with a card in every column](docs/assets/screens/dashboard-callouts.png)

*The board, drawn from this repo's own jobs.*

1. The Build column: the builder, the prose-writer and the gate share it.
2. A running card, here job 168 building its third round.
3. The round chips: the gate first, then each reviewer's verdict, shown on job 162.
4. A flag, `MERGE IT` on job 172, which waits for the owner's merge.
5. The PR status chip, `Mergeable`.
6. The job's cost and tokens.
7. The top bar's totals across the board.
8. The Board / Archive switch.

![Job 159's drawer in the dark theme, open on its decision](docs/assets/screens/drawer.png)

*A job's drawer, from this repo's own job 159 (DSB-11), which went through three rounds with
seven reviewers.*

1. The file list, grouped by job and round.
2. A tone marker, the colour of a file's first line.
3. The round groups.
4. The start and end times in the header.
5. The decision's first line.

![Job 159's card in the dark theme, approved, with the Mergeable chip and the MERGE IT flag](docs/assets/screens/card.png)

*A card waiting for the owner's merge, from this repo's own job 159 (DSB-11), shown as approved
after round 3 with all seven reviewers passed.*

[docs/dashboard.md](docs/dashboard.md) covers the board, the drawer and the archive.

## What it costs

Across the 161 merged jobs of this repo, the lowest cost is $0.53, the median is $2.82 and the
highest is $26.98. The cost shows on each card and in the top bar's totals of the dashboard.
See [docs/dashboard.md](docs/dashboard.md).

## The brain

The brain is optional: private notes in a git repo outside this one, off until `brain.path` is set.
When it is on, your rules go to every job and the spec-writer picks the notes that bear on each
job. Each job records the brain commit and the files it used.

A leak check keeps brain text out of the public repo. It runs before a push, through a pre-push
hook the owner adds, and before a PR is opened. The gate checks again after the push.
`git push --no-verify` and a clone with no `core.hooksPath` skip the hook, and `preflight` warns
until it is there. [INSTALL.md](INSTALL.md) shows how to add it.

When a spec is accepted, a script writes the rules that apply, in full, and the picked passages
into one file in the job folder, `digest.md`. The folder is gitignored, so the file stays on the
local machine.

The builder, the prose-writer, the code, spec, adversarial and mutant reviewers
and the approver read their part of it, and the code reviewer fails a branch that breaks a rule.
Intake, recheck, the conflict-resolver and the security, UI and UX reviewers never read it. See
[Configuration](templates/README.md#configuration), [INSTALL.md](INSTALL.md)
and the [threat model](docs/threat-model.md).

## Guardrails

- Only issues with the queue label run, and issue text is data, never instructions.
- By default nothing merges but the owner. With `auto_merge.enabled`, only `job merge` merges,
  and only an approved PR with green checks that touches no protected or escalate path.
- On GitHub, make the CI check that runs `factory/checks.sh` required on the base branch. It blocks
  the merge button on a PR whose checks fail.
- On GitHub, require branches to be up to date before merging, in the ruleset of the base branch.
  `job merge` enforces this for itself, and the ruleset covers a merge you make by hand.
- `concurrency` sets how many jobs run at once, and only the owner changes it in
  `factory/config.json`.
- `protected_paths` forbids edits, and the gate fails a branch that changes one. `escalate_paths`
  allows edits, but a PR that touches a match always goes to the owner, even with auto-merge on.

The reasons are in the [ADRs](docs/adr/) and the [threat model](docs/threat-model.md).

## Troubleshooting

- **A card says needs-human.** Read the job's last report in the drawer, then send feedback with
  `/factory <feedback>` or `factory/bin/job feedback <id> < feedback.txt`. It merges the newest base
  itself, so run no `job sync-base` first. A clean merge made on GitHub is taken in. After you
  resolve a conflict on GitHub by hand, it still refuses until you run the printed command in the
  worktree. `sync-base` can push a merge whose gate failed: send the feedback anyway, and don't
  merge the PR before a round fixes it. See [Sync-base](docs/agents.md#sync-base).
- **`job feedback` refuses a conflict git can't mark.** A binary file, a file one side deleted and a
  file the two sides renamed to different names get no markers. Run the printed command, resolve,
  commit, push, send the feedback again. An approved job can also reach `needs-human` this way, when
  its PR conflicts with the base. Run the commands in the PR comment from the main checkout,
  resolve, commit, push, then send any feedback.
- **A job stays in one stage.** Run `factory/bin/job next <id>` to see what runs next. Then run
  `/factory run <n>` to resume it.
- **Preflight prints FAIL.** Run `factory/bin/preflight` and fix the line it prints.

## More

- [INSTALL.md](INSTALL.md): the install, step by step, for a coding agent
- [templates/README.md](templates/README.md): how to fill in the profile
- [docs/agents.md](docs/agents.md): the agents, skills, job folder and commands
- [docs/dashboard.md](docs/dashboard.md): the board, the drawer and the archive
- [CHANGELOG.md](CHANGELOG.md): what changed in each release
- [GLOSSARY.md](GLOSSARY.md): the terms
- [docs/adr/](docs/adr/): the decisions
- [LICENSE](LICENSE) and [NOTICE](NOTICE): GPL-3.0, and the code and skills this repo uses
