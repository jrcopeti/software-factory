---
name: add-step
description: "Add one step to an existing epic plan. Use when the owner says add a step, one more step, add a task to the epic, add this to the plan, or hands over a single step-sized task for an epic that already has a PLAN.md. Skips the grill: asks at most one question (a testable Done when, only if missing), adds one lettered row to the Steps table and one DEVLOG entry, runs /code-review, opens the plan PR and loops on the owner's review. After the owner merges, runs sync-issues.py (dry run, then --yes on approval). Never files an issue before the merge, never merges and never runs /factory run: the owner does both."
model: opus
---

# Adding one step to an epic

Input: one step-sized task and its epic plan (`docs/<topic>/PLAN.md`). For a new
epic or several steps, use `planning-epic` instead. Run on Opus unless the owner
names another model.

## Steps

1. **Check the task.** It needs a testable "Done when": a check someone else can run.
   If it has one, ask nothing. If not, **Ask** the owner for one, the only question
   you may ask. Done when the task has a Done when.

2. **Edit on a new branch off fresh main.** Follow the Branches, Plan and devlog sections of
   `factory/conventions.md`:
   `git checkout main && git pull && git checkout -b docs/<topic>-add-<slug>`.
   - **PLAN.md:** add exactly one row in the existing table shape, numbered with a
     letter after the step it extends (`8f`, `4d`), Status `todo`:

     ```markdown
     | 8f | **Name:** imperative description. | a check someone else can run | todo |
     ```

     Never renumber or edit other rows. Add a Docs to update row or a Needs the
     owner line only when this step needs one.
   - **DEVLOG.md:** append one dated entry: what was added and why.

   Done when `git diff main --stat` shows only the plan and devlog, and the plan diff
   has one new Steps row.

3. **Review, fix, commit, open the PR.** Run `planning-epic` steps 3 to 5: `/code-review`
   with `--max-findings all` and every finding fixed, a one-line Conventional Commits
   message (`docs(<topic>): add step <n>`), push, and `gh pr create --base main --title "docs: <topic> add step <n>"`.
   Done when the PR URL is in the conversation.

4. **Ask** the owner to review the PR. Stop and wait. On proposed fixes, apply them, go
   back to step 3 and push to the same PR (`planning-epic` steps 6 and 7).
   Done when the owner approves; the owner merges.

5. **File the issue, after the merge only.** Continue only when
   `gh pr view <n> --json state --jq .state` prints `MERGED`. Then `git checkout main && git pull` and dry-run:

   ```bash
   .claude/skills/planning-epic/scripts/sync-issues.py docs/<topic>/PLAN.md
   ```

   Only when the new step needs the owner's hands (a VPS touch, an email, a merge),
   add `--no-factory <n>` with its step number; never pass the flag without a number.
   Show the dry run, **Ask** the owner to approve it, then run the same command again
   with `--yes`. Done when a second dry run prints `in sync: nothing to do`.

Then tell the owner the step is ready for `/factory run`, and stop.

## Gotchas

- Never file an issue before the merge, never merge, never run `/factory run`.
- At most one question, and only for a missing Done when. Don't grill.
- One row and one DEVLOG entry; no renumbering, no other plan edits.
- `/code-review` with no effort level reuses the last one typed. If the owner typed
  `high` or `max` earlier, say so before step 3.
