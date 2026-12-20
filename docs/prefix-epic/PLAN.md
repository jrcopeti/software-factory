# Prefix epic: every step has a short name

**Goal:** give every step a short name, such as `PRW-23`, that the plan, the issue, the job and
`/factory run` all share. The name starts with a prefix that stands for the epic.

**Done when:** steps 1 to 6 are merged or done by hand, every `docs/*/PLAN.md` has the
seven-column Steps table with a Summary in every row, `sync-issues.py` prints
`in sync: nothing to do` for each of them, and `/factory run PFX-1` names the same job as
`/factory run` with that step's issue number.

## Decisions

- **The epic owns the Steps table's shape.** It closed after four steps and was reopened for
  steps 5 and 6, which change the table again. It is still not a home for other improvements.
- **An epic has a prefix.** Three capital letters, picked when the epic is planned and never changed:
  EXT (extraction), PRW (prose-workflow), BRN (brain), JOB (job-refactor), MUT (mutant-workflow),
  TST (tests-refactor), PFX (prefix-epic). No two plans share a prefix.
- **The prefix is a column.** The Steps table is Prefix, #, Step, Description, Done when, Status, in
  that order. Every row of one plan carries the same prefix. The `#` cell keeps its shape (`8`, `8f`).
- **Summary and Tasks (PFX-5).** The Description column is renamed Tasks, and a Summary column
  goes between Step and Tasks. The table becomes Prefix, #, Step, Summary, Tasks, Done when,
  Status, and the other columns keep their content.
- **A task is the smallest piece of work:** epic → step → task. Each `<li>` of the Tasks cell is
  one task, written `**name**: imperative text` as before.
- **A Summary is 15 to 30 words.** One plain paragraph that tells a reader who hasn't read the
  Tasks what the step changes and why. It has no `<ol>`, `<li>`, `<br>` or `**`. Words are counted
  by splitting on whitespace, so a code span counts as one word per space-separated part.
- **One filled example row.** The conventions and both planning skills show this row in place of
  the placeholder one, so an agent sees a real Summary and real tasks:

  ```markdown
  | Prefix | # | Step | Summary | Tasks | Done when | Status |
  |---|---|---|---|---|---|---|
  | ABC | 4 | Retry a failed upload | Uploads that fail on a network error now retry three times with a growing wait, so a short outage no longer loses a user's file. | <ol><li>**retry**: in `upload.py`, retry a failed upload three times, waiting 1, 2 and 4 seconds</li><li>**tests**: a test where the first two tries fail and the third succeeds</li></ol> | <ol><li>`bash checks.sh` passes</li><li>the retry test passes</li></ol> | todo |
  ```

- **Every row gets a Summary, done rows too.** The convert script adds an empty Summary column and
  renames Description, changing no other cell. The builder of step 5 then writes a Summary for
  every row from its Tasks and Done when. `sync-issues.py` requires a Summary in every row.
- **The issue body shows the Summary.** It has `## Summary` above `## Tasks`, then Done when and
  Status. The marker line does not change.
- **These rows start in the old table.** Steps 5 and 6 are written in the six-column table,
  because `sync-issues.py` rejects the seven-column one until step 5 is merged. Step 5 converts this
  plan with the others.
- **A step is named `<PREFIX>-<#>`,** as in `PRW-23`. New text in docs, agents and skills uses that
  name. Old DEVLOG entries are not rewritten.
- **An issue is titled `<PREFIX>-<#>-<Name>`,** as in `PRW-23-One decision file per round`: hyphens,
  no spaces around them.
- **A job id is `<counter>-<PREFIX>-<#>-<three words of the name>`,** as in
  `124-PRW-23-one-decision-file`, with the prefix in capitals. The branch stays lowercase
  (`refactor/issue-373-prw-23-one-decision-file`), as Conventional Branch asks. An issue whose
  title has no prefix keeps today's id: the counter and the first four words.
- **Lists in a cell are `<ol><li>`.** Description and Done when hold one `<ol>` with one `<li>` per
  item, and GitHub numbers them 1, 2, 3. The `(a)`, `(b)` letters and the `<br>` between them go.
  An old cell that opens with a sentence keeps it in front of the list. The issue body carries the
  same items as a Markdown numbered list.
- **No Not done column.** A builder that leaves part of a step undone says so in `build.md` and in
  the PR description, where it already proposes the follow-up. The one filled cell (EXT-35) moves
  to a new dated entry in the extraction DEVLOG.
