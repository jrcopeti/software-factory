---
name: plan-epic
description: "Plan a whole epic, then file its steps as factory issues. Make sure to use this skill whenever the owner wants to plan an epic, a new feature, a rewrite or any multi-step project, or to be grilled on one, even when they never say epic: plan an epic, new epic, let's plan, plan this feature, break this into steps, write the plan and the issues, write PLAN.md and DEVLOG.md, or an epic's steps need to change. Grills the owner with docs, writes docs/<topic>/PLAN.md and DEVLOG.md, runs /code-review, dry-runs sync-issues.py, opens the plan PR without asking, and after the owner merges files one GitHub issue per step with the queue label. Adding one step to an existing plan is not this skill: use add-step. Never merges and never starts the factory: the owner does both."
model: fable
---

# Planning an epic

The owner is in the loop at every step marked **Ask**. This skill runs on `models.plan-epic` in
`factory/config.json`, which Claude Code takes from this file's frontmatter; `preflight` checks
the two match. The factory starts only when the owner says `/factory run`.

## Steps

0. **Preflight.** Run `factory/bin/preflight --planning`. If it prints FAIL, stop and show the
   owner its output. Done when it prints `preflight: ready`.

1. **Grill with docs.** Branch first, off a fresh base branch (`<base>` is `base_branch` in
   `factory/config.json`), so the glossary and ADRs the grill writes land on the plan branch:
   `git checkout <base> && git pull && git checkout -b docs/<topic>-plan`.

   Right after the branch is made, before you write any other file, record the merged jobs that wait
   for a close-out. From the checkout of that branch, run `factory/bin/job close-out --here`. In a
   linked worktree, where `git rev-parse --path-format=absolute` gives different paths for `--git-dir`
   and `--git-common-dir`, run the main checkout's script there instead:

   ```bash
   "$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/factory/bin/job" close-out --here
   ```

   Job folders exist only in the main checkout, so in a linked worktree the worktree's own
   `factory/bin/job` prints `close-out: nothing to record` while jobs wait. The command can write the
   root `CHANGELOG.md`, and `PLAN.md` and `DEVLOG.md` of any epic with a recorded job. It commits
   nothing: those files go in with the plan. On exit 0 go on, whatever lines it printed. When it
   refuses because a close-out pull request is still open, tell the owner to merge or close that one
   first, and stop. On any other non-zero exit, show its output and stop. `bad arguments` in a linked
   worktree means that the main checkout is behind the base and its script has no `close-out` yet, so
   ask the owner to pull there.

   Then read `factory/conventions.md` and the project's docs (for example `AGENTS.md` and `docs/`),
   and call the Skill tool twice, for `mattpocock-skills:grilling` and `mattpocock-skills:domain-modeling`
   (together they are `grill-with-docs`). Grill until the design tree is empty. A builder that
   never talks to the owner guesses whatever a row leaves open, so before the grill ends it must
   have settled, for every step: a check someone else can run, the docs and config the step makes
   out of date, and anything only the owner's hands can do. **Ask** the owner for the epic's
   prefix: three capital letters that no other `docs/*/PLAN.md` uses. **Ask** the owner to confirm
   the shared understanding. Done when the owner says yes and the glossary and ADRs from the grill
   are written.

2. **Write PLAN.md and DEVLOG.md.** On the branch from step 1, follow the Branches, Plan and devlog sections of `factory/conventions.md`. Write the Steps table in
   exactly this shape, one row per step, each step small enough for one PR, with the epic's prefix
   in every row. The Summary is one plain paragraph of 15 to 30 words, and the Tasks one `<ol>` of
   tasks, as in this filled example row:

   ```markdown
   | Prefix | # | Step | Summary | Tasks | Done when | Status |
   |---|---|---|---|---|---|---|
   | ABC | 4 | Retry a failed upload | Uploads that fail on a network error now retry three times with a growing wait, so a short outage no longer loses a user's file. | <ol><li>**retry**: in `upload.py`, retry a failed upload three times, waiting 1, 2 and 4 seconds</li><li>**tests**: a test where the first two tries fail and the third succeeds</li></ol> | <ol><li>`bash checks.sh` passes</li><li>the retry test passes</li></ol> | todo |
   ```

   When a step comes from an item of a job's `recheck.md`, make its last task
   `<li>**source**: from recheck of job <job-id>: <the item's title></li>`, so the follow-ups the owner
   took can be counted later. Cite the title, never the item's number, which a later recheck
   changes. Never put it in the Summary, which has a word limit.

   Write a `|` inside a cell as `\|`. Put in Docs to update and Needs the owner what the grill
   confirmed, and nothing else. The DEVLOG starts with one dated entry: the grill and the
   decisions it made. Done when the plan has every section the conventions name and one Steps row
   per step.

3. **Review.** Stage the plan, the devlog, the glossary and ADRs the grill wrote, and the files the
   close-out wrote, then call the Skill tool with `code-review` and args `--max-findings all`, no
   effort level (the Code review section of `factory/conventions.md`). Done when the review has run and
   its findings are in the conversation: severity, scenario, fix.

4. **Fix** every finding. Done when each one is fixed, or says why not.

