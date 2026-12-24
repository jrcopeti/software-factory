VERDICT: PASS

## Summary
- A terminal move now removes `.worktrees/<job-id>-mutant` and `-adversarial` by exact path. It runs `git worktree remove --force` and `git worktree prune` with `check=False`, then unlinks or rmtrees whatever is left, and catches `OSError`.
- The paths are fixed: no glob, prefix match or listing. The job id comes from `slugify`, which emits only `[a-z0-9-]` plus a three-letter prefix, so issue text can't steer the delete outside `.worktrees/`.
- The git calls use argument lists with no shell. There is no new merge, push or branch path, no new dependency and no secret or personal data in the diff.
- The briefs' new `rm -rf` lines target the brief's own fixed scratch path, run from `<main checkout>`, and don't change any agent's tool list.

## Findings
None.

## Notes
- `factory/lib/stages/machine.py` `remove_scratch`: when the scratch path is a symlink, `git worktree remove --force <symlink>` runs before the unlink, and git may resolve the link to the worktree it points at and remove that one. The spec asks for exactly this order ("exists (or is a symlink)"), and only a local agent could plant such a link, so this doesn't block. A later hardening could skip the git remove for a symlink and only unlink it, letting `prune` clear any stale entry.
- `job["id"]` is read from `job.json` and not checked against its folder name (`factory/lib/store.py` `load`). A hand-edited id like `../../x` would point the rmtree at `<REPO>/../x-mutant`. This was here before the change: the existing main-worktree removal already trusts `job["worktree"]` from the same file, and only paths ending in `-mutant`/`-adversarial` can be hit. A later check could require the id to match its folder name.
- `REPO` is `Path(__file__).resolve().parents[2]`, so when `job advance` runs from a job worktree's own copy of `factory/lib`, the scratch path resolves under that worktree rather than the main checkout. The worst case is a scratch folder that doesn't get removed, never a wrong delete.