- **Done rows are converted by a script, not rewritten.** The script adds the prefix, drops the Not
  done column and turns a lettered cell into a list. It changes no wording, and a test proves it.
  The script ships with the planning skill, so a target project can convert its own plans.
- **One table shape.** `sync-issues.py` reads only the new table. For the six-column table with
  Not done, and for the older four-column one, it stops and names the convert script.
- **The issue marker does not change.** `sync-issues.py` still finds an issue by the first line of
  its body, so a retitle edits the existing issue and creates none.
- **`/factory run` takes a step name.** `job` resolves `PRW-23` or `prw-23` wherever it takes an
  issue number or a job id. It stops with a message when no issue, or more than one, matches.
- **This plan starts in the old table.** `sync-issues.py` rejects the new one until step 1 is
  merged, and step 1 converts this file with the other six.
- **Old jobs are renamed by hand, not by the factory.** The folder, and `id`, `title` and
  `worktree` in `job.json`, get the new shape. Merged branches, PRs and the text inside old reports
  stay as they are.
- **A renamed job keeps its old id in `former_ids`.** A job's cost is found by its folder name in
  the session transcripts, which still name the old folder. Without the list a rename would zero
  the cost.
- **A step name is resolved through its issue,** never through the title saved in `job.json`, which
  is the title the issue had when the job was made.

## Steps