5. **Dry-run the issues.** Do this last before the commit, once every fix is in:

   ```bash
   .claude/skills/plan-epic/scripts/sync-issues.py docs/<topic>/PLAN.md
   ```

   Add the `--no-factory` list when step 8 will. With no apply flag it files nothing. It reads the
   table the way the real run after the merge will, so a row it would refuse (a Summary outside 15
   to 30 words, an unescaped `|`, a prefix another plan uses) fails here, where the fix is one
   edit, and not after the merge, where it costs a fix PR. If it exits non-zero, fix the row and
   run it again. A review fix can lengthen a Summary, so run it again after any later edit to the
   table. Done when it exits zero and prints one `create` line per step that isn't done.

6. **Commit and open the PR.** Don't ask first: the owner asked for this PR by starting the skill,
   and their say comes at the review in step 7. Check that `git branch --show-current` still prints
   the branch from step 1, because a review can leave the checkout on another one. Commit the
   plan and what the close-out wrote together, with a one-line Conventional Commits message
   (`docs(<topic>): plan the epic`; the Commits section of `factory/conventions.md`),
   push, and `gh pr create --base <base> --title "docs: <topic> plan"`. Done when the PR URL is in the conversation.

7. **Ask** the owner to review the PR: give feedback, or merge it. Stop and wait. Put step 5's
   dry-run output in the message, because merging the PR approves every line of it: step 8 applies
   those lines without asking again. Name each line the owner might not expect (a `close`, a
   `warn`, an `update` or a `create` for a step this PR doesn't touch) and say what it will do. When
   the close-out recorded jobs, list them in the message too, from its `record` lines. On feedback,
   apply it, go back to step 3 and push to the same PR. Never merge yourself. Done when the owner
   says it is merged. Take their word: don't check with `gh pr view`.

8. **File the issues, after the merge only.** `git checkout <base> && git pull`, then look at the
   plan: `git diff <branch> -- docs/<topic>/PLAN.md` shows whether the base branch has this PR's
   rows (`<branch>` is the plan branch). This is a local check, not a `gh` call. If the rows are
   missing, the PR isn't merged: tell the owner and wait. Then run step 5's dry run again:

   ```bash
   .claude/skills/plan-epic/scripts/sync-issues.py docs/<topic>/PLAN.md --no-factory <steps only the owner can do>
   ```

   Take the `--no-factory` list from the plan's Needs the owner section (a VPS touch, an email, a
   merge) and write it as step numbers joined by commas with no spaces, as in `--no-factory 6c,6d`:
   the script takes a list with a space in it as a usage error. With no such step, leave the flag
   out, because the script refuses it without a number.
   This dry run is a check, not a question for the owner. It is clean when it exits zero, prints
   every line the owner saw in step 7's message, and prints no other line. When it is clean, run
   the same command with `--yes` right away and report the issues it filed. Anything else stops the
   filing: a non-zero exit, a missing line, or a new line (another PR merged in between). Show the
   owner the output and wait. On their word, start this step again from the pull: `--yes` runs only
   when the fresh dry run prints what they approved, never on the old checkout. If `--yes` exits
   non-zero, show its output and stop: some issues may be filed and some not, and the script finds
   issues by their marker, so running it again is safe. Done when `--yes` exits zero; no dry run
   after it.

Then tell the owner the epic is ready for `/factory run`, and stop. When `--yes` did not run, say
that instead.

## When the steps change

To add a single step, use `add-step`. For other changes, branch off a fresh base branch
(`git checkout <base> && git pull && git checkout -b docs/<topic>-<slug>`). Right after the branch is
made, before you write any other file, run `factory/bin/job close-out --here`, or in a linked worktree
the command step 1 gives, and stop where step 1 says to stop. Then change `PLAN.md` and add a DEVLOG
entry, and run steps 3 to 8. The branch step 6 checks is this one, not step 1's, and
its commit message and PR title say what changed, not `plan the epic`.
Leave the rows, entries and changelog lines the close-out wrote as they are. In your own edits, change
only the rows the owner named, and never renumber a row: an issue is tied to its step by
the number in its marker, so a renumbered step closes one issue and files another.

Step 5's dry run is done here when it exits zero, whatever it prints: an `update` line for a row
whose issue, open or closed, no longer matches it, a `close` line for a removed or done row with an
open issue, a `create` line for a new row, `label` and `skip` lines, or `in sync: nothing to do`
when no issue changes. The script retitles, relabels and closes issues to match. It never reopens
one: for a closed issue whose step isn't done it prints `warn`, and the owner reopens it by hand or
changes the plan.

## Gotchas

- The script finds issues by the marker on the body's first line
  (`<!-- epic:<plan path> step:<n> -->`). Never edit that line on GitHub.
- Every open issue with the queue label (`labels.queue` in `factory/config.json`) is built. A step
  that needs the owner's hands never gets the label: pass it to `--no-factory`.
- Never file an issue before the merge: until then `sync-issues.py` runs only as a dry run. The dry
  run lists the repo's issues with `gh`, so it needs the network.
- `job close-out` sets the step's Status to `done <date> (#<pr>)` after the merge. Don't set it by
  hand for a factory step.
- `grill-with-docs` can't be called by an agent; it is the two skills in step 1.
- `/code-review` with no effort level reuses the last one typed. If the owner typed `high` or
  `max` earlier, say so before step 3.
