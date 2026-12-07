<p align="center"><img src="docs/assets/logo.png" width="300" alt="software factory"></p>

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

Run the one-line installer on the repo you want the factory in. It clones the latest release tag
(`v0.1.3`) into a temporary directory, runs the installer from it and deletes the clone. It only shows
what it would do until you add `--yes`:

```sh
curl -fsSL https://raw.githubusercontent.com/jrcopeti/software-factory/v0.1.3/install.sh | bash -s -- install <target>          # dry run
curl -fsSL https://raw.githubusercontent.com/jrcopeti/software-factory/v0.1.3/install.sh | bash -s -- install <target> --yes    # copy the files
```

Piping a script into a shell means you run whatever the URL serves. The script is short and pinned to
the release tag, and you can read it first: download it, read it, then run it from disk:

```sh
curl -fsSL -o install.sh https://raw.githubusercontent.com/jrcopeti/software-factory/v0.1.3/install.sh
less install.sh
bash install.sh install <target> --yes
```

The script clones the tag in its `DEFAULT_REF` (set `SF_REF` to use another). Each release PR updates
`DEFAULT_REF` in `install.sh` together with the version in the URLs above. `install` adds
`/factory/jobs/` and `/.worktrees/` to the target's `.gitignore` when they are missing (creating the
file if needed), so the factory's runtime files stay out of git.

In the target, edit the three files that describe your project: `factory/project.md`,
`factory/config.json` and `factory/checks.sh`. Then check the setup:

```sh
curl -fsSL https://raw.githubusercontent.com/jrcopeti/software-factory/v0.1.3/install.sh | bash -s -- doctor <target>
```

`doctor` changes nothing and runs the target's `factory/bin/preflight`. When it prints `preflight: ready` and `doctor: ok`, start
Claude Code in the target and run:

```
/factory run
```

The factory builds every open issue with the queue label, one at a time (or a few at once if you raise
`concurrency`). Watch the jobs on the dashboard:

```sh
factory/bin/dashboard
```

It prints the URL to open; each project gets its own port, so several dashboards can run at once. Cards turn green with "MERGE IT" when a PR is ready
for you, and red when it needs your call.

To move a target to a newer version, run the installer again with `update` in place of `install`,
using the URL of the newer release. A URL pinned to an old tag installs that old version, so change
the tag in it. To pick a tag without editing the URL, set `SF_REF` on the `bash` side of the pipe:
`curl -fsSL <url> | SF_REF=<tag> bash -s -- update <target>`. Add `--yes` to apply it. `update` refuses to
overwrite a core file you edited or deleted, and adds the same `.gitignore` lines when they are missing.

If you contribute to this repo itself, run `git config core.hooksPath .githooks` in your clone and
`brew install gitleaks exiftool` once. The hooks block secrets, personal data and image metadata.

## Using it

Five steps, from an idea to a merged PR. Run them in Claude Code, in the target repo.

1. **Plan an epic.** Say "plan an epic". The `planning-epic` skill grills you, writes
   `docs/<topic>/PLAN.md` and `DEVLOG.md`, and opens a plan PR. Review it and merge it yourself.
2. **Add a step later.** Say "add a step". The `add-step` skill adds one row to the plan without the
   grilling, and opens a plan PR the same way.
3. **File the issues.** After you merge a plan PR, the skill runs `sync-issues.py`, first as a dry
   run and then with `--yes` once you approve it. You can run it yourself:

   ```sh
   .claude/skills/planning-epic/scripts/sync-issues.py docs/<topic>/PLAN.md          # dry run
   .claude/skills/planning-epic/scripts/sync-issues.py docs/<topic>/PLAN.md --yes    # file them
   ```

   Each step that isn't done becomes an issue with the `factory` label. A step only you can do goes
   in `--no-factory`, and gets no label.
4. **Run the factory.** Run `/factory run`, or `/factory run <n>` for one issue. Each issue gets its
   own job and one PR. Watch the dashboard.
5. **Get it merged.** By default you merge each approved PR, and the dashboard shows "MERGE IT" on
   it. If you set `auto_merge.enabled` to `true` in `factory/config.json`, the factory merges an
   approved PR itself when its checks are green and it touches no protected or escalate path. A PR
   that does touch one always waits for you.

## How a change gets through

Work starts with a plan. The `planning-epic` skill grills the owner, writes a `PLAN.md` and
`DEVLOG.md`, and opens a plan PR. Once the owner merges it, each step becomes an issue with
the queue label. The `add-step` skill does the same for a single new step, without the grilling.

Then `/factory run` takes the issues one at a time:

![The pipeline: planning files issues, which run through intake, spec, build, gate, review, approve and approved to merged. A failed gate or review goes through a fix round back to build. Intake, build, gate, review, approve and approved can park at needs-human, intake at needs-info, and intake, needs-info, needs-human and approved can end at rejected. The owner merges an approved PR, or the factory does when auto_merge is on](docs/assets/pipeline.png)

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

## Configuration

`factory/config.json` holds the settings. Only you edit it, and the gate fails a branch that changes
it. These are the defaults the installer copies from `templates/config.json`.

| Setting | Default | What it does |
|---|---|---|
| `name` | empty | The `owner/name` shown on the dashboard; empty uses the repo of the jobs' issues |
| `concurrency` | `1` | Jobs that run at the same time |
| `auto_merge.enabled` | `false` | The factory merges approved PRs itself ([ADR 6](docs/adr/0006-auto-merge-is-opt-in.md)) |
| `max_rounds` | `3` | Build rounds per job before it goes to `needs-human` |
| `base_branch` | `main` | The branch PRs target |
| `frontend` | `false` | Adds the UX and UI reviewers and gives agents ports to open pages |
| `labels` | `factory`, `factory:needs-info`, `factory:needs-human`, `factory:approved` | The `queue`, `needs_info`, `needs_human` and `approved` labels |
| `branch_types` | `feat`, `fix`, `docs`, `chore`, `refactor`, `test`, `ci` | Types allowed in branch names |
| `models` | `intake` and `approver`: `opus`; `spec-writer` and `builder`: `sonnet` | Model per agent |
| `routing` | `code` and `adversarial` reviewers on `sonnet` for low, medium and high risk | Reviewers and models per risk |
| `surface_reviewers` | `ui`: `ux` and `ui`; `security`: `security`; all `sonnet` | Extra reviewers for the surfaces a PR touches |
| `pr_tour.when_files_over` | `5` | A PR for the owner with more files than this gets a pr-tour |
| `pr_tour.model` | `sonnet` | Model for the pr-tour |
| `conflicts.small_lines` | `20` | Largest conflict (in lines) `job sync-base` hands to a resolver agent |
| `conflicts.model` | `sonnet` | Model for that resolver |
| `protected_paths` | `factory/checks.sh`, `factory/config.json` | Paths no job may change, or the gate fails |
| `escalate_paths` | `.claude/*`, `factory/project.md`, `CLAUDE.md`, `factory/bin/*`, `docs/adr/*`, `GLOSSARY.md`, `README.md`, `docs/threat-model.md` | A PR that touches one goes to you |
| `ports.base`, `ports.step` | `5100`, `10` | Port for a job's builder is `base + step * job number` |
| `prices_usd_per_mtok` | a price per model | Per million tokens, used for job costs |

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
