"""The prose stage: its route, its moves and the check before gate."""

import re
import sys

from lib.owners import require_ticked
from lib.paths import changed_paths
from lib.reports import first_line, section
from lib.reviews import fix_pin, fix_prompt, is_rerun, start_rerun
from lib.stages.shared import (create_pr, earlier_round_files, escalate, open_pr, open_prs, prose_prompt,
                               pushed_refusal, written_this_round)
from lib.store import job_dir, round_dir
from lib.tools import BASE, Refused, TextRefused, ToolFailed, git, require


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
        return "prose", "prose-writer", prose_prompt(job, n)
    try:
        check_prose_ready(job)
        is_rerun(job, "prose")
    except ToolFailed:
        raise
    except Refused as e:
        return "prose", "prose-writer", str(e)
    return "gate", f"factory/bin/gate {jid}", "none"


def move(job, to):
    """Make the move, and return the stage entered when it isn't `to`: a refused PR title or body escalates."""
    d = job_dir(job["id"])
    if to == "gate":
        check_prose_ready(job)
        rerun = is_rerun(job, "prose")
        if not job["pr"]:
            try:
                pr = draft_pr(job)
            except TextRefused as e:
                print(f"job: {e}", file=sys.stderr)  # only here: the comment is public and names no brain file
                escalate(job, f"No PR was opened: {e.reason}. The PR title is the first line of the job's `spec.md`: "
                              "change it before you give feedback.")
                del job["prose"]  # so the next round runs prose again, the only stage that opens this job's PR
                return "needs-human"
            job["pr"], job["pr_url"] = pr["number"], pr["url"]
        if rerun:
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
    require(int(git(job, "rev-list", "--count", f"origin/{BASE}..HEAD").stdout) > 0,
            f"{job['branch']} has no commits on top of origin/{BASE}: commit and push the prose files, "
            f"or write STATUS: BLOCKED in prose.md when there is nothing to change")
    pushed_refusal(job)
    require_ticked(job, "prose.md", "prose")
    log = section(d / "prose.md", "Log") or ""
    require(re.search(rf"^### Round {job['round']}(?!\d)", log, re.M),
            f"prose.md has no `### Round {job['round']}` under `## Log`: the writer must rewrite prose.md for this round")
    outside = [p for p in changed_paths(job, f"{job['prose']['head']}..HEAD") if p not in job["prose"]["files"]]
    require(not outside, f"the prose-writer's commits change files outside prose.files: {', '.join(outside)}")


def draft_pr(job):
    """The one open PR from the job's branch, opened first as a draft titled from spec.md when none is open."""
    if not open_prs(job):
        title = first_line(job_dir(job["id"]) / "spec.md") or ""
        require(title.startswith("# "), f"spec.md's first line is {title!r}, not a `# ` title for the PR")
        return create_pr(job, title[2:], f"Closes #{job['issue']}")
    return open_pr(job)
