---
name: plan-epic
description: "Plan a whole epic, then file its steps as factory issues. Make sure to use this skill whenever the owner wants to plan an epic, a new feature, a rewrite or any multi-step project, or to be grilled on one, even when they never say epic: plan an epic, new epic, let's plan, plan this feature, break this into steps, write the plan and the issues, write PLAN.md and DEVLOG.md, or an epic's steps need to change. Grills the owner with docs, writes docs/<topic>/PLAN.md and DEVLOG.md, runs /code-review, opens the plan PR, and after the owner merges files one GitHub issue per step with the queue label. Adding one step to an existing plan is not this skill: use add-step. Never merges and never starts the factory: the owner does both."
model: fable
---

# Planning an epic

The owner is in the loop at every step marked **Ask**. This skill runs on `models.plan-epic` in
`factory/config.json`, which Claude Code takes from this file's frontmatter; `preflight` checks
the two match. The factory starts only when the owner says `/factory run`.

## Steps

0. **Preflight.** Run `factory/bin/preflight --planning`. If it prints FAIL, stop and show the
   owner its output. Done when it prints `preflight: ready`.

1. **Grill with docs.** Read `factory/conventions.md` and the project's docs (for example
   `AGENTS.md` and `docs/`), then call the Skill tool twice, for `mattpocock-skills:grilling` and
   `mattpocock-skills:domain-modeling` (together they are `grill-with-docs`). Grill until the
   design tree is empty. **Ask** the owner for the epic's prefix: three capital letters that no
   other `docs/*/PLAN.md` uses. **Ask** the owner to confirm the shared understanding. Done when the
   owner says yes and the glossary and ADRs from the grill are written.

2. **Write PLAN.md and DEVLOG.md.** Branch off a fresh base branch (`<base>` is `base_branch` in
   `factory/config.json`): `git checkout <base> && git pull && git checkout -b docs/<topic>-plan`.
   Follow the Plan and devlog section of `factory/conventions.md`. Write the Steps table in
   exactly this shape, one row per step, each step small enough for one PR, with the epic's prefix
   in every row. The Summary is one plain paragraph of 15 to 30 words, and the Tasks one `<ol>` of
   tasks, as in this filled example row:

   ```markdown
   | Prefix | # | Step | Summary | Tasks | Done when | Status |
   |---|---|---|---|---|---|---|
   | ABC | 4 | Retry a failed upload | Uploads that fail on a network error now retry three times with a growing wait, so a short outage no longer loses a user's file. | <ol><li>**retry**: in `upload.py`, retry a failed upload three times, waiting 1, 2 and 4 seconds</li><li>**tests**: a test where the first two tries fail and the third succeeds</li></ol> | <ol><li>`bash checks.sh` passes</li><li>the retry test passes</li></ol> | todo |
   ```

   The DEVLOG starts with one dated entry: the grill and the decisions it made. Done when
   `scripts/sync-issues.py docs/<topic>/PLAN.md` prints one `create` line per step that isn't done.

3. **Review.** Stage the plan, then call the Skill tool with `code-review` and args
   `--max-findings all`, no effort level (the Code review section of `factory/conventions.md`).
   Done when the review has run and its findings are in the conversation: severity, scenario, fix.

4. **Fix** every finding. Done when each one is fixed, or says why not.

5. **Commit and open the PR.** Commit with a one-line Conventional Commits message
   (`docs(<topic>): plan the epic`; the Commits section of `factory/conventions.md`), push, and
   `gh pr create --base <base> --title "docs: <topic> plan"`. Done when the PR URL is in the
   conversation.

6. **Ask** the owner to review the PR: approve, or propose fixes. Stop and wait. Done when the
   owner answers.

7. **Loop or merge.** On proposed fixes: apply them, go back to step 3, and push to the same PR.
   On approval: the owner merges. Never merge yourself. Done when
   `gh pr view <n> --json state --jq .state` prints `MERGED`.

8. **File the issues.** `git checkout <base> && git pull`, then dry-run:

   ```bash
   .claude/skills/plan-epic/scripts/sync-issues.py docs/<topic>/PLAN.md --no-factory <steps only the owner can do>
   ```

   Take the `--no-factory` list from the plan's Needs the owner section (a VPS touch, an email, a
   merge). Show the dry run. **Ask** the owner to approve it, then run it again with `--yes`. Done
   when a second dry run prints `in sync: nothing to do`.

Then tell the owner the epic is ready for `/factory run`, and stop.

## When the steps change

To add a single step, use `add-step`. For other changes, change `PLAN.md` and add a DEVLOG entry
on a new branch, then run steps 3 to 7. After the merge, run step 8 again: the script retitles,
relabels, reopens and closes issues to match. The docs and the issues never differ after a merge.

## Gotchas

- The script finds issues by the marker on the body's first line
  (`<!-- epic:<plan path> step:<n> -->`). Never edit that line on GitHub.
- Every open issue with the queue label (`labels.queue` in `factory/config.json`) is built. A step
  that needs the owner's hands never gets the label: pass it to `--no-factory`.
- The factory's builder sets the step's Status to `done <date> (#<pr>)` in its PR. Don't set it by
  hand for a factory step.
- `grill-with-docs` can't be called by an agent; it is the two skills in step 1.
- `/code-review` with no effort level reuses the last one typed. If the owner typed `high` or
  `max` earlier, say so before step 3.
