# 5. One job at a time by default

Status: accepted, 2026-12-05

amended_by: PLAN step 4b, issue #22, 2026-12-05. The first version said `concurrency` is always 1 and
`job` refuses any other value. This version replaces that: it is a setting from 1 to 3, default 1.

`concurrency` in `factory/config.json` is 1, 2 or 3, and 1 is the default. Only the owner changes it,
because `factory/config.json` is protected; `factory/bin/job` and `preflight` refuse any other value.

At 1, one job runs at a time. An approved job keeps its slot until the owner merges it, so the next job
branches from a base that already has it. An epic's steps usually build on each other, and parallel jobs
on a stale base mean conflicts and reviews of code that is about to change; one owner can only review
one PR at a time anyway. The cost is speed.

At 2 or 3, that many jobs hold slots at once, and each pays for it in conflicts. So when another PR
merges, `job` finds every job that has not merged and whose branch lacks the new base commits (stale).
Before such a job reaches `approved`, or while it waits there, `job` rebases it onto the new base,
force-pushes it with a lease to its own branch only, and sends it back through the gate. A rebase
conflict goes to the owner as `needs-human`. At 1 none of this runs. The owner still merges every PR.
