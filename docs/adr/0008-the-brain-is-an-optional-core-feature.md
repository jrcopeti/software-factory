# 8. The brain is an optional core feature

Status: accepted, 2026-12-10

The extraction plan kept the owner's brain out of the core: only `AGENTS.md` and the profile could
tell agents to read it. That failed. With the brain section pasted into a target project's
`factory/project.md`, one job in three read the brain's index and none read further, because a
reading list inside the profile is an instruction two hops away that nothing checks.

So the brain becomes a core feature, off unless `brain` in `factory/config.json` names a path. The
config maps the brain's layout to two roles: the owner's rules (taste and guidelines, read on every
job) and the job context (notes, decisions, project notes and sources, picked per job). The core
names those keys, never the brain's folders. Delivery is pushed, not pulled: a script copies the
owner's rules into the job's folder when the job starts, and the spec-writer, the only agent that
reads the live brain, adds the job context it picks. Scripts read it too, never writing to it:
`preflight` and `doctor` its git state, the leak check its text. Every other stage reads that snapshot.
`preflight` fails when a configured brain is missing and brings a clean checkout up to date with its
remote; the gate fails a branch, PR body or commit that copies brain text word for word, and the
same check stops any issue or PR comment the factory would post.

We considered pointing each agent at the brain from its own read-first list, which is cheaper but
still relies on a model remembering, and an MCP server, which changes how agents read the brain but
not whether they do, and adds a server to every install. A configured brain is read only on the
machine that runs the factory, from a local checkout; a brain that is not on disk there is out of
scope.
