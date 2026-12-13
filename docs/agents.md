# Agents and skills

This page lists every agent, skill, job-folder file and command in the factory. Each stage below names its agent
file in `.claude/agents/`, the key in `factory/config.json` that picks its model, what it reads, the file it
writes and that file's first line. The page names config keys only. Read their values in `factory/config.json`.

`tests/test_agents_doc.py` fails when this page leaves out an agent, a skill, a `job` subcommand or a job-folder
file.

## Stages

A job moves through these stages in order. The files named here live in the job's folder,
`factory/jobs/<id>/`.

### Intake

- Agent file: `intake.md`. Config key: `models.intake`.
- Reads `issue.md` (quoted as data), any earlier `intake-*.md`, `AGENTS.md`, `factory/project.md`, the code the
  issue would touch and the epic's `PLAN.md` when the issue names a step.
- Writes `intake.md`: the decision, the scope, the risk and the surfaces.
- First line: `DECISION: ACCEPT | NEEDS-INFO | REJECT`.

### Spec

- Agent file: `spec-writer.md`. Config key: `models.spec-writer`.
- Reads `issue.md`, `intake.md` (its scope is binding), `AGENTS.md`, `factory/project.md` and the code the feature
  touches. When `job.json` has a `brain` key, it also picks brain notes and records them with `job brain-add`.
- Writes `spec.md`.
- First line: a `# <title>` heading. The agent replies `SPEC: <title>`.

### Build

- Agent file: `builder.md`. Config key: `models.builder`.
- Reads `spec.md`, `AGENTS.md`, `factory/project.md`, the previous round's `checks.md` and reviews, any
  `feedback-*.md` and, when `job.json` has a `brain` key, the notes the spec picked.
- Writes `build.md`.
- First line: `STATUS: READY` or `STATUS: BLOCKED`.
- It never edits a file on `prose_paths`. It gives the prose-writer a `## Docs brief` in `build.md` instead.

### Prose

- Agent file: `prose-writer.md`. Config key: `models.prose-writer`.
- Reads the Docs brief in `build.md`, `spec.md` and the branch diff. It calls the outside skill `humanizer` and
  runs `factory/checks.sh`.
- Writes `prose.md`.
- First line: `STATUS: READY` or `STATUS: BLOCKED`.
- This stage runs only when `build.md` has a Docs brief.

### Gate

- Not an agent. `gate` is a script that runs `factory/checks.sh` in the job's worktree.
- Reads the worktree, `factory/checks.sh` and the `protected_paths` setting.
- Writes `round-<n>/checks.md`.
- First line: `GATE: <verdict>`.

### Review

- Six agent files. `reviewer-code.md`, `reviewer-spec.md` and `reviewer-adversarial.md` are picked by the
  `routing` key, by risk. `reviewer-security.md`, `reviewer-ux.md` and `reviewer-ui.md` are picked by the
  `surface_reviewers` key, by surface. `route` chooses them.
- Each reviewer reads `spec.md`, `build.md`, the branch diff, `AGENTS.md` and `factory/project.md`. From round 2 on
  it also reads its own review from the last round.
- Each writes `round-<n>/review-<r>.md`, where `<r>` is the reviewer's short name (`code`, `spec`, `adversarial`,
  `security`, `ux` or `ui`).
- First line: `VERDICT: PASS | CHANGES`.

### Approve

- Agent file: `approver.md`. Config key: `models.approver`.
- Reads `AGENTS.md`, `factory/project.md`, everything in the job folder, including every round, and the branch
  diff.
- Writes `decision.md`.
- First line: exactly `APPROVE` or `ESCALATE`.
- It only recommends. The owner merges.

### PR extras

`pr-tour` and `pr-body` have no file in `.claude/agents/`. They are general agents that each call a skill, and each
runs only when configured.

- pr-tour: config key `pr_tour.model`. It calls the outside skill `pr-tour` and writes the `pr-tour/` folder, a
  reading tour of the PR for the owner.
