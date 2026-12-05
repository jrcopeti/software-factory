# Extraction: the factory in its own repo

**Goal:** the software factory lives in `jrcopeti/software-factory`, a public GPL-3.0 repo that any
project installs from a tagged version, and that showcases the factory by building itself.
ticket-bay-bot is the first project to install it.

**Done when:** the steps below are done, `v0.1.0` is tagged, ticket-bay-bot runs the factory
installed from it, and every step from 2 on links a PR the factory built or drafted.

## Decisions

- **GPL-3.0, with the code and skills it uses cited in `NOTICE`** ([ADR 1](../adr/0001-gpl-3-0.md)).
- **Installed by copying, from a tag** ([ADR 2](../adr/0002-installed-by-copy.md)): `install`,
  `update` and `doctor`, dry run unless `--yes`; the version and a hash of each core file in
  `factory/installed.json`.
- **One core, one profile per project** ([ADR 3](../adr/0003-core-and-profile.md)): the profile is
  `factory/project.md`, `config.json` and `checks.sh`; starters in `templates/`; the core listed in
  `manifest.json`.
- **Only the owner merges** ([ADR 4](../adr/0004-only-the-owner-merges.md)), until step 4c merges,
  and after it unless the owner turns on auto-merge: off by default, run by `job merge`, never by
  the approver. ADR 4 and `AGENTS.md` keep saying the owner merges every PR until 4c amends them.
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
- **Follow-ups go through the plan** (GLOSSARY: Follow-up): found mid-build, proposed in a PR or
  `decision.md`, filed only by a merged plan PR. Lettered steps (2a, 4a, 4b, 4c, 7a, 7b) keep the
  numbers of the issues already filed.
- **Build order:** merge PRs #17 (step 3) and #18 (step 4) first, since they are built; then 4a, so
  its rule covers every step after it; then 2a, 4b, 4c, 5, 6, 7, 7a, 7b and 8 onward. The queue
  follows issue numbers, not this table, so the owner starts them in that order.
- **Two path lists** (step 2a, #29): `protected_paths` forbids the factory to edit a file (checks,
  config, CI, hooks); `escalate_paths` (`.claude/*`, `factory/project.md`, `CLAUDE.md`) lets it edit
  but the job can't reach `approved` without the owner. `AGENTS.md`, `PLAN.md` and `DEVLOG.md` are on
  neither, since step PRs edit them. Changing that is a plan change.

## Steps

