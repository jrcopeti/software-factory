# Prefix epic: devlog

## 2026-12-20: Prefix epic planned (steps 1 to 4)

The owner asked for a short name for every step, shared by the plan, the issue and the job. The
first plan put it in an open epic called Improvements (IMP), a home for one-off changes that fit no
other epic. Before the plan merged the owner made it a closed epic of its own, prefix-epic (PFX),
with these four steps and nothing else. That first plan's PR was closed and this one replaced it.

Today a step is a bare number. Issue titles from six plans look alike (`8 Smoke run`,
`8 A leak-review lens`), and a job id such as `124-23-one-decision-file` doesn't say which epic it
belongs to. The owner had already retitled two issues by hand, which the next sync would undo.

Reading the source found these facts:

- All six plans use the six-column table, 138 rows in total. Only one row fills Not done:
  extraction step 35.
- `sync-issues.py` finds an issue by the marker on the body's first line, so a new title edits the
  existing issue.
- A job id is the counter plus the first four lowercase words of the issue title. A title that
  starts with a prefix would lose a word of the name and the capitals, so the job command changes
  too.
- `next-number.py` finds the `#` column by its name, so it needs a test and no change.
- `job` already resolves an issue number or a job id in one place, `resolve`. `job create` takes
  only digits.

The grill settled these:

- **Prefixes:** EXT, PRW, BRN, JOB, MUT, TST and PFX. `sync-issues.py` enforces the shape and that
  no two plans share one. The grill called it a code; the owner chose "prefix" before the plan PR.
- **Title:** `<PREFIX>-<#>-<Name>` with hyphens.
- **Job id:** the prefix in capitals, then the step number and three words of the name. The branch
  stays lowercase.
- **Lists:** `<ol><li>` in the cell, numbered. Letters with `<ol type="a">` are left open.
- **Not done goes.** An undone part is reported in `build.md` and the PR description.
- **Done rows are converted by a script** that changes no wording, with a test that compares the
  cells. The owner's plan guideline says a done step is not rewritten; this is a format change.
- **One table shape** in `sync-issues.py`; both older ones are rejected.
- **Old jobs** are renamed by hand: the folder and three fields of `job.json`. A live job waits
  until it is merged.
- **Step names in text:** `PRW-23` from now on, and a new glossary term, Epic prefix.
- **`/factory run PRW-23`:** the owner added this in the grill. `job` resolves the name, in either
  case, wherever it takes an issue number. It is its own step, apart from the job id.

Two things were decided while writing the plan, not in the grill. The convert script ships with the
planning skill and is listed in `manifest.json`, so a target project can convert its plans after an
update. And this plan is written in the old table, because `sync-issues.py` rejects the new one
until step 1 is merged; step 1 converts it with the others.

The code review of the plan found ten problems, all fixed before the PR:

- `factory/lib/conflicts.py` keys a plan row by its first cell, which becomes the prefix. Step 1
  now keys it by the `#` cell.
- A job's cost is found by its folder name in the transcripts, so a rename would zero it. Step 2
  adds `former_ids` and step 4 fills it and compares the costs.
- A job's saved title is the issue's old title, so step 3 resolves a step name through the issue.
- About sixteen old cells open with a sentence before the lettered items. The script keeps the
  sentence and converts the items.
- The convert test reads fixtures, not the base commit, and three Done when checks that could not
  pass as written were reworded.

No ADR: the table and the names are easy to change back.

## 2026-12-20: step 1, plan table with an epic prefix (#388)

Built step 1 in one PR, as the plan's "One table shape" decision asks:

- The conventions, both planning skills and the builder describe the table Prefix, #, Step,
  Description, Done when, Status, with one `<ol>` per list cell and no Not done column. plan-epic
  asks the owner for the prefix in its grill, and add-step copies it from the plan's rows.
- `.claude/skills/plan-epic/scripts/convert-table.py` rewrites a plan's Steps table in place. It
  ran on all seven plans with BRN, EXT, JOB, MUT, PFX, PRW and TST. Before that, each plan's
  Steps table was saved under `tests/fixtures/plans/`, and a test converts each fixture and compares
  every cell, list markup aside. A second run changes nothing.
- `sync-issues.py` reads only the new table, titles issues `<PREFIX>-<#>-<Name>` and writes each
  `<li>` as a line of a numbered list. It stops on a bad prefix, two prefixes in one plan, a prefix
  another plan uses, a Not done column or no Prefix column, and names the converter for the last two.
  A dry run on each plan prints `update` lines with the new titles and no `create` line.
