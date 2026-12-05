# 2. Installed by copying, not as a plugin

Status: accepted, 2026-12-05

A target project gets the factory by copying the core into it (`install`, then `update` from a
tagged version), not as a Claude Code plugin or a git submodule. The builder's stop hook, the gate
and `checks.sh` all resolve paths inside the project, and each job runs in a git worktree, where
submodules trip agents up. A copy works in every repo today and keeps each project's factory pinned
to the version it was tested with; the cost is an `update` per project. A plugin stays open for
later.