| # | Step | Done when | Status |
|---|---|---|---|
| 1 | **Bootstrap:** the repo with the factory, hooks and CI, labels, and this plan with its glossary and ADRs. | CI is green on `main`, and `factory/bin/preflight --planning` prints `preflight: ready` | done 2026-12-05 (#1) |
| 2 | **Core vs profile:** move every project-specific line out of the agents and the factory skill into `factory/project.md`, which every agent reads; add `templates/` with starter profile files and `manifest.json` listing the core. | `grep` finds no project-specific line in a core file; each agent's Read list names `factory/project.md` | done 2026-12-05 (#2) |
| 2a | **Prices and escalate paths** (#15): check `prices_usd_per_mtok` in `factory/config.json` against the current published prices and write the date in a top-level `prices_checked`; put `.claude/*`, `factory/project.md` and `CLAUDE.md` on `escalate_paths` (added by #29) in `factory/config.json` and `templates/config.json`, leaving `protected_paths` as it is and `AGENTS.md` on neither list, saying why in the PR. | `prices_checked` holds the date; `escalate_paths` lists the three files in both configs; the PR explains the choice | done 2026-12-05 (#28) |
| 3 | **Conventions:** write `factory/conventions.md` with the branch, commit, plan/devlog and code-review rules, and point every core file at it instead of `~/brain`. | `grep -r '~/brain' .claude factory` prints nothing | done 2026-12-05 (#17) |
| 4 | **Tests for the job scripts:** unit tests for `job`, `route` and `gate` against a fake `gh`: legal and illegal moves, no merge path, concurrency 1, branch names, frontend on and off. | `bash factory/checks.sh` runs them and CI is green; removing the concurrency check makes a test fail | done 2026-12-05 (#18) |
| 4a | **Plan and devlog move with the change:** write into `factory/conventions.md`, the spec-writer prompt and the reviewer-code prompt that every epic-step PR marks its row `done` in `PLAN.md`, adds a DEVLOG entry, and updates any `config.json` or doc the change touches, and that the code reviewer fails a PR that skips them; and that a follow-up is proposed in a PR or `decision.md`, never filed as an issue. It adds to the sections step 3 wrote, and marks its own row and DEVLOG entry, since the rule doesn't exist until it merges. | `grep` finds each rule in all three files; the next epic-step spec lists the PLAN and DEVLOG edits | done 2026-12-05 (#25) |
| 4b | **Concurrency is a setting:** `concurrency` in `config.json` is a positive whole number (default 1, no upper limit), and `job` and `preflight` refuse anything else; the concurrency tests are rewritten; no stale check, rebase or force-push, since syncing with `main` happens at merge time in 4c; ADR 5 is rewritten around a settable `concurrency` with an `amended_by` note. | Tests set `concurrency` to 2 and show two jobs run and a third is held; 1, 2, 3 and larger are accepted and 0, negatives, non-integers and booleans refused by `job` and `preflight`; with 1 nothing changes; ADR 5 carries an `amended_by` note | done 2026-12-05 (#32) |
| 4c | **Auto-merge is opt-in** (built after 4b, which only makes `concurrency` a setting): `factory/bin/job merge <n>` runs `gh pr merge --merge` and the factory skill calls it after `approved`, only when `auto_merge.enabled` is true in `config.json`; the approver still only recommends. It refuses, leaving the job `approved`, unless every GitHub check is green (at least one check exists and none is pending or failing) and no changed file matches `protected_paths` or `escalate_paths`. One helper in `job`, the one `advance approved` uses (#29), matches both lists against every added, changed, deleted and renamed file, so `protected_paths` is checked more strictly than the gate checks it, and `job merge` has no list of its own. It also refuses while `auto_merge.enabled` is true and `escalate_paths` is empty or missing, so turning it on before the owner's `factory/config.json` edit merges nothing. To cover what those lists leave out, 4c adds `factory/bin/*`, `docs/adr/*`, `GLOSSARY.md`, `README.md` and `docs/threat-model.md` to `escalate_paths` in `templates/config.json`, and its PR gives the owner the same edit for `factory/config.json`; `AGENTS.md`, `PLAN.md` and `DEVLOG.md` stay off both lists (step 2a). The `auto_merge` block is only `enabled`, added to `templates/config.json` too, off; the owner turns it on by hand. Sync at merge, as the original factory does, replaces any stale check: before `gh pr merge`, `job merge` fetches `origin/<base>` and, when the branch is behind it, runs `git merge --no-edit origin/<base>` into the job's branch (a merge commit, never a rebase, never a force-push), runs the gate again, and pushes with a plain `git push`. A conflict is aborted with `git merge --abort`, and a failing gate stops it; either way the job goes to `needs-human` and nothing merges. The protected and escalate checks run on the synced branch. A merge posts a PR comment and sets `merged_by: factory` in `job.json`; `job queue`, which already notices a merge made on GitHub, sets `merged_by: owner` unless `factory` is already there; `job summary` shows it. ADR 4 is amended (not replaced) with an `amended_by` note and ADR 6 "Auto-merge is opt-in" is added; GLOSSARY gains Auto-merge and changes Owner and Recommendation; `AGENTS.md`, the factory skill's guardrails and `approver.md` change; step 4's no-merge-path tests become "only inside `job merge`". | Tests show: with `enabled` false `gh pr merge` is never called; a failing check, a pending check, no checks, an added or changed file matching `protected_paths`, one matching `escalate_paths`, `enabled` with an empty `escalate_paths`, and a job not `approved` each refuse and leave the job `approved`; a branch behind `main` is merged with `main`, gated again and pushed without force before it merges; a merge conflict or a failing gate after the sync goes to `needs-human` and calls no merge; success calls `gh pr merge --merge` once, posts the PR comment and sets `merged_by: factory`; a merge made on GitHub sets `merged_by: owner`; `job summary` shows it; nothing pushes to the base; `templates/config.json` has the `auto_merge` block, off, and the five added `escalate_paths` entries. ADR 4 carries an `amended_by` note; the owner approves the ADRs and GLOSSARY in the PR | todo |
| 5 | **Tests for sync-issues:** create, update, label, close and reopen against a fake `gh`, and the dry run changing nothing. | `bash factory/checks.sh` runs them and CI is green | todo |
| 6 | **Installer:** `bin/software-factory` with `install`, `update` and `doctor`, `factory/installed.json`, and tests. | The tests install into a temp repo, refuse an update over an edited core file, and change nothing without `--yes` | todo |
| 7 | **Builder uses verify-in-browser:** when the target project has `.claude/skills/verify-in-browser/`, the builder checks pages with it, as the UX and UI reviewers do. | `builder.md` says so, in the same words as the reviewers | todo |
| 7a | **pr-tour on escalation** (#16): when the approver escalates a PR that changes more than `pr_tour.when_files_over` files, the factory runs pr-tour as it does on approval, and gives the owner the path. | `.claude/skills/factory/SKILL.md` says so under the ESCALATE branch | todo |
| 7b | **Dashboard status colors:** in `factory/dashboard.html`, an approved job's card says "MERGE IT" in green text with a green border; needs-info is yellow; needs-human stays red. | With one job in each stage, the dashboard shows green "MERGE IT", yellow needs-info and red needs-human | todo |
| 8 | **CHANGELOG:** `CHANGELOG.md` with v0.1.0, listing what steps 2 to 7b changed. | It names each step from 2 to 7b, lettered ones included | todo |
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
- Step 4c: turn `auto_merge.enabled` on in `factory/config.json` (a protected path), if wanted; approve the ADRs and GLOSSARY in its PR, which never auto-merges because it touches `factory/bin/`.
- Every merge, and starting the factory (`/factory run`).

### Docs to update

| Doc | What changes | Step |
|---|---|---|
| `factory/conventions.md` | the plan/devlog and follow-up rule | 4a |
| `docs/adr/0004-only-the-owner-merges.md`, new ADR 6, `GLOSSARY.md` | amend ADR 4; add auto-merge; change Owner and Recommendation | 4c |
| `AGENTS.md` | the conventions, concurrency, auto-merge and installer, once they exist (the profile is done) | 3, 4b, 4c, 6 |
| `README.md` | written: it is a stub | 11 |
| ticket-bay-bot's `AGENTS.md` | the factory section points at this repo | 12 |

## Open

- More projects adopt the factory, each in its own epic; a project with a frontend sets
  `frontend: true` and adds verify-in-browser.
- A Claude Code plugin instead of copies ([ADR 2](../adr/0002-installed-by-copy.md)), if keeping
  several projects updated gets costly.
- An `examples/` folder with this epic's jobs (intake, spec, build, reviews, decision), once they
  exist.
