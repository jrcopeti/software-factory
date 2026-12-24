DECISION: REJECT
RISK: low
SURFACES: none
RESCOPED: no
TYPE: chore

## Summary
- Step 18 of the prose-workflow epic is a task for the owner, not something to build: file three smoke issues one after another, run them, send feedback, and log the results.
- One factory job can't do that. It would have to file and run three other jobs, wait for merges, and send the owner's `[prose]` feedback.
- The plan says this step is filed with `--no-factory`, so it should never have been queued.
- Two prerequisites are still open: `smoke/` isn't in `prose_paths` yet, and step 17a is still `todo`.

## Scope
Nothing will be built. The owner runs step 18 by hand, as the plan describes:
1. Add a `smoke/` entry to `prose_paths` in `factory/config.json`.
2. File issue (a) with the queue label: build only, `smoke/reports.py` and `smoke/test_reports.py`, no prose. Merge it.
3. File issue (b): one more function, its test and `smoke/README.md`. Merge it.
4. File issue (c), like (b). Once it is approved, keep it unmerged with auto-merge off, and send feedback with only `[prose]` items about `smoke/README.md`.
5. Add the DEVLOG entry from each run's `events.jsonl`.

Each of those three issues is a normal factory job that intake can accept.

## Why
In `docs/prose-workflow/PLAN.md`, "Needs the owner" says step 18 means the owner files and runs the three smoke issues one after another, keeps run (c) unmerged, sends its `[prose]` feedback, and files the step itself "with `--no-factory`". Each part of the step depends on factory runs that happen after the one before has merged, plus feedback only the owner can send (`job feedback`). A single pull request can't produce that. A job that tried would just be the factory directing itself. Also, `factory/config.json` has no `smoke/` entry in `prose_paths` yet, and the plan makes that a precondition for step 18.
