# 17. Jobs don't write shared records; a close-out does

Status: accepted, 2026-12-29

Every job that built an epic step marked its row `done` in the epic's `PLAN.md`, appended an entry to
the epic's `DEVLOG.md` and, in this repo, added a line to `CHANGELOG.md`, all inside its own pull
request. Jobs run in parallel, and each of them wrote at the same place: the end of the devlog, the
end of a changelog section, a row next to another job's row. So two jobs whose code had nothing in
common still conflicted as soon as one of them merged.

A script in `job sync-base` resolved those conflicts, and it did that well. What it could not do is
stay small. Each resolved conflict left a merge commit on the branch that no reviewer had seen, and
every later rule about that commit became a step of its own: when its gate fails, when its push
fails, whether a merge may follow it, whether feedback may. Four steps of the improvements plan are
about that one command.

**A job's pull request holds only its work.** The builder writes what it would have recorded to
`bookkeeping.md` in the job folder, which is local like the rest of the job's files. No job edits an
epic's `PLAN.md` or `DEVLOG.md`, or the changelog.

**One close-out records merged work.** `job close-out` finds the merged jobs that aren't recorded
yet, sets each plan row to `done` with the merge date and the pull request, appends each devlog
entry and adds each changelog line, starting from a fresh base. It opens one pull request, which the
owner merges, or it writes into the branch of a plan change that is being made anyway. It is not a
job: nothing is built or reviewed, because each job's reviewer already read the text and the script
copies it.

The plan stays the source for its issues. `sync-issues.py` still goes from the plan to the issues
and never the other way. What changed is who writes the word `done`, and when.

We considered three other ways. Git's own union merge would keep both sides of an append with two
lines of configuration, but GitHub ignores it when it merges a pull request, and it would duplicate
rows in the plan's table. One small file per job for each record, joined by a script at release, is
what many projects do for a changelog; it adds three kinds of tracked file and a folder to read in
place of a table, and the owner turned it down. Letting the factory commit the records to the base
at merge time would keep the plan exact, and would break the rule that the factory never pushes to
the base.

The costs are these. A plan row says `todo` from the moment a job's pull request merges until the
close-out's does, so an agent or a person who reads the row in between is told less than is true.
`job close-out` with no option lists exactly those jobs. The text waits on one machine, so a job
folder deleted before the close-out loses its devlog entry and changelog line, though the row can
still be rebuilt from GitHub. And the owner merges one more pull request per batch.
