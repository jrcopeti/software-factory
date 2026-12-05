# 5. One job at a time by default

Status: accepted, 2026-12-05

amended_by: PLAN step 4b, issue #22, 2026-12-05. The first version said `concurrency` is always 1 and
`job` refuses any other value. This version replaces that: it is a setting, a positive whole number with no upper limit, default 1.

`concurrency` in `factory/config.json` is a positive whole number, and 1 is the default. Only the owner changes it,
because `factory/config.json` is protected; `factory/bin/job` and `preflight` refuse any other value.

At 1, one job runs at a time. An approved job keeps its slot until the owner merges it, so the next job
branches from a base that already has it. An epic's steps usually build on each other, and parallel jobs
on a stale base mean conflicts and reviews of code that is about to change; one owner can only review
one PR at a time anyway. The cost is speed.

Above 1, that many jobs hold slots at once, and parallel runs cost conflicts. `job` does not check for
them. Step 4c syncs the branch with `main` when it merges: a merge commit, the gate again, and a conflict
goes to `needs-human`. Until 4c lands, the owner merges by hand and handles a branch that is behind.
