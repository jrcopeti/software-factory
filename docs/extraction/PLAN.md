# Extraction: the factory in its own repo

**Goal:** the software factory lives in `jrcopeti/software-factory`, a public GPL-3.0 repo that any
project installs from a tagged version, and that showcases the factory by building itself.
ticket-bay-bot is the first project to install it.

**Done when:** the steps below are done, `v0.1.0` is tagged, ticket-bay-bot runs the factory
installed from it, and steps 2 to 11 each link a PR the factory built or drafted.

## Decisions

- **GPL-3.0, with the code and skills it uses cited in `NOTICE`** ([ADR 1](../adr/0001-gpl-3-0.md)).
- **Installed by copying, from a tag** ([ADR 2](../adr/0002-installed-by-copy.md)): `install`,
  `update` and `doctor`, dry run unless `--yes`; the version and a hash of each core file in
  `factory/installed.json`.
- **One core, one profile per project** ([ADR 3](../adr/0003-core-and-profile.md)): the profile is
  `factory/project.md`, `config.json` and `checks.sh`; starters in `templates/`; the core listed in
  `manifest.json`.
- **Only the owner merges** ([ADR 4](../adr/0004-only-the-owner-merges.md)).
- **One job at a time** ([ADR 5](../adr/0005-one-job-at-a-time.md)).
- **The repo root has an installed project's layout,** so the repo builds itself with no special
  case.
- **The owner's rules are written into the core** (`factory/conventions.md`): Conventional Branch
  and Commits, the PLAN/DEVLOG layout, code review with every finding. No links to a private brain.
- **Outside skills are linked, never copied:** adversarial-tester and pr-tour (dmoka/skills),
  grilling and domain-modeling (mattpocock/skills). `preflight` checks for them.
- **The history starts here:** `NOTICE` cites the GPL-3.0 code the repo includes, modified.
- **Tests never touch real GitHub:** a fake `gh` on PATH.
- **Docs last,** so they describe what shipped; the owner approves each in its PR.
- **Other projects adopt it in their own epics,** after this one.

## Steps

| # | Step | Done when | Status |
|---|---|---|---|
| 1 | **Bootstrap:** the repo with the factory, hooks and CI, labels, and this plan with its glossary and ADRs. | CI is green on `main`, and `factory/bin/preflight --planning` prints `preflight: ready` | done 2026-12-05 (#1) |
| 2 | **Core vs profile:** move every project-specific line out of the agents and the factory skill into `factory/project.md`, which every agent reads; add `templates/` with starter profile files and `manifest.json` listing the core. | `grep` finds no project-specific line in a core file; each agent's Read list names `factory/project.md` | done 2026-12-05 (#2) |
| 3 | **Conventions:** write `factory/conventions.md` with the branch, commit, plan/devlog and code-review rules, and point every core file at it instead of `~/brain`. | `grep -r '~/brain' .claude factory` prints nothing | done 2026-12-05 (#17) |
| 4 | **Tests for the job scripts:** unit tests for `job`, `route` and `gate` against a fake `gh`: legal and illegal moves, no merge path, concurrency 1, branch names, frontend on and off. | `bash factory/checks.sh` runs them and CI is green; removing the concurrency check makes a test fail | done 2026-12-05 (#18) |
| 5 | **Tests for sync-issues:** create, update, label, close and reopen against a fake `gh`, and the dry run changing nothing. | `bash factory/checks.sh` runs them and CI is green | todo |
| 6 | **Installer:** `bin/software-factory` with `install`, `update` and `doctor`, `factory/installed.json`, and tests. | The tests install into a temp repo, refuse an update over an edited core file, and change nothing without `--yes` | todo |
| 7 | **Builder uses verify-in-browser:** when the target project has `.claude/skills/verify-in-browser/`, the builder checks pages with it, as the UX and UI reviewers do. | `builder.md` says so, in the same words as the reviewers | todo |
| 8 | **CHANGELOG:** `CHANGELOG.md` with v0.1.0, listing what steps 2 to 7 changed. | It names each step from 2 to 7 | todo |
| 9 | **Tag v0.1.0** on `main`. | `git ls-remote --tags origin v0.1.0` prints it | todo |
| 10 | **Threat model:** `docs/threat-model.md`: agents with push rights reading untrusted issue text, and how each leg of the trifecta is cut. | The owner approves it in its PR | todo |
| 11 | **README:** prose, with the pipeline diagram, how to install, and links to this epic's factory PRs. | The owner approves it in its PR | todo |
| 12 | **Adopt in ticket-bay-bot:** install v0.1.0 there with the installer, and delete its `feat/software-factory` branch. | `doctor` in ticket-bay-bot prints `preflight: ready`; the branch is gone from origin | todo |
| 13 | **Pin the repo** on the owner's GitHub profile. | It shows on the profile | todo |

### Needs the owner

- Step 1: approve `gh repo create` (public), push and merge the bootstrap PR.
- Step 9: tag the release.
- Step 12: a session in ticket-bay-bot runs it; the owner merges that PR.
- Step 13: pin the repo.
- Steps 10 and 11: approve each doc in its PR; the approver always escalates public prose.
- Every merge, and starting the factory (`/factory run`).

### Docs to update

| Doc | What changes | Step |
|---|---|---|
| `AGENTS.md` | the conventions and installer, once they exist (the profile is done) | 3, 6 |
| `README.md` | written: it is a stub | 11 |
| ticket-bay-bot's `AGENTS.md` | the factory section points at this repo | 12 |

## Open

- More projects adopt the factory, each in its own epic; a project with a frontend sets
  `frontend: true` and adds verify-in-browser.
- A Claude Code plugin instead of copies ([ADR 2](../adr/0002-installed-by-copy.md)), if keeping
  several projects updated gets costly.
- An `examples/` folder with this epic's jobs (intake, spec, build, reviews, decision), once they
  exist.
