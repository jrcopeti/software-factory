---
name: add-step
description: "Add one step to an existing epic plan with a one-round grill. Use when the owner says add a step, one more step, add a task to the epic, add this to the plan, /add-step, or hands over a single step-sized task, a follow-up or a fix for an epic that already has a PLAN.md, even when they don't say step. Looks up the facts itself, then asks one round of five to ten questions with a recommended answer each, so the row is as well planned as a plan-epic row without the long grill. Never guesses. Picks the number with next-number.py, adds one Steps row and one DEVLOG entry, runs /code-review, dry-runs sync-issues.py, opens the plan PR without asking, loops on the owner's review, and after the owner merges runs sync-issues.py again (dry run, then --yes when it is clean). Never files an issue before the merge, never merges, never runs /factory run. For a new epic or several steps, use plan-epic."
model: fable
---

# Adding one step to an epic

Input: one step-sized task and its epic plan (`docs/<topic>/PLAN.md`). For a new epic or
several steps, use `plan-epic` instead. It runs on `models.add-step` in
`factory/config.json`, which Claude Code takes from this file's frontmatter; `preflight` checks
the two match.

A step planned here gets built by an agent that never talks to the owner. Whatever the
row leaves open, the builder guesses. So the row must settle what `plan-epic`'s
grill would settle: scope, design, a check someone else can run, docs, and what needs the
owner. The difference is speed: you do the reading and ask everything in one round,
instead of a long grill one question at a time.

## Steps

0. **Preflight.** Run `factory/bin/preflight --offline`. Stop and show the owner its
   output only when a FAIL line is one this skill needs: the Python version, `gh`, or
   `skill add-step model`. Show any other FAIL (a missing reviewer skill, a label) as a
   warning and go on: adding a plan row doesn't use them. Done when none of those three
   fails.

1. **Look up the facts.** Facts are your job; decisions are the owner's. Before asking
   anything, read:
   - the plan: Goal, Decisions, the Steps rows near this one, Needs the owner, Docs to
     update;
   - `factory/conventions.md`, `GLOSSARY.md` and any ADR in `docs/adr/` the step touches;
   - the code, tests and docs the step would change (grep for them), and `protected_paths`
     and `escalate_paths` in `factory/config.json`.

   Never ask the owner what a file can tell you. Done when you can name the files the
   step changes and the plan rows it depends on.

2. **Grill in one round.** Send **one message with five to ten questions**, all at once,
   each with your recommended answer. Then stop and wait. Pick the questions whose
   answers change the row, from these:
   - **What and why:** what the step changes, when the request leaves it open.
   - **Scope:** what is in and out. If it can't fit one PR, say so and recommend
     `plan-epic` or splitting it.
   - **Design:** the choice between real alternatives, with the one you recommend.
   - **Edge cases:** the failure, empty or invalid input the step must handle.
   - **Done when:** a check someone else can run (a test, a grep, a command and its
     output). Always propose one.
   - **Number:** "Is this a follow-up to step `<n>`?", unless the owner gave a number
     (`/add-step <number> <task>`).
   - **Docs to update:** which docs, `CHANGELOG.md` and config it makes out of date.
   - **Needs the owner:** a protected or escalate path, a config edit, an install or
     anything only the owner's hands can do.
   - **Terms and decisions:** a new glossary term, or a decision that needs an ADR or
     clashes with a plan Decision.

   Format the round like this, and word each question so "yes" accepts your
   recommendation:

   ```
   ❓ **Q1 - <title>**: <question, with the options when there are several>

   ➡️ <your recommended answer>

   ---

   ❓ **Q2 - <title>**: ...
   ```

   A clear request still gets five questions: confirming scope, Done when, docs and
   owner needs is cheap, and it is what keeps the row as good as a grilled one. Put a
   question that depends on another one last, and give it a recommendation for each
   answer to the first. Done when the owner has answered every question.

