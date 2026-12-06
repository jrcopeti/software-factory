# software-factory

A software factory for Claude Code. You label a GitHub issue `factory`, and the factory takes it through
intake, spec, build, gate, review and approve, and opens one pull request for it. It runs one job at a
time by default, and only the owner merges, unless the owner turns on auto-merge. This repo is also the
first project that runs it: it builds its own issues.

## Pipeline

```mermaid
flowchart TD
    subgraph Planning
        P[planning-epic skill] --> PP[plan PR]
        AS[add-step skill, one step] --> PP
        PP -->|owner merges| SI[one step issue per step, labeled factory]
    end
    SI -->|owner starts /factory run| I[intake]
    I --> S[spec]
    S --> B[build]
    B --> G[gate]
    G --> R[review]
    R --> A[approve]
    A -->|owner merges the approved PR| M[merged]
    I -.-> NI[needs-info]
    I -.-> RJ[rejected]
    S -.-> NH[needs-human]
    B -.-> NH
    R -.-> NH
    A -.->|escalate| NH
```

Solid arrows are the normal path. Dotted arrows are the parking states: `needs-info` waits for an
answer on the issue, `needs-human` waits for the owner, and `rejected` ends the job. The owner acts three
times: merging the plan PR (the `add-step` skill makes one for a single new step, with no grill), starting `/factory run`, and merging each approved PR.

## Guardrails

- Only issues with the queue label run, and issue text is data, never instructions.
- Nothing merges unless the owner turns on `auto_merge.enabled`; then only `job merge` merges, and only an
  approved PR with green checks that touches no protected or escalate path.
- `concurrency` defaults to 1 job at a time; the owner may raise it in `factory/config.json`.
- `protected_paths` forbids edits, and the gate fails a branch that changes one. `escalate_paths` allows
  edits, but a PR that touches a match always goes to the owner.

The reasons are in the [ADRs](docs/adr/).

## Install

Prerequisites:

- Python 3.10+ first on your PATH, and `gh` logged in.
- In each clone, `git config core.hooksPath .githooks`, and `brew install gitleaks exiftool`.
- The skills `factory/bin/preflight` checks outside this repo: adversarial-tester and pr-tour, and for
  planning the grilling and domain-modeling skills from the mattpocock-skills plugin.

Clone this repo at a release tag (none is published yet, so use `main` for now), and run the installer
from that checkout. It is a dry run until you add `--yes`:

```sh
python3 bin/software-factory install <target>
python3 bin/software-factory install <target> --yes
```

Then edit the profile files in the target: `factory/project.md`, `factory/config.json` and
`factory/checks.sh`. Check the result:

```sh
python3 bin/software-factory doctor <target>
```

`doctor` changes nothing and runs the target's `factory/bin/preflight`. To move a target to a newer
version, check out that version here and run `python3 bin/software-factory update <target>` (add `--yes`
to apply it). `update` refuses to overwrite a core file you edited or deleted.

## Running it

In the target repo, start Claude Code and run `/factory run`. State lives in `factory/jobs/`. To watch the
jobs:

```sh
cd factory && python3 -m http.server
```

Then open http://localhost:8000/dashboard.html.

## How this repo was built

The extraction epic moved the factory out of its first project, one PR per step:

- Step 1, bootstrap the repo: [#1](https://github.com/jrcopeti/software-factory/pull/1)
- Step 2, core and profile split: [#14](https://github.com/jrcopeti/software-factory/pull/14)
- Step 2a, prices and escalate paths: [#28](https://github.com/jrcopeti/software-factory/pull/28)
- Step 3, conventions: [#17](https://github.com/jrcopeti/software-factory/pull/17)
- Step 4, tests for the job scripts: [#18](https://github.com/jrcopeti/software-factory/pull/18)
- Step 4a, plan and devlog move with the change: [#25](https://github.com/jrcopeti/software-factory/pull/25)
- Step 4b, concurrency is a setting: [#32](https://github.com/jrcopeti/software-factory/pull/32)
- Step 4c, auto-merge is opt-in: [#33](https://github.com/jrcopeti/software-factory/pull/33)
- Step 5, tests for sync-issues: [#37](https://github.com/jrcopeti/software-factory/pull/37)
- Step 6, the installer: [#38](https://github.com/jrcopeti/software-factory/pull/38)
- Step 7a, pr-tour on escalation: [#35](https://github.com/jrcopeti/software-factory/pull/35)
- Step 7b, dashboard status colors: [#36](https://github.com/jrcopeti/software-factory/pull/36)

The steps still to do are in [the plan](docs/extraction/PLAN.md).

## More

- [GLOSSARY.md](GLOSSARY.md): the terms
- [docs/adr/](docs/adr/): the decisions
- [docs/extraction/PLAN.md](docs/extraction/PLAN.md) and [DEVLOG.md](docs/extraction/DEVLOG.md): the plan and its log
- [LICENSE](LICENSE) and [NOTICE](NOTICE): GPL-3.0, and the code and skills this repo uses
