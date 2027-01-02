"""The waiting stages, needs-info, needs-human and approved: their route and moves."""

from lib.config import CONFIG
from lib.issue import write_issue_md
from lib.owners import start_prose, write_brief_add
from lib.stages.shared import Unmarkable, branch_conflicts, next_round, take_base
from lib.store import WAITING, job_dir, last_move_into, require_slot
from lib.tools import BASE, LABELS, Refused, comment, gh, label, require, run


def route(job):
    return job["stage"], "none", "none"


def move(job, to):
    old = job["stage"]
    d = job_dir(job["id"])
    if to == "rejected" and old in WAITING:
        require((d / "rejection.md").exists(), "use `job reject` to reject a waiting job")
        reason = (d / "rejection.md").read_text().split("\n", 1)[1].strip()
        comment("issue", job["issue"], f"### Factory: rejected\n\n{reason}")
        waiting = {"needs-info": LABELS["needs_info"], "needs-human": LABELS["needs_human"],
                   "approved": LABELS["approved"]}[old]
        label("issue", job["issue"], remove=f"{LABELS['queue']},{waiting}")
        if job["pr"]:
            gh("pr", "close", str(job["pr"]))
        if job["branch"]:
            run(["git", "push", "origin", "--delete", job["branch"]], check=False)

    elif old == "needs-info":
        require_slot(job["id"])
        k = len(list(d.glob("intake-*.md"))) + 1
        (d / "intake.md").rename(d / f"intake-{k}.md")
        job["intake"] = None
        write_issue_md(job)
        label("issue", job["issue"], remove=LABELS["needs_info"])

    elif old in {"needs-human", "approved"}:  # → build or prose: `job feedback`, or an approved job's conflict round
        # feedback newer than the last move into needs-human, or than the round's decision when none is recorded
        since = last_move_into(job, "needs-human") if old == "needs-human" else None
        if since is None:
            decision = d / f"decision-{job['round']}.md"
            require(decision.exists(), f"{decision.name} is missing from the job folder, so `job feedback` has no "
                                       f"decision to measure the feedback against: restore it, or reject the job "
                                       f"with `job reject {job['id']}`")
            since = decision.stat().st_mtime
        fed = any(f.stat().st_mtime > since for f in d.glob("feedback-*.md"))
        require(fed or (old, to) == ("approved", "build"), f"use `job feedback {job['id']}` to send a job back to the "
                + ("builder" if to == "build" else "prose-writer"))
        require(fed or branch_conflicts(job), f"{job['branch']} doesn't conflict with origin/{BASE}, so no round "
                                              f"starts: use `job feedback {job['id']}` to start one")
        try:
            take_base(job)
        except Unmarkable as e:
            if fed:  # only the conflict round hands the job to the owner
                raise Refused(str(e))
            raise
        job["round_limit"] = job["round"] + CONFIG["max_rounds"]
        next_round(job)
        label("issue", job["issue"], remove=LABELS["needs_human"] if old == "needs-human" else LABELS["approved"])
        if to == "prose":  # job feedback already put the [prose] items in brief_add
            start_prose(job, job["owners"]["prose"], "brief")
            write_brief_add(job)
        if not fed:  # last, so a try that failed before it leaves no comment to repeat
            comment("pr", job["pr"], f"### Factory: conflict round\n\nThe branch conflicts with the base, `{BASE}`. The "
                                     f"builder will resolve the conflict in round {job['round']}.")