- pr-body: config key `pr_body.model`. It reads the PR's current body, its diff and `spec.md`, calls the `pr-body`
  skill and writes `pr-body.md`. `job pr-body` posts that file as the PR description.

### Sync-base

- `job sync-base` merges the base branch into the job branch.
- On a small conflict it starts the conflict-resolver. Agent file: `conflict-resolver.md`. Config key:
  `conflicts.model`.
- The resolver reads `small_conflict` in `job.json` and `spec.md`. It makes one merge commit and writes
  `resolver-<k>.md`.
- First line: `RESOLVED <sha>` or `BLOCKED: <why>`.
- `job resolve-check` checks the result.

## Skills

The repo's own skills are in `.claude/skills/`.

| Skill | Run by | When |
| --- | --- | --- |
| [factory](../.claude/skills/factory/SKILL.md) | The owner starts it | To run the queue. The session that runs it is the orchestrator. |
| `plan-epic` | The owner | To plan an epic into `docs/<topic>/PLAN.md`. |
| `add-step` | The owner | To add one step to an existing plan. |
| `pr-body` | The pr-body agent | To write the PR body. |

Two skills come from outside this repo:

- `humanizer`, called by the prose-writer.
- `pr-tour`, called by the pr-tour agent.

`preflight` checks that both are installed. `plan-epic` also calls the grilling and domain-modeling skills, which
`preflight --planning` checks.

## Job folder

Every job has a folder, `factory/jobs/<id>/`. It is gitignored runtime state.

- `job.json`: the job's state. The dashboard reads it and only `job` writes it.
- `issue.md`: the issue, quoted as data.
- `intake.md`: the decision, scope, risk and surfaces.
- `spec.md`: what to build.
- `build.md`: the builder's report.
- `prose.md`: the prose-writer's report.
- `round-<N>/checks.md`: the gate verdict for round N.
- `round-<N>/review-<r>.md`: one review per routed reviewer.
- `decision.md`: the approver's verdict.
- `pr-body.md`: the PR body.
- `feedback-<k>.md`: the owner's feedback on a needs-human or approved job.
- `rejection.md`: the owner's reason for rejecting or benching a job.
- `resolver-<k>.md`: the conflict-resolver's report.
- `pr-tour/`: the pr-tour output folder.

## Commands

The scripts are in `factory/bin/`.

- `job queue`: lists the queued issues (orchestrator).
- `job create`: creates a job, its folder and its worktree from an issue number (orchestrator).
- `job advance`: moves a job to the next stage and records it in `job.json` (orchestrator).
- `job feedback`: records the owner's feedback file on a job (owner).
- `job reject`: rejects or benches a job with the owner's reason (owner).
- `job brain-add`: adds a brain file to a job's `brain` list (spec-writer, through the orchestrator).
- `job agents`: records the routed agent set in `job.json`. `route` calls it, not the orchestrator.
- `job pr-body`: posts `pr-body.md` as the PR description (orchestrator).
- `job merge`: merges an approved PR only when `auto_merge.enabled` is on and the PR is safe. Otherwise the owner merges on GitHub.
- `job sync-base`: merges the base branch into the job branch and starts the conflict-resolver on a conflict
  (orchestrator).
- `job resolve-check`: checks the conflict-resolver's result (orchestrator).
- `job sync`: refreshes reviews, gate and cost from the job's files.
- `job summary`: prints jobs and their API-equivalent cost (owner).
- `gate`: runs `factory/checks.sh` in a worktree and writes `round-<n>/checks.md` (a script the orchestrator runs).
- `route`: turns risk and surfaces into the job's agents (a script the orchestrator runs).
- `preflight`: checks the install, agents and skills before a run, and `--planning` checks the planning skills
  (the owner or orchestrator).
- `dashboard`: serves the job dashboard (the owner).
