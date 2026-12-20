---
name: add-step
description: "Add one step to an existing epic plan with a one-round grill. Use when the owner says add a step, one more step, add a task to the epic, add this to the plan, /add-step, or hands over a single step-sized task, a follow-up or a fix for an epic that already has a PLAN.md, even when they don't say step. Looks up the facts itself, then asks one round of five to ten questions with a recommended answer each, so the row is as well planned as a plan-epic row without the long grill. Never guesses. Picks the number with next-number.py, adds one Steps row and one DEVLOG entry, runs /code-review, opens the plan PR, loops on the owner's review, and after the owner merges runs sync-issues.py (dry run, then --yes on approval). Never files an issue before the merge, never merges, never runs /factory run. For a new epic or several steps, use plan-epic."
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
   Summary, Tasks, Done when, Status `todo`), plus any Docs to update row and Needs the owner line. If an answer opened
   a branch the round didn't cover, ask only that follow-up here, in the same message;
   never a second round. **Ask** the owner to confirm. Done when the owner says yes. If
   the request is still unclear, say what is missing and stop: never guess.

4. **Edit on a new branch off the fresh base branch** (`<base>` is `base_branch` in
   `factory/config.json`). Follow the Branches, Plan and devlog sections of
   `factory/conventions.md`:
   `git checkout <base> && git pull && git checkout -b docs/<topic>-add-<slug>`.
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
   - **DEVLOG.md:** append one dated entry: what was added, why, and the decisions the
     round made.

   Done when `git diff <base> --stat` shows only the plan and devlog, and the plan diff
   has one new Steps row.

5. **Review.** Stage the plan and devlog, then call the Skill tool with `code-review`
   and args `--max-findings all`, no effort level (the Code review section of
   `factory/conventions.md`). Done when its findings are in the conversation, each with
   a severity, a scenario and a fix.

6. **Fix** every finding. Done when each one is fixed, or says why not.

7. **Commit and open the PR.** Commit with a one-line Conventional Commits message,
   `docs(<topic>): add step <n>`, push, and
   `gh pr create --base <base> --title "docs: <topic> add step <n>"`. Done when the PR
   URL is in the conversation.

8. **Ask** the owner to review the PR: approve, or propose fixes. Stop and wait. On
   fixes, apply them, go back to step 5 and push to the same PR. On approval, the owner
   merges; never merge yourself. Done when
   `gh pr view <n> --json state --jq .state` prints `MERGED`.

9. **File the issue, after the merge only.** `git checkout <base> && git pull`, then
   dry-run:

   ```bash
   .claude/skills/plan-epic/scripts/sync-issues.py docs/<topic>/PLAN.md
   ```

   Only when the new step needs the owner's hands (a VPS touch, an email, a merge), add
   `--no-factory <n>` with its step number; never pass the flag without a number. Show
   the dry run, **Ask** the owner to approve it, then run the same command again with
   `--yes`. Done when a second dry run prints `in sync: nothing to do`.

Then tell the owner the step is ready for `/factory run`, and stop.

## Gotchas

- Never file an issue before the merge, never merge, never run `/factory run`.
- Never guess. One round of five to ten questions, not a long grill and not a second
  round; a follow-up goes in step 3's confirmation.
- Don't spawn an agent to read the plan or a few files: read them yourself, it is faster.
  Use one only for a sweep across many files.
- One row and one DEVLOG entry; no renumbering, no other plan edits beyond the confirmed
  Docs to update row and Needs the owner line.
- `/code-review` with no effort level reuses the last one typed. If the owner typed
  `high` or `max` earlier, say so before step 5.