- In a conflict hunk, `resolve_rows` keys a row by the cell under the `#` column. A hunk holds only
  rows, so `syncbase.py` passes in the nearest table header above it: the last line of the text so
  far that starts with `|` and is followed by a separator row. With no such header, or no `#` cell
  in it, the hunk refuses.
- EXT-35's Not done text moved, unchanged, to a new entry at the end of the extraction DEVLOG
  before its cell was emptied and the fixtures were saved.

Extraction step 2's Done when has no `(a)`: it opens with a sentence and then `(b)`, so the
converter leaves that cell as it is. The name check in `tests/test_agent_reviewers.py` now allows
the extraction fixture, which copies the extraction plan's history.
Review found that the converter wrote a CRLF plan back with LF endings, and that `sync-issues.py`
silently dropped or garbled items on an unclosed `<li>`, text between items or a nested `<ol>`. The
converter now keeps each line's ending, and `sync-issues.py` stops on any list markup other than one
`<ol>` of closed `<li>` items.

## 2026-12-20: step 2, job id from the epic prefix (#389)

- `slugify` in `factory/lib/stages/shared.py` returns `<PREFIX>-<#>-<three words>` for a title that
  is wholly `<PREFIX>-<#>-<Name>`: three ASCII capitals, ASCII digits and optional lowercase letters
  as in `STEP_NUMBER`, then a hyphen. `job create` uses it for the id, so `PRW-23-One decision file
  per round` gives `<counter>-PRW-23-one-decision-file`. Any other title, `prw-23-...` included,
  keeps the four-word slug. A prefixed title with no name words gives `<PREFIX>-<#>`.
- Intake's branch is the same slug in lowercase, so the id and the branch can't drift apart.
- `cost_usd` also matches the `Job folder:` line of every id in the job's optional `former_ids`, and
  counts a transcript once even when it names several of them. Nothing writes `former_ids` yet.
- The reader audit found nothing to change: the counter scan, `resolve`, `all_jobs`, the `job` arg
  routing, `bin/dashboard` and the dashboard's listing, sort and number split all accept capitals.
  New tests drive a capitalised job from `job create` through `job next` by id and by issue number,
  an advance from intake, and a dashboard card and drawer.
- The factory skill and the Branches section of the conventions give both id shapes and `former_ids`.

## 2026-12-20: step 3, the job command takes a step name (#390)

- `resolve` in `factory/lib/store.py` takes a step name as well as an issue number or a job id, so
  every `job` command that takes `<job>` gains it. A step name fully matches
  `[A-Za-z]{3}-[0-9]+[A-Za-z]*` in ASCII and is normalised to `PRW-8f` before any `gh` call; any
  other non-number still goes to `load()` and stops with `no job <arg>`.
- The issue is found by one `gh issue list --state all --search` call, then a Python filter keeps
  only titles that start with `<NAME>-`, so `PRW-2` never matches `PRW-23-...`. The title in
  `job.json` is never read. No issue or several stop with the name and the issues found.
- An issue number with several jobs now stops and lists the job ids, where it used to take the
  first. `job create` takes a step name and then runs its usual checks, so a closed issue is refused.
- The fake `gh` honours `--state` and `--label` on `issue list`. New tests drive create, next,
  feedback and merge by step name in both cases, the prefix case, no match and two matches.
Review found that a non-ASCII digit such as `²` crashed `resolve` with a traceback, because it
passed `isdigit()` and then failed `int()`. `resolve` now takes only ASCII digits as an issue
number, so such an argument stops with `no job <arg>`.

## 2026-12-20: step 4, issues and old jobs get the new names (by hand)

Done in the owner's session, not by the factory.

- **Issues:** the dry run of `sync-issues.py` on the seven plans printed 128 `update` lines, no
  `create` line, no label removal and no close. The owner approved them and `--yes` applied them.
  The `--no-factory` lists were 3,7,8 for mutant-workflow, 4 for this plan and 18 for
  prose-workflow, each read from the plan's Needs the owner section. A second dry run prints
  `in sync: nothing to do` for every plan.
- **Old jobs:** `job queue` first moved job 127 to `merged`, so all 124 jobs were merged or
  rejected. `job summary` was saved, then 112 folders were renamed, with `id`, `title` and
  `worktree` set in `job.json` and the old id added to `former_ids`. The new id comes from the
  issue's title as it is now, so two jobs changed words as well: 006 is
  `006-EXT-2a-prices-and-escalate` and 045 is `045-BRN-5-the-builder-and`.