3. **Confirm the row.** Show the exact Steps row you will add (Prefix, number, Step,
   Summary, Tasks, Done when, Status `todo`), plus any Docs to update row and Needs the
   owner line. If an answer opened a branch the round didn't cover, ask only that follow-up here, in the same message;
   never a second round. **Ask** the owner to confirm. Done when the owner says yes. If
   the request is still unclear, say what is missing and stop: never guess.

4. **Edit on a new branch off the fresh base branch** (`<base>` is `base_branch` in
   `factory/config.json`). Follow the Branches, Plan and devlog sections of
   `factory/conventions.md`:
   `git checkout <base> && git pull && git checkout -b docs/<topic>-add-<slug>`.

   Right after the branch is made, before you write any other file, record the merged jobs
   that wait for a close-out. From the checkout of that branch, run
   `factory/bin/job close-out --here`. In a linked worktree, where
   `git rev-parse --path-format=absolute` gives different paths for `--git-dir` and
   `--git-common-dir`, run the main checkout's script there instead:

   ```bash
   "$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/factory/bin/job" close-out --here
   ```

   Job folders exist only in the main checkout, so in a linked worktree the worktree's own
   `factory/bin/job` prints `close-out: nothing to record` while jobs wait. The command can
   write the root `CHANGELOG.md`, and `PLAN.md` and `DEVLOG.md` of any epic with a recorded
   job. It commits nothing: those files go in with the plan. On exit 0 go on, whatever lines
   it printed. When it refuses because a close-out pull request is still open, tell the owner
   to merge or close that one first, and stop. On any other non-zero exit, show its output
   and stop. `bad arguments` in a linked worktree means that the main checkout is behind the
   base and its script has no `close-out` yet, so ask the owner to pull there.

   Then edit the plan and the devlog:
   - **PLAN.md:** run the script, with `--extends <n>` for a follow-up, nothing for new
     work, or the owner's number:

     ```bash
     .claude/skills/add-step/scripts/next-number.py docs/<topic>/PLAN.md [--extends <n>] [<number>]
     ```

     It prints `number: <n>` and `after: <row number>`. If it exits non-zero, show its
     message, **Ask** the owner for a number and run it again with that number.
     Add the confirmed row in the existing table shape, with that number, right after
     the `after` row, Status `todo`. Copy the Prefix of the plan's existing rows into it.
     The Summary is one plain paragraph of 15 to 30 words, and the Tasks one `<ol>` of
     tasks, as in this filled example row:

     ```markdown
     | Prefix | # | Step | Summary | Tasks | Done when | Status |
     |---|---|---|---|---|---|---|
     | ABC | 4 | Retry a failed upload | Uploads that fail on a network error now retry three times with a growing wait, so a short outage no longer loses a user's file. | <ol><li>**retry**: in `upload.py`, retry a failed upload three times, waiting 1, 2 and 4 seconds</li><li>**tests**: a test where the first two tries fail and the third succeeds</li></ol> | <ol><li>`bash checks.sh` passes</li><li>the retry test passes</li></ol> | todo |
     ```

     Write a `|` inside a cell as `\|`. Never renumber or edit other rows. Add the
     confirmed Docs to update row and Needs the owner line, and nothing else.

     When the step comes from an item of a job's `recheck.md`, make its last task
     `<li>**source**: from recheck of job <job-id>: <the item's title></li>`, so the follow-ups the
     owner took can be counted later. Cite the title, never the item's number, which a later recheck changes. Never put it in the
     Summary, which has a word limit.
   - **DEVLOG.md:** append one dated entry: what was added, why, and the decisions the
     round made.

   Done when `git diff <base> --stat` shows only the plan, the devlog and the files the
   close-out wrote, and the plan diff has one new Steps row and no other change of yours
   beyond the confirmed Docs to update row and Needs the owner line.

5. **Review.** Stage the plan, the devlog and the files the close-out wrote, then call the
   Skill tool with `code-review` and args `--max-findings all`, no effort level (the Code
   review section of `factory/conventions.md`). Done when its findings are in the
   conversation, each with a severity, a scenario and a fix.