| Prefix | # | Step | Summary | Tasks | Done when | Status |
|---|---|---|---|---|---|---|
| PFX | 1 | Plan table with an epic prefix | Adds the epic prefix column, turns lettered cells into numbered lists and drops Not done, so every step gets a short shared name like PRW-23. | <ol><li>**conventions**: in `factory/conventions.md`, change the Steps table to the columns Prefix, #, Step, Description, Done when, Status. Say that Prefix is three capital letters, the same in every row of a plan and different in every plan; that Description and Done when each hold one `<ol>` with one `<li>` per item; and that a step is named `<PREFIX>-<#>`. Remove the Not done rule and the line about the older four-column table. Say that a builder reports an undone part in `build.md` and the PR description</li><li>**sync-issues**: `.claude/skills/plan-epic/scripts/sync-issues.py` reads only the new table. It titles an issue `<PREFIX>-<#>-<Name>`, writes each `<li>` of a cell as one line of a Markdown numbered list in the body, with any text before the `<ol>` as a paragraph above it, and writes no Not done section. In a cell with no `<ol>` it still turns each `<br>` outside backticks into a new line. Its `update` line prints the new title. It keeps the marker line as it is. It stops with a message when a Prefix cell is not three capital letters, when two rows of the plan have different prefixes, when another `docs/*/PLAN.md` has the same prefix, or when the table has a Not done column or no Prefix column; the last message names the convert script</li><li>**convert script**: new `.claude/skills/plan-epic/scripts/convert-table.py <PLAN.md> <PREFIX>`, listed in `manifest.json`. It rewrites the Steps table in place: adds the Prefix column, drops Not done, and turns the lettered items of a cell into one `<ol>`, keeping any sentence before the first item in front of it. An item starts at a `<br>` that is outside backticks and is followed by the next letter, so this row's own code spans stay whole. It leaves a cell with no lettered items as it is, refuses a plan whose Not done column has a filled cell, and changes nothing on a plan that already has the new table</li><li>**plans**: move the Not done cell of step 35 in `docs/extraction/PLAN.md` to a new dated entry in `docs/extraction/DEVLOG.md`, then run the script on all seven plans with the prefixes in this plan's Decisions</li><li>**skills and builder**: `.claude/skills/plan-epic/SKILL.md` and `.claude/skills/add-step/SKILL.md` show the new table and row. plan-epic asks the owner for the prefix in its grill; add-step copies the prefix of the plan's rows. `.claude/agents/builder.md` drops the Not done instruction and says where an undone part is reported</li><li>**plan conflicts**: `resolve_rows` in `factory/lib/conflicts.py` keys a Steps-table row by its `#` cell, found by the header, not by the first cell, so `job sync-base` still merges two jobs' rows in one plan and still accepts a new row</li><li>**glossary and changelog**: the Step entry of `GLOSSARY.md` lists the new parts of a row. `CHANGELOG.md` says that a target project converts each plan with the script after it updates</li><li>**tests**: update `tests/test_skill_plan_epic.py` and `tests/test_skill_add_step.py` to the new table, with one test for each stop in (b), one that `next-number.py` reads the new table, and the `sync-base` tests of (f) with two changed rows and with a new row. Save the Steps table of each of the seven plans, as it is before (d) converts it, under `tests/fixtures/plans/`; the extraction one is saved after its step 35 cell is emptied. One test runs the script on each fixture and compares every cell's text, list markers aside, with the fixture; another checks this plan's step 1 row keeps its code spans</li></ol> | <ol><li>`bash factory/checks.sh` passes</li><li>`grep -l "\| Not done \|" docs/*/PLAN.md` prints nothing, and `grep -il "not done" factory/conventions.md .claude/skills/*/SKILL.md .claude/agents/builder.md` prints nothing</li><li>`sync-issues.py docs/prose-workflow/PLAN.md` prints `update` lines whose titles start with `PRW-`, and no `create` line for a step that has an issue</li><li>running `convert-table.py` again on any plan changes no file</li><li>on GitHub, a converted row of `docs/prose-workflow/PLAN.md` shows numbered lists in Description and Done when</li><li>in a test repo, `job sync-base` merges two branches that each mark a different row of one converted plan done</li></ol> | done 2026-12-20 (#388) |
| PFX | 2 | Job id from the epic prefix | A job id and branch built from an issue titled with a step name carry that name, and a renamed job keeps its cost through former ids. | <ol><li>**slug**: when an issue title starts with `<PREFIX>-<#>-`, `job create` builds the id as the counter, the prefix in capitals, the step number, and the first three words of the name in lowercase: `124-PRW-23-one-decision-file`. Any other title keeps today's id</li><li>**branch**: intake's branch is `<type>/issue-<n>-` and the same slug in lowercase</li><li>**readers**: every place in `factory/lib/`, `factory/bin/` and `factory/dashboard.html` that matches or sorts a job id accepts capitals</li><li>**cost**: `factory/lib/cost.py` also counts the transcripts that name a folder for any id in the job's `former_ids` list in `job.json`, so a renamed job keeps its cost. A job without the list works as today</li><li>**docs**: `.claude/skills/factory/SKILL.md` and the Branches section of `factory/conventions.md` give the two shapes of a job id</li><li>**tests**: a title with a prefix gives the new id and a lowercase branch; a title without one gives the old id; a job with the new id goes from `job create` to `job next` and shows on the dashboard; a job renamed with its old id in `former_ids` reports the same cost as before the rename</li></ol> | <ol><li>`bash factory/checks.sh` passes</li><li>in a test repo, `job create` on an issue titled `PRW-23-One decision file per round` prints an id that ends in `-PRW-23-one-decision-file`</li><li>that job's branch, after intake accepts it, ends in `-prw-23-one-decision-file`</li><li>`job create` on an issue titled `Smoke run (a): build only` prints an id that ends in `-smoke-run-a-build`</li><li>the test of a renamed job's cost passes</li></ol> | done 2026-12-20 (#389) |
| PFX | 3 | The job command takes a step name | The `job` command accepts a step name such as PRW-23 wherever it takes an issue number or job id, and resolves it through the issue. | <ol><li>**resolve**: wherever `factory/bin/job` takes an issue number or a job id, it also takes `<PREFIX>-<#>` in either case. It looks up the one issue whose title starts with that name and a hyphen, so `PRW-2` never matches `PRW-23`, and then goes on as if it had been given that issue's number. It never reads the title saved in `job.json`, so a job made before its issue was retitled is found too. `job create` takes only an open issue</li><li>**stops**: it stops with a message that lists what it found when no issue or job matches, or more than one does</li><li>**skill**: `.claude/skills/factory/SKILL.md` says that `/factory run`, feedback and reject take an issue number or a step name</li><li>**tests**: `create`, `next`, `feedback` and `merge` by step name in both cases, the prefix case of (a), no match, and two matches</li></ol> | <ol><li>`bash factory/checks.sh` passes</li><li>in a test repo where issue 373 is titled `PRW-23-One decision file per round`, `job create prw-23` prints a job id, and `job next 373` then names that job</li><li>`job next PRW-23` prints the same line as `job next` with that job's id, also for a job whose `job.json` title is `23 One decision file per round`</li><li>`job create PRW-99` exits non-zero and names `PRW-99`</li></ol> | done 2026-12-20 (#390) |
| PFX | 4 | Issues and old jobs get the new names | The owner retitles every issue to the new step names with `sync-issues.py`, and renames the old job folders while keeping their costs. | <ol><li>**issues**: for each of the seven plans, run `sync-issues.py` as a dry run with that plan's `--no-factory` list, show it to the owner, and run it with `--yes` on approval. A `create` line is shown to the owner on its own first: it means a step that never had an issue</li><li>**old jobs**: for each folder in `factory/jobs/` whose issue carries an epic marker, rename the folder to the new id and set `id`, `title` and `worktree` in its `job.json` to match, and add the old id to its `former_ids` list. Save the output of `factory/bin/job summary` before the first rename. A job that is not merged or rejected is left until it is. A job whose issue has no marker keeps its id</li><li>**check**: run `factory/bin/job summary` and open the dashboard</li></ol> | <ol><li>a second dry run of `sync-issues.py` prints `in sync: nothing to do` for each plan</li><li>`gh issue list --state all --search "PRW- in:title"` shows `PRW-23-One decision file per round`</li><li>`factory/bin/job summary` exits 0, lists every renamed job under its new id, and shows the same cost for each job and the same total as the output saved before the renames</li><li>the dashboard shows the old jobs with their new ids</li></ol> | done 2026-12-20 (by hand) |
| PFX | 5 | Summary and Tasks columns | Adds a Summary column and renames Description to Tasks in every plan, so a reader can tell what a step does without reading each task. | <ol><li>**conventions**: in `factory/conventions.md`, change the Steps table to the columns Prefix, #, Step, Summary, Tasks, Done when, Status, and replace the placeholder row with the filled example row in this plan's Decisions. Say that Summary is one plain paragraph of 15 to 30 words that tells a reader what the step changes and why, with no `<ol>`, `<li>`, `<br>` or `**`; that Tasks holds one `<ol>` with one `<li>` per task, each `**name**: imperative text`; and that a task is the smallest piece of work: epic → step → task</li><li>**sync-issues**: `.claude/skills/plan-epic/scripts/sync-issues.py` reads only the seven-column table. The issue body has `## Summary` with the cell's text, then `## Tasks` with the numbered list, then Done when and Status. It stops with a message that names the step when a Summary cell is empty, has fewer than 15 or more than 30 words split on whitespace, or holds `<ol>`, `<li>` or `<br>`. It stops on a table with a Description column or no Summary column, and that message names the convert script. Its docstring gives the new columns</li><li>**convert script**: `.claude/skills/plan-epic/scripts/convert-table.py` also converts the six-column table with Prefix: it renames Description to Tasks and puts an empty Summary column after Step, changing no other cell. The old table with Not done goes straight to the seven-column one. It stops when its `<PREFIX>` argument differs from the rows' prefix, and changes nothing on a plan that already has the seven-column table</li><li>**plans**: save the Steps table of each of the seven plans, as it is now, under `tests/fixtures/plans-prefix/`. Run the script on all seven plans, then write a Summary for every row from its Tasks and Done when. Change no other cell. This issue is the owner's instruction to fill the Summary cell of every other step's row, an exception to the builder's rule that it never touches another step's row; the spec says so, so the reviewers apply it too</li><li>**skills and agents**: `.claude/skills/plan-epic/SKILL.md` and `.claude/skills/add-step/SKILL.md` show the seven-column table with the filled example row, give the Summary's word range, and name Summary and Tasks wherever they name the Description column today, as in add-step's step that adds the row. `.claude/agents/intake.md` and `.claude/agents/spec-writer.md` read the Summary, Tasks and Done when as the scope, and drop the four-column clause from this plan's Open</li><li>**glossary and changelog**: `GLOSSARY.md` gets a Task entry (one item of a step's Tasks, the smallest piece of work: epic → step → task), and its Step entry lists a summary and tasks in place of a description and no longer avoids the word task. `CHANGELOG.md` says that a target project runs the convert script on each plan and writes a Summary for each row before `sync-issues.py` accepts it</li><li>**tests**: update `tests/test_skill_plan_epic.py` and `tests/test_skill_add_step.py` to the new table: a body with `## Summary` above `## Tasks`; one test for each stop in (b), with Summaries of 14, 15, 30 and 31 words; one that runs the script on each fixture of (d) and checks that every Tasks and Done when cell equals the Description and Done when cell before; one that a second run changes nothing; one that `next-number.py` reads the new table; and the plans in `tests/test_cmd_sync_base.py` move to the seven-column table, with a test of two changed rows of one plan. Any other file outside `factory/jobs/`, the DEVLOGs, `CHANGELOG.md`'s old entries and `tests/fixtures/plans/` that still shows the old header or names the Description column changes too</li></ol> | <ol><li>`bash factory/checks.sh` passes</li><li>`grep -lF "\| Description \|" docs/*/PLAN.md factory/conventions.md .claude/skills/*/SKILL.md` prints nothing and exits 1, and so does `grep -rlF -e "Description column" -e "Step, Description" factory/conventions.md GLOSSARY.md .claude tests/test_cmd_sync_base.py`</li><li>a dry run of `sync-issues.py` stops on none of the seven plans, and on `docs/prose-workflow/PLAN.md` prints `update` lines and no `create` line</li><li>running `convert-table.py` again on any plan changes no file</li><li>on GitHub, a converted row of `docs/prose-workflow/PLAN.md` shows the Summary as one paragraph and Tasks as a numbered list</li><li>in a test repo, a plan with a 31-word Summary makes `sync-issues.py` exit non-zero and name that step</li></ol> | done 2026-12-20 (#411) |
| PFX | 6 | Issues get the Summary and Tasks | The owner syncs every plan's issues by hand, so each issue body shows the step's Summary above its Tasks. | <ol><li>**issues**: for each of the seven plans, run `sync-issues.py` as a dry run with the `--no-factory` list from that plan's Needs the owner section, show it to the owner, and run it with `--yes` on approval. A `create` line is shown to the owner on its own first: it means a step that never had an issue</li><li>**check**: open one issue from each plan on GitHub and check that `## Summary` sits above `## Tasks`</li></ol> | <ol><li>a second dry run of `sync-issues.py` prints `in sync: nothing to do` for each plan</li><li>`gh issue view` on the issue of PRW-23 shows a `## Summary` section and a `## Tasks` section</li></ol> | done 2026-12-20 (by hand) |

## Needs the owner

- **Steps 1, 2 and 3** change files on `escalate_paths`, so each job stops at `needs-human` for
  the owner's decision.
- **Step 1** rewrites the Steps table of every plan. Run it with no other job in flight, and after
  every open PR that marks a step done has merged, or those PRs conflict on the plan.
- **Steps 1, 2 and 3 run one at a time, in order.** Steps 2 and 3 change the same files.
- **Step 3** resolves a step name only for an issue with the new title. Until step 4 retitles the
  issues, use the issue number.
- **Step 4** is done by hand in the owner's session, not by the factory: its issue never gets the
  queue label. It starts after steps 1 to 3 are merged, and the owner approves each dry run.
- **Step 5** changes files on `escalate_paths`, so its job stops at `needs-human`. It rewrites the
  Steps table of every plan: run it with no other job in flight, and after every open PR that marks
  a step done has merged (today #406, MUT-5c), or those PRs conflict on the plan. Its builder
  writes the Summary of every row in every plan: the owner allows this one exception to the rule in
  `.claude/agents/builder.md` that a builder never touches another step's row. No other cell of
  another row changes.
- **Step 6** is done by hand in the owner's session, like step 4: its issue never gets the queue
  label. It starts after step 5 is merged. Until then, any `sync-issues.py` run on a converted plan
  rewrites every issue body of that plan, which is step 6's work.

## Docs to update

| Step | Doc | Change |
|---|---|---|
| 1 | `GLOSSARY.md` | The Step entry lists a prefix, a name, a description, a Done when and a Status. |
| 1 | `CHANGELOG.md` | The new table, the new issue title, and the convert script for a target project's plans. |
| 2 | `CHANGELOG.md` | The new job id for an issue whose title has an epic prefix. |
| 3 | `CHANGELOG.md` | `job` and `/factory run` take a step name. |
| 5 | `GLOSSARY.md` | A new Task entry; the Step entry lists a summary and tasks. |
| 5 | `CHANGELOG.md` | The Summary and Tasks columns, the new issue body, and converting a target project's plans. |

Each step's spec puts its rows in `## Files`. `GLOSSARY.md` is on `prose_paths`, so steps 1 and 5
also get a Docs brief heading for it and the prose-writer writes it.

## Open

- **Lettered lists:** `<ol type="a">` would keep the letters. It is left out until someone checks
  that GitHub keeps the attribute in a table cell and in an issue body.
- **Cross-references in old plans:** done rows and Decisions still say "step 23". They are not
  rewritten. Whether a later step converts them is not decided.
- **The brain's plan guideline** describes the old table, and after step 5 lacks the Summary. It is the owner's to update, through the
  brain's inbox.
- **`convert-table.py` and four-column plans:** the script converts only the six-column table and
  stops on a four-column one. A target project that still has a plan from before EXT-25 has no
  scripted way to convert it. Whether any such project exists is not known.
- **`job create` and non-ASCII digits** (left by PFX-3, #390): `resolve` takes only ASCII digits,
  but `factory/bin/job` sends `create` on a bare `isdigit()`. `job create ²` stops with a traceback,
  and `٣` passes the raw string to `gh`. No job folder is made either way. The fix is `isascii()`
  on that line and one test.
