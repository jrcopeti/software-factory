"""The prose stage: its route, its moves and the check before gate."""

import re

from lib.owners import require_ticked
from lib.paths import changed_paths
from lib.reports import first_line, section
from lib.reviews import fix_pin, fix_prompt, is_rerun, start_rerun
from lib.stages.shared import earlier_round_files, escalate, pushed_refusal, written_this_round
from lib.store import job_dir, round_dir
from lib.tools import Refused, ToolFailed, git, require


def route(job):
    n, jid, d = job["round"], job["id"], job_dir(job["id"])
    fix = job.get("fix")
    failed = [round_dir(job) / "checks.md"] if fix else []  # a fix pass's agent writes after the failed gate
    earlier = [d / "brief-add.md", *d.glob("resolver-*.md"), *earlier_round_files(job, n), *failed]
    status = first_line(d / "prose.md") if written_this_round(d / "prose.md", earlier) else None
    if status == "STATUS: BLOCKED":
        return "needs-human", "none", "none"
    if status is None:
        if fix and job["prose"]["mode"] == "fix":
            return "prose", "prose-writer", fix_prompt("prose", n, fix["passes"], fix_pin(job, fix["head"])[1])
        return "prose", "prose-writer", f"<header> Prose round {n}."
    try:
        check_prose_ready(job)
        is_rerun(job, "prose")
    except ToolFailed:
        raise
    except Refused as e:
        return "prose", "prose-writer", str(e)
    return "gate", f"factory/bin/gate {jid}", "none"


def move(job, to):
    d = job_dir(job["id"])
    if to == "gate":
        check_prose_ready(job)
        if is_rerun(job, "prose"):
            start_rerun(job, "prose")

    else:  # → needs-human
        status = first_line(d / "prose.md")
        require(status == "STATUS: BLOCKED", f"prose.md starts with {status!r}, not STATUS: BLOCKED")
        escalate(job, "The prose-writer is blocked:\n\n" + (section(d / "prose.md", "Blocked") or "(no Blocked section)"))


def check_prose_ready(job):
    """Whether prose may go to gate, read-only, reading the branch on origin with ls-remote.
    advance and the route both call it."""
    d = job_dir(job["id"])
    status = first_line(d / "prose.md")
    require(status == "STATUS: READY", f"prose.md starts with {status!r}, not STATUS: READY")
    require(not git(job, "status", "--porcelain").stdout.strip(), "the worktree has uncommitted changes")
    pushed_refusal(job)
    require_ticked(job, "prose.md", "prose")
    log = section(d / "prose.md", "Log") or ""
    require(re.search(rf"^### Round {job['round']}(?!\d)", log, re.M),
            f"prose.md has no `### Round {job['round']}` under `## Log`: the writer must rewrite prose.md for this round")
    outside = [p for p in changed_paths(job, f"{job['prose']['head']}..HEAD") if p not in job["prose"]["files"]]
    require(not outside, f"the prose-writer's commits change files outside prose.files: {', '.join(outside)}")