6. **Fix** every finding. Done when each one is fixed, or says why not.

7. **Dry-run the issue.** Do this last before the commit, once every fix is in:

   ```bash
   .claude/skills/plan-epic/scripts/sync-issues.py docs/<topic>/PLAN.md
   ```

   Add `--no-factory <n>` when step 10 will. With no apply flag it files nothing. It reads
   the table the way the real run after the merge will, so a row it would refuse (a
   Summary outside 15 to 30 words, an unescaped `|`, a wrong Prefix) fails here, where
   the fix is one edit, and not after the merge, where it costs a fix PR. If it exits
   non-zero, fix the row and run it again. A review fix can lengthen a Summary, so run it
   again after any later edit to the row. Done when it exits zero and prints a `create`
   line for the new step.

8. **Commit and open the PR.** Don't ask first: the owner asked for this PR by starting
   the skill, and their say comes at the review in step 9. Check that
   `git branch --show-current` still prints the branch from step 4, because a review can
   leave the checkout on another one. Commit the plan and what the close-out wrote
   together, with a one-line Conventional Commits message,
   `docs(<topic>): add step <PREFIX>-<n>` (the Commits section of `factory/conventions.md`),
   push, and `gh pr create --base <base> --title "docs: <topic> add step <PREFIX>-<n>"`: a
   step's name is its prefix and number, as in `PRW-23`. Done when the PR URL is in the
   conversation.

9. **Ask** the owner to review the PR: give feedback, or merge it. Stop and wait. Put
   step 7's dry-run output in the message, because merging the PR approves every line of
   it: step 10 applies those lines without asking again. Name each line that isn't the
   new step's `create` (an `update` or a `close` on another step's issue, a `warn`) and
   say what it will do. When the close-out recorded jobs, list them in the message too, from
   its `record` lines. On feedback, apply it, go back to step 5 and push to the same PR.
   Never merge yourself. Done when the owner says it is merged. Take their word: don't
   check with `gh pr view`.

10. **File the issue, after the merge only.** `git checkout <base> && git pull`, then look
    at the plan: `git diff <branch> -- docs/<topic>/PLAN.md` shows whether the base branch
    has this PR's row (`<branch>` is step 4's). This is a local check, not a `gh` call. If
    the row is missing, the PR isn't merged: tell the owner and wait. Then run step 7's dry
    run again. Only when the new step needs the owner's hands (a VPS touch, an email, a
    merge), add `--no-factory <n>` with its step number; never pass the flag without a
    number. This dry run is a check, not a question for the owner. It is clean when it
    exits zero, prints every line the owner saw in step 9's message, and prints no other
    line. When it is clean, run the same command with `--yes` right away and report the
    issue it filed. Anything else stops the filing: a non-zero exit, a missing line, or a
    new line (another PR merged in between). Show the owner the output and wait. On their
    word, start this step again from the pull: `--yes` runs only when the fresh dry run
    prints what they approved, never on the old checkout. If `--yes` exits non-zero, show
    its output and stop: some issues may be filed and some not, and the script finds
    issues by their marker, so running it again is safe. Done when `--yes` exits zero; no
    dry run after it.

Then tell the owner the step is ready for `/factory run`, and stop. When `--yes` did not
run, say that instead.

## Gotchas

- Never file an issue before the merge, never merge, never run `/factory run`. Before the
  merge, `sync-issues.py` runs only as a dry run.
- Never guess. One round of five to ten questions, not a long grill and not a second
  round; a follow-up goes in step 3's confirmation.
- Don't spawn an agent to read the plan or a few files: read them yourself, it is faster.
  Use one only for a sweep across many files.
- One row and one DEVLOG entry of your own; no renumbering, no other plan edits beyond the
  confirmed Docs to update row and Needs the owner line. What the close-out wrote comes on
  top: leave it as it is.
- `/code-review` with no effort level reuses the last one typed. If the owner typed
  `high` or `max` earlier, say so before step 5.
- The dry run lists the repo's issues with `gh`, so it needs the network.
