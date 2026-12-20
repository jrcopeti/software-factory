"""The intake stage: its route, its moves and the check before spec."""

from pathlib import Path

from lib.reports import header
from lib.stages.shared import slugify
from lib.store import job_dir
from lib.tools import BASE, BRANCH_TYPES, LABELS, Refused, ToolFailed, comment, label, require, run


def route(job):
    jid, d = job["id"], job_dir(job["id"])
    decision = header(d / "intake.md").get("DECISION") if (d / "intake.md").exists() else None
    if decision == "NEEDS-INFO":
        return "needs-info", "none", "none"
    if decision == "REJECT":
        return "rejected", "none", "none"
    if decision != "ACCEPT":
        return "intake", "intake", "<header>"
    if not job["agents"]:
        return "intake", f"factory/bin/job route {jid}", "none"
    try:
        check_spec_ready(job)
    except ToolFailed:
        raise
    except Refused as e:
        return "intake", "none", str(e)
    return "spec", "spec-writer", "<header>"


def move(job, to):
    d = job_dir(job["id"])
    decision = header(d / "intake.md").get("DECISION") if (d / "intake.md").exists() else None
    intake_body = lambda: "\n".join((d / "intake.md").read_text().split("\n\n", 1)[1:]).strip()
    want = {"needs-info": "NEEDS-INFO", "rejected": "REJECT", "spec": "ACCEPT"}[to]
    require(decision == want, f"intake.md says DECISION: {decision}, not {want}")
    title = f"### Factory intake: {decision}"
    if to == "spec":
        require(job["agents"], "route the job first: factory/bin/job route " + job["id"])
        branch = check_spec_ready(job)
        i = job["intake"]
        title += f" (risk {i['risk']}, surfaces: {', '.join(i['surfaces']) or 'none'})"
    comment("issue", job["issue"], f"{title}\n\n{intake_body()}")
    if to == "needs-info":
        label("issue", job["issue"], add=LABELS["needs_info"])
    elif to == "rejected":
        label("issue", job["issue"], remove=LABELS["queue"])
    else:
        job["branch"] = branch
        run(["git", "fetch", "origin", BASE])
        Path(job["worktree"]).parent.mkdir(parents=True, exist_ok=True)
        run(["git", "worktree", "add", "-b", job["branch"], job["worktree"], f"origin/{BASE}"])


def check_spec_ready(job):
    """Whether an ACCEPTed intake may go to spec: a known TYPE and no branch left from an earlier attempt.
    Returns the job's branch name. advance and the route both call it."""
    kind = job["intake"]["type"]
    require(kind in BRANCH_TYPES, f"intake.md says TYPE: {kind}, not one of {', '.join(BRANCH_TYPES)}")
    branch = f"{kind}/issue-{job['issue']}-{slugify(job['title']).lower()}"
    stale = run(["git", "show-ref", "--verify", "--quiet", f"refs/heads/{branch}"], check=False).returncode == 0
    stale = stale or bool(run(["git", "ls-remote", "--heads", "origin", branch]).stdout.strip())
    require(not stale, f"{branch} already exists, here or on origin, left by an earlier "
                       f"attempt at #{job['issue']}; delete it, then advance again")
    return branch