- **Kept:** 12 jobs whose issue has no epic marker keep their id: the smoke runs, job 007, and
  jobs 002 (#15) and 081 (#267), whose issues were never filed from a plan row.
- **Check:** `job summary` exits 0 and matches the saved output row for row, with the same total.
  The dashboard lists the 124 jobs with the new ids. `job next PRW-23` and `job next 373` name the
  same job, and so do `job next PFX-1` and `job next 384`.

This step's own issue, #387, still says `todo`. The next `sync-issues.py` run on this plan, after
this change is merged, updates and closes it.

## 2026-12-20: steps 5 and 6 planned, Summary and Tasks columns

The owner asked for two changes to the Steps table. Description becomes Tasks, because a task is
the smallest piece of work (epic → step → task). A new Summary column goes between Step and Tasks,
so a reader can tell what a step does without reading every task. The other columns stay as they
are. The owner wanted the examples clear enough that an agent sees how to write a row.

Reading the source found these facts:

- The seven plans hold 142 rows, 131 of them done.
- `sync-issues.py` finds the columns by name and compares each issue's whole body, so a new body
  edits every filed issue.
- `convert-table.py` converts only the old table with Not done. `next-number.py` and `resolve_rows`
  find the `#` column by name, so they need tests and no change.
- `.claude/agents/intake.md` and `.claude/agents/spec-writer.md` name the Description column.

The owner settled these:

- **Home:** this epic, reopened, since it owns the table's shape. The "epic is closed" decision now
  says so. A new epic was the alternative.
- **Old rows:** every row gets a Summary, done rows too, so the table is the same everywhere.
- **Length:** 15 to 30 words, one plain paragraph. The owner first said 30 to 50, then shortened it.
- **Enforcement:** `sync-issues.py` stops on an empty, short, long or list-holding Summary, and the
  issue body gets `## Summary` above `## Tasks`.
- **Issues:** retitling is not needed but every body changes, so step 6 is a by-hand sync like
  step 4.

Decided while writing the plan, not in the grill: the convert script grows a six-to-seven-column
conversion so a target project can convert too; the placeholder row in the conventions and both
skills becomes one filled example row; steps 5 and 6 are written in the old table, because
`sync-issues.py` rejects the new one until step 5 is merged; and step 5 drops the four-column clause
from intake and spec-writer, which this plan's Open listed.

No ADR: the columns are easy to change back.

## 2026-12-20: step 5, Summary and Tasks columns (#411)

Built step 5. The Steps table is now Prefix, #, Step, Summary, Tasks, Done when, Status in all seven
plans, the conventions and both planning skills, which show the filled example row from this plan's
Decisions.

- `sync-issues.py` reads only the seven-column table. The issue body has `## Summary` above
  `## Tasks`. It stops, naming the step, on an empty Summary, one outside 15 to 30 words, or one
  holding `<ol>`, `<li>` or `<br>`. A table with a Description column or no Summary column stops
  with a message that names the convert script.
- `convert-table.py` also converts the six-column table with Prefix, and takes the old table with
  Not done straight to seven columns. It refuses a six-column table whose rows carry a prefix other
  than its argument.
- The Steps tables were saved as they were under `tests/fixtures/plans-prefix/` before the
  conversion. A test converts each fixture and checks that only the empty Summary cell is new.
- Every row of every plan, 144 in all and done rows included, got a Summary written from its Tasks
  and Done when, as the owner allowed. No other cell of another row changed.
- Intake and spec-writer read Summary, Tasks and Done when as the scope, and the four-column clause
  and its Open bullet are gone.

Decided while building: the empty Summary cell is written `|  |`, like the old empty Not done cell,
so `sync-issues.py` stops on a plan that was converted but not filled in. A Summary avoids `<br>`
and the list tags even inside backticks, since the stop reads the whole cell.

## 2026-12-20: step 6, issues get the Summary and Tasks (by hand)

Done in the owner's session, not by the factory.

- **Issues:** the dry run of `sync-issues.py` on the seven plans printed 133 `update` lines, no
  `create` line, no label removal and no close. The owner approved them and `--yes` applied them.
  The `--no-factory` lists were 3,7,8 for mutant-workflow, 4,6 for this plan and 18 for
  prose-workflow, each read from the plan's Needs the owner section. A second dry run prints
  `in sync: nothing to do` for every plan.
- **Check:** one issue from each plan (#138, #237, #278, #347, #409, #371, #326) has
  `## Summary` above `## Tasks`, and so does #373, `PRW-23-One decision file per round`.
- **MUT-3:** the dry run warned that #343 is closed while the mutant-workflow plan said `todo`.
  The owner's PR #399 merged that step and its DEVLOG entry was written, but the Status cell was
  missed. This change marks it done.

Issue #409 still says `todo`. The next `sync-issues.py` run on this plan, after this change is
merged, updates and closes it, and updates #343 on the mutant-workflow plan. With step 6 done, every step of this epic is
merged or done by hand.
