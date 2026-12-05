# Conventions

The rules every agent follows: the planner, the factory agents and the owner's own
sessions. Project-specific rules go in `factory/project.md`, not here.

## Branches

- Conventional Branch: `<type>/<slug>`.
- Factory jobs use `<type>/issue-<n>-<slug>`.
- The types are those in `branch_types` in `factory/config.json`: `feat`, `fix`, `docs`,
  `chore`, `refactor`, `test`, `ci`.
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
  | # | Step | Done when | Status |
  |---|---|---|---|
  | 1 | **Name:** imperative description. | a check someone else can run | todo |
  ```

- Status is `todo` or `done <date> (#<pr>)`.
- `docs/<topic>/DEVLOG.md` is append-only: dated entries, newest last. Never rewrite an old
  entry.

## Code review

- Run `code-review` with `--max-findings all` and no effort level.
- Each finding has a severity, a scenario and a fix.
- Every finding is fixed, or says why not.
