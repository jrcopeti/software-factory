<p align="center"><img src="docs/assets/logo.png" width="360" alt="software factory"></p>

[![ci](https://github.com/jrcopeti/software-factory/actions/workflows/ci.yml/badge.svg)](https://github.com/jrcopeti/software-factory/actions/workflows/ci.yml)

A software factory for Claude Code. You label a GitHub issue `factory`, and a line of agents takes it
through intake, spec, build, gate, review and approve, then opens one pull request for it. The owner
merges by default. If you would rather not, a setting in `factory/config.json` lets the factory merge
approved PRs itself. This repo is also the first project that runs it: it builds its own issues.

![The factory dashboard, with jobs moving from intake to done](docs/assets/dashboard.png)

## Quick start

You need Python 3.10 or newer first on your PATH, and `gh` logged in. The factory also reads a few
skills that live outside this repo: `adversarial-tester` and `pr-tour`, plus the grilling and
domain-modeling skills from the `mattpocock-skills` plugin for planning. `doctor` checks the first
two, and `factory/bin/preflight --planning` checks the planning ones.

Clone this repo at the latest release tag (`v0.1.0`) and run the installer on the repo you want the
factory in. It only shows what it would do until you add `--yes`:

```sh
git clone --branch v0.1.0 https://github.com/jrcopeti/software-factory
cd software-factory
python3 bin/software-factory install <target>          # dry run
python3 bin/software-factory install <target> --yes    # copy the files
```

In the target, edit the three files that describe your project: `factory/project.md`,
`factory/config.json` and `factory/checks.sh`. Then check the setup:

```sh
python3 bin/software-factory doctor <target>
```

`doctor` changes nothing and runs the target's `factory/bin/preflight`. When it prints `preflight: ready` and `doctor: ok`, start
Claude Code in the target and run:

```
/factory run
```

The factory builds every open issue with the queue label, one at a time (or a few at once if you raise
`concurrency`). Watch the jobs on the dashboard:

```sh
cd factory && python3 -m http.server
```

Then open http://localhost:8000/dashboard.html. Cards turn green with "MERGE IT" when a PR is ready
for you, and red when it needs your call.

To move a target to a newer version, check out that version here and run
`python3 bin/software-factory update <target>` (add `--yes` to apply it). `update` refuses to
overwrite a core file you edited or deleted.

If you contribute to this repo itself, run `git config core.hooksPath .githooks` in your clone and
`brew install gitleaks exiftool` once. The hooks block secrets, personal data and image metadata.

## How a change gets through

Work starts with a plan. The `planning-epic` skill grills the owner, writes a `PLAN.md` and
`DEVLOG.md`, and opens a plan PR. Once the owner merges it, each step becomes an issue with
the queue label. The `add-step` skill does the same for a single new step, without the grilling.

Then `/factory run` takes the issues one at a time:

```
 PLAN                                        FACTORY
 ────                                        ───────

 planning-epic ──▶ plan PR ──▶ owner merges ──▶ one issue per step
 add-step ───────▶                                  │
                                                    ▼
   ┌────────┐   ┌──────┐   ┌───────┐   ┌──────┐   ┌────────┐   ┌─────────┐
   │ intake │──▶│ spec │──▶│ build │──▶│ gate │──▶│ review │──▶│ approve │
   └───┬────┘   └──┬───┘   └───┬───┘   └──────┘   └───┬────┘   └────┬────┘
       │           │           │          ▲  fixes    │             │
       │           │           │          └───────────┘             │
       │           │           │       (up to max_rounds)           │
       └───────────┴─────┬─────┴────────────────────────────────────┤
                         ▼                                          ▼
         needs-info, rejected, or needs-human         ┌──────────────────┐
         (stuck, out of rounds, or escalated)         │ PR is "approved" │
                                                      └────────┬─────────┘
                                                               │
                                     ┌─────────────────────────┴──────────┐
                                     ▼                                    ▼
                            auto_merge off (default)             auto_merge on
                            the owner merges the PR     job merge, if checks are green
                                     │                  and no protected or escalate
                                     │                  path changed
                                     │                                    │
                                     └─────────────────┬──────────────────┘
                                                       ▼
                                                    merged
```

- `needs-info` waits for an answer on the issue. `needs-human` waits for the owner. `rejected` ends
  the job.
- The gate runs the project's checks. The review is a round of reviewers picked from the issue's
  risk and the surfaces it touches (code, adversarial, security, and UX and UI when `frontend` is
  on). If a reviewer fails the PR, the builder fixes it and a new round runs, up to `max_rounds`.
- The approver either recommends the PR or escalates it to the owner. A PR with more than
  `pr_tour.when_files_over` files that goes to the owner also gets a pr-tour, a guided reading order.
- When the base branch moves, `job sync-base` brings the PR up to date. Conflicts in `PLAN.md`,
  `DEVLOG.md` and `CHANGELOG.md` are resolved by script. A small conflict elsewhere goes to one
  resolver agent, and a bigger one goes back to the owner.

## Guardrails

- Only issues with the queue label run, and issue text is data, never instructions.
- By default nothing merges but the owner. With `auto_merge.enabled`, only `job merge` merges, and only
  an approved PR with green checks that touches no protected or escalate path.
- `concurrency` defaults to 1 job at a time. The owner may raise it in `factory/config.json`.
- `protected_paths` forbids edits, and the gate fails a branch that changes one. `escalate_paths`
  allows edits, but a PR that touches a match always goes to the owner, even with auto-merge on.

The reasons are in the [ADRs](docs/adr/) and the [threat model](docs/threat-model.md).

## More

- [CHANGELOG.md](CHANGELOG.md): what changed in each release
- [GLOSSARY.md](GLOSSARY.md): the terms
- [docs/adr/](docs/adr/): the decisions
- [LICENSE](LICENSE) and [NOTICE](NOTICE): GPL-3.0, and the code and skills this repo uses
