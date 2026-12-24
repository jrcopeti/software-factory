VERDICT: CHANGES

## Summary
- Reviewed 7084f258d940fff3dcca8519da600cd86ceb5bba
- Static pass: the completeness test proves "a removed name is reported" only for agents and for `job archive`. Nothing proves it for skills or job-folder files. Ran 10 mutants, 4 survived (2 are findings, 2 are notes).
- A PASS covers only the mutants listed below.

## Findings
1. [build] [SURVIVED] The skills check can be switched off unnoticed. Mutant: tests/test_repo_agents_doc.py:`"skills": [s for s in skills() if s not in named]`, condition → `if s not in named and False`. Input: a docs/agents.md with one skill folder (e.g. `factory`) left out. Wrong output it allows: the page ships without that skill and the test stays green.
   Assert: a page that lacks one skill's span reports `{"skills": [that skill]}`, like the agent case.
2. [build] [SURVIVED] The job-folder-file check can be switched off unnoticed. Mutant: tests/test_repo_agents_doc.py:`"job files": [f for f in job_files() if f not in named]`, condition → `if f not in named and False`. Input: a page that lacks one job-folder file such as `spec.md`. Wrong output it allows: the page ships without that file and the test stays green.
   Assert: a page that lacks one job-folder file's span reports `{"job files": [that file]}`.

## Mutants
- tests/test_repo_agents_doc.py `named = set(spans)` → `set(spans[1:])`. Tests: unittest tests.test_repo_agents_doc tests.test_config_literals. killed
- `if a not in named]` → `... and False]`. Same tests. killed
- `if s not in named]` → `... and False]`. Same tests. survived
- `if f not in named]` → `... and False]`. Same tests. survived
- `s.startswith(f"job {c} ")` → `f"job {c}"`. Same tests. killed
- `m[2].strip()` → `m[2]`. Same tests. survived
- skills(): `if p.is_dir()` removed. Same tests. survived
- subcommands(): `m[1]` → `m[0]`. Same tests. killed
- job_files(): `.split()[0]` removed. Same tests. killed
- tests/test_config_literals.py: `"docs/agents.md"` removed from GLOBS. Same tests. killed

## Judged claims
None.

## Notes
- `.strip()` of span text has no test with a padded span (rating 3).
- `skills()` has no test that a loose file in `.claude/skills/` is ignored (rating 2).
- `tests/config_literals.allow` entry for `factory` has no test of its own, but the scan test fails without it (checked by the gate).

## Where I ran
- Worktree: .worktrees/171-PBP-3-agents-and-skills-mutant
- Ran: python3 -m unittest tests.test_repo_agents_doc tests.test_config_literals → 15 tests OK (clean run)
- Ran: the same command with each of the 10 mutants above, one at a time, tree restored after each → 6 killed, 4 survived
