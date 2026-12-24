DECISION: NEEDS-INFO
RISK: medium
SURFACES: security
RESCOPED: no
TYPE: feat

## Summary
- Read the issue, step 3 of `docs/improvements/PLAN.md`, its Decisions and its Needs the owner list.
- The step fits the project and is sized as one PR, so it is ready to accept on its own terms.
- One precondition is not met: the plan says the owner adds a `recheck` block to `factory/config.json` before this step is queued, and that block is not on `main` yet.
- Without it the build has to stop with `STATUS: BLOCKED` (task 9), so the job is paused until the block is added.

## Scope
Not accepted yet. Once the precondition is met, the scope is step 3 exactly as written in the plan:
the `recheck` agent, the fourth approve step in the factory skill, the run summary line, the
preflight checks, the template block, the docs rows and the tests. Nothing is left out.

## Why
Under Needs the owner, `docs/improvements/PLAN.md` says "IMP-3, before it is queued: the owner adds
`"recheck": {"enabled": false, "model": "opus"}` to `factory/config.json` right after `pr_body`".
`factory/config.json` on `main` (and on `origin/main` as last fetched, commit 8c6b6ac) goes straight
from `pr_body` to `routing` with no `recheck` block. The file is on `protected_paths`, so the builder
can't add it, and `tests/test_config_readme.py` needs the same keys in the same order in both config
files. So the gate can't pass until the block is there. Running the job now would pay for a spec and
a build that ends in a blocked build.

## Questions
1. Please add `"recheck": {"enabled": false, "model": "opus"}` to `factory/config.json` right after `pr_body`, push it to `main`, then reply here, and the job will go ahead. Or, if you want this step built some other way, say how.
