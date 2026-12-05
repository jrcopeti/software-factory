# 5. One job at a time

Status: accepted, 2026-12-05

Factories usually run several jobs at once. Here `concurrency` is always 1, and `factory/bin/job` refuses
to run with any other value. An approved job keeps the slot until the owner merges it, so the next
job branches from a base that already has it. An epic's steps usually build on each other, and
parallel jobs on a stale base mean conflicts and reviews of code that is about to change; one owner
can only review one PR at a time anyway. The cost is speed.
