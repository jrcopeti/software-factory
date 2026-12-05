# 4. Only the owner merges

Status: accepted, 2026-12-05

A common factory design merges a pull request when its approver says APPROVE. Here the approver only
recommends: APPROVE marks the PR ready and labels the issue `factory:approved`, and the owner merges
on GitHub. No script in the core runs `gh pr merge` or pushes to the base branch, and the approver's
prompt forbids both. A factory that merges its own work is a dark factory: every gap in how the
intent was written ships unreviewed. The cost is the owner's time on every PR, which the pr-tour on
large approved PRs keeps short.
