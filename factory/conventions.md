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
- Factory jobs use `<type>/issue-<n>-<slug>`, where `<slug>` is the job id's slug in lowercase.
- A job id is `<counter>-<slug>`. For an issue titled `<PREFIX>-<#>-<Name>`, the slug is the prefix in capitals, the
  `#` and the first three words of the name: id `<counter>-<PREFIX>-<#>-<three words>`, branch
  `<type>/issue-<n>-<prefix>-<#>-<three words>`. For any other title it is the first four words: id
  `<counter>-<four words>`, branch `<type>/issue-<n>-<four words>`.
- `former_ids` in a job's `job.json` lists the job's earlier ids; `factory/lib/cost.py` also counts the transcripts
  that name them, so a renamed job keeps its cost.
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
  | Prefix | # | Step | Summary | Tasks | Done when | Status |
  |---|---|---|---|---|---|---|
  | ABC | 4 | Retry a failed upload | Uploads that fail on a network error now retry three times with a growing wait, so a short outage no longer loses a user's file. | <ol><li>**retry**: in `upload.py`, retry a failed upload three times, waiting 1, 2 and 4 seconds</li><li>**tests**: a test where the first two tries fail and the third succeeds</li></ol> | <ol><li>`bash checks.sh` passes</li><li>the retry test passes</li></ol> | todo |
  ```

- Prefix is three capital letters that stand for the epic. It is the same in every row of a plan
  and different in every plan.
- A step is named `<PREFIX>-<#>`, as in `PRW-23`.
- Step is the step's name as plain text: no `**`, no trailing colon, one line.
- Summary is one plain paragraph of 15 to 30 words, counted by splitting on whitespace, that tells
  a reader who hasn't read the Tasks what the step changes and why. It has no `<ol>`, `<li>`,
  `<br>` or `**`.
- Tasks holds one `<ol>` with one `<li>` per task, each `**name**: imperative text`. A cell is one
  line, and GitHub numbers the items.
- A task is the smallest piece of work: epic → step → task.
- Done when holds one `<ol>` too, with one `<li>` per check someone else can run. Never one
  run-on sentence.
- A builder that leaves part of a step undone says so in `build.md` and in the PR description,
  where it proposes the follow-up.
- Status is `todo` or `done <date> (#<pr>)`.
- A `|` inside a cell, even inside backticks (`` `VERDICT: PASS \| CHANGES` ``), is written `\|`.
  Unescaped, it splits the cell and `sync-issues.py` rejects the row.
- `docs/<topic>/DEVLOG.md` is append-only: dated entries, newest last. Never rewrite an old
  entry.
- No job PR edits an epic's `PLAN.md` or `DEVLOG.md`, or the root `CHANGELOG.md`. The builder writes
  `bookkeeping.md` in the job folder, and `job close-out` records it in those files after the merge.
- A job PR updates any other doc or config the change makes out of date, including the plan's "Docs to
  update" rows for that step. A `config.json` or other protected file that is out of date is not
  edited by the builder: the PR description names it for the owner to update.
- The code reviewer fails a PR that skips any of these.
- A follow-up (see Follow-up in `GLOSSARY.md`) is proposed in the PR description or in
  the round's `decision-<round>.md`, never filed as an issue. It becomes work only through a merged plan PR.

## Devlog

- This is the format of a step's entry in `docs/<topic>/DEVLOG.md`. The builder writes the items in
  `bookkeeping.md`, and `job close-out` adds the heading after the merge:
  `## <date>: <PREFIX>-<n> <step name> (#<pr>)`.
- Each item starts with its bold label. The items, in order:
  - `**<Part>.**`: what was built, one item per part, with a label that names the part.
  - `**Decisions.**`: a choice the plan left open, and why.
  - `**Checks.**`: what was run or tried, and what it showed.
  - `**Round <n> reviews.**`: what the reviews found, and what changed.
  - `**Round <n> feedback.**`: what the owner asked for, and what changed.
  - `**Left open.**`: what isn't done, and where it is proposed.
- At least one Part item and `**Checks.**` are always there. The others are there only when there is
  something to say.
- 10 to 20 lines is typical, not a limit.
- This covers new step entries only. An old entry is never rewritten, and a planning entry keeps its
  free form under a dated heading.

## Changelog

- This covers only what `job close-out` writes. No existing entry is reformatted or moved.
- After a job's merge, the close-out writes the job's items under `## Unreleased` of the root
  `CHANGELOG.md`. It writes none when that file or heading is missing.
- The sections, in order: Upgrading, Added, Changed, Fixed.
- New items go above the first item of Added, Changed and Fixed, so the newest merge is on top. In
  Upgrading, which reads oldest first, they go after the last item. One job's items keep their order.
- An item ends with a space, the link to its pull request and a period. One final period of the item
  moves behind the link, and any other ending stays before it:

  ```markdown
  - Uploads retry three times ([#7](https://github.com/<owner>/<repo>/pull/7)).
  ```

- When the item's last line would be longer than 120 characters with the link and its period, they go
  on a new line, indented two spaces. The item's own text is never rewrapped.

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
