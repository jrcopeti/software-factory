# Lessons devlog

## 2026-12-29: the grill and the plan

- **Why:** the owner wants the factory to improve from its own jobs. A review by hand of jobs 119 to 179
  gave twelve lessons, eleven accepted. Six became steps IMP-11 to IMP-16 of the improvements plan. This
  epic makes that review a step the factory runs.
- **Where lessons live** took most of the grill. Three ways of keeping them in the owner's brain were
  weighed: a folder with one file per lesson, a folder per project, and one lessons note per project. The
  owner turned all three down, because each changes the brain and how it is sorted, none fixes delivery,
  and another project's brain is laid out differently. So the factory owns its lessons, in
  `factory/lessons.md`, and the brain stays a source. ADR 16 records it.
- **The brain's part** is what a job can't learn from its own project: the owner's rules, knowledge from
  outside the factory, and whatever should travel between projects. A general lesson is printed for the
  owner, and the factory never writes to the brain.
- **Other answers from the grill:** every entry reaches its roles and a limit keeps the file short; the
  file is tracked and changes by pull request; a script collects and an agent with no Bash judges; recheck
  stays as it is and its verdicts are evidence; a lesson binds like a rule of the profile; the step is off
  until the owner turns it on.
- **Changed while writing the rows:** the grill had intake and the spec-writer reading their lessons in the
  digest. The digest also holds brain text, which those roles and the security, ui and ux reviewers must
  not get, so the five read `factory/lessons.md` itself. The digest is then written only when the spec is
  accepted, not when the job is created.
- **Depends on** steps 9 to 11 of the brain plan, which add the digest.
- **The code review of the plan found nine problems in these rows, all fixed.** The five roles read the
  worktree's lessons file, which the job's own branch can change, so they read the main checkout's. The
  ignore line for `factory/lessons/` was only in this repo, so it is in the installer's list too. A run
  before the owner answered collected the same jobs again, so the state file has a `collected` list. The
  agent was held to rejected titles and limits it couldn't read, so the evidence file carries them. The
  first evidence file would have held every job ever finished, so `lessons.max_jobs` caps it. The parser
  and the two commands couldn't share a module under the layer order, so the commands are in a second one.
  A bad lessons file stopped every job in flight, so a new round only warns. A branch name could already
  exist on origin, so `settle` takes the next number. And one done-when grep could print a sixth file.

## 2026-12-30: LSN-3 also shows which recheck items the owner took

- **Why.** Recheck now asks what would block shipping and recommends feedback or a follow-up job. Nothing showed
  whether the owner acted on an item, so nothing showed whether its bar was right.
- **What.** `add-step` and `plan-epic` give a step taken from a recheck item a last task, `**source**: from recheck of
  job <job-id>: <the item's title>`. It is not in the Summary, which is limited to 30 words. LSN-3's evidence names the steps
  that carry it for each job. The feedback files were already in it.
- **How to read it.** Many recommended items never taken means the bar is too low. Steps and feedback on things
  recheck skipped mean it is too high.
- **Two report shapes.** LSN-3 reads the `###` items under `## Follow up`, and the numbered lines under
  `## FOLLOW-UP` of a report from before IMP-3a. A step cites an item by its title, because a later recheck rewrites
  the report and its numbers.
- **Markers apart from the jobs.** With auto-merge on, a job is merged, rechecked and collected in one run, and the
  owner files a step from it only later. So LSN-3 lists every marked step on each run, covered jobs included.
- **Known gap.** A new round rewrites `recheck.md`, so the report that recommended a feedback is gone by the time the
  job ends. Keeping each report is left for LSN-3's spec.
- **The issue.** LSN-3's issue was filed before this change, so `sync-issues.py` updates it after the merge.
