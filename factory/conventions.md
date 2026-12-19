# Conventions

The rules every agent follows: the planner, the factory agents and the owner's own
sessions. Project-specific rules go in `factory/project.md`, not here.

## Settings

- `factory/config.json` is the one place for the factory's settings: models, labels, branch
  types, the base branch, the path lists, limits and ports. Skills, agents and docs name a key
  (`labels.queue`, `base_branch`) and read its value from that file; they never copy the value.
- It is a protected path: only the owner edits it.

## Branches

- Conventional Branch: `<type>/<slug>`.
- Factory jobs use `<type>/issue-<n>-<slug>`.
- The types are those in `branch_types` in `factory/config.json`.
- A branch carries one type.

## Commits

- One-line Conventional Commits: `<type>(<scope>): <description>`.
- The type matches the branch type.
- One commit per distinct piece of work.

## Plan and devlog

- `docs/<topic>/PLAN.md` says what is true, never what happened. Its sections, in order:
  Goal, Done when, Decisions, Steps, Needs the owner, Docs to update, Open.
- The Steps table has one row per step, each small enough for one PR:

  ```markdown
  | # | Step | Description | Done when | Not done | Status |
  |---|---|---|---|---|---|
  | 1 | Name | (a) **name**: imperative text<br>(b) **name**: imperative text | (a) a check someone else can run<br>(b) another check | | todo |
  ```

- Step is the step's name as plain text: no `**`, no trailing colon, one line.
- Description starts straight with the list: one lettered bullet per piece of work,
  counting up (`(a) **name**: imperative text`, `(b) **name**: imperative text`, and so on). A cell
  is one line, so the bullets are separated by `<br>`.
- Done when is lettered bullets too, `(a) <a check someone else can run>`, one per check,
  separated by `<br>`. Never one run-on sentence.
- Not done is empty unless part of the step was left undone. Then it holds a lettered list
  `(a) <what>: <why>; <the follow-up, proposed in the PR description>`. The builder fills it when
  it sets Status to done.
- `sync-issues.py` still reads an older four-column table (no Description or Not done),
  where the Step cell is `**Name:** description`.
- Status is `todo` or `done <date> (#<pr>)`.
- A `|` inside a cell, even inside backticks (`` `VERDICT: PASS \| CHANGES` ``), is written `\|`.
  Unescaped, it splits the cell and `sync-issues.py` rejects the row.
- `docs/<topic>/DEVLOG.md` is append-only: dated entries, newest last. Never rewrite an old
  entry.
- Every PR that builds an epic step marks that step's row `done <date> (#<pr>)` in the epic's
  `PLAN.md` and appends a dated entry to the epic's `DEVLOG.md`.
- It also updates any doc or config the change makes out of date, including the plan's "Docs to
  update" rows for that step. A `config.json` or other protected file that is out of date is not
  edited by the builder: the PR description names it for the owner to update.
- The code reviewer fails a PR that skips any of these.
- A follow-up (see Follow-up in `GLOSSARY.md`) is proposed in the PR description or in
  the round's `decision-<round>.md`, never filed as an issue. It becomes work only through a merged plan PR.

## Public prose

- The builder never edits a file on `prose_paths`. The spec's `## Files` and `## Docs brief` decide the
  prose files, and `job owners` splits the files by `prose_paths` into `owners.prose`. The builder
  passes code-derived facts with `job brief-add`, which appends them to `job.json`. No command edits
  or removes one, and a new path joins `owners.prose`.
- The prose-writer writes the files in `owners.prose`, with the humanizer skill, and states only claims
  either brief, the spec or the code supports.
- The prose-writer fixes each claim the branch diff makes false, even when the brief doesn't name it. It reads
  every file in `prose.files` for such claims and lists each fix in `prose.md`.
- A small-conflict fix on a prose file is only reworded, and never changes a claim.

## Code review

- Run `code-review` with `--max-findings all` and no effort level.
- Each finding has a severity, a scenario and a fix.
- Every finding is fixed, or says why not.

## Brain

The repo's `AGENTS.md`, these conventions and `factory/project.md` win over the brain when they disagree.
