VERDICT: PASS

## Summary
- Preflight now runs `git fetch origin <base>` and a `rev-list` comparison in the repo, using the renamed `run_git` helper. The helper passes an argument list (no shell), sets `GIT_TERMINAL_PROMPT=0` and has a 30 second timeout.
- Preflight never changes the checkout. Only the skill pulls, with `git pull --ff-only`, and only when the checkout is on the base branch, has no tracked changes and is only behind. It never pushes or switches branches.
- The change adds no merge path and doesn't touch `job merge`, `concurrency`, the protected config, agent tool lists, the builder's hook, `.githooks/` or the CI secret scan.
- Issue text reaches no prompt or shell command. The skill names the `base_branch` key, not its value. The diff has no secrets, home paths, emails or private repo names.

## Findings
None.

## Notes
- `factory/bin/preflight` `base_check`: when the fetch fails, git's stderr is joined onto one line and printed in the `warn base:` line. If the owner's `origin` URL had credentials in it, git could echo them there. This only goes to the local terminal or session, never into the repo, and `brain_refresh` already does the same for the brain fetch. It is not new exposure.
- `base_branch` comes from the owner-protected `config.json` and is passed as a list argument, so it can't be used for shell injection. A value starting with `-` would be read as a git option, but only the owner can set it.
- The skill's `git pull --ff-only` pulls the base branch's configured upstream, which is normally `origin/<base>`. Because it is fast-forward only, on the base branch only and with a clean tree, it can't create a merge or lose work.
- The new fetch moves the shared `origin/<base>` ref for running job worktrees. The spec covers this as harmless, and it changes nothing about who can merge or push.
