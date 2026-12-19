"""The approve stage: its route and its moves on the decision."""

from lib.paths import path_matches
from lib.reports import first_line
from lib.store import job_dir
from lib.tools import require


def route(job):
    n = job["round"]
    line = first_line(job_dir(job["id"]) / f"decision-{n}.md")  # an earlier round's file has another name
    if line == "ESCALATE":
        return "needs-human", "none", "none"
    if line != "APPROVE":
        return "approve", "approver", f"<header> PR: #{job['pr']}. Final round: {n}."
    hits = path_matches(job)
    if hits:
        return ("approve", "approver", f"Rewrite decision-{n}.md as ESCALATE, naming {', '.join(hits)}: "
                                       "they match protected_paths or escalate_paths.")
    return "approved", "none", "none"


def move(job, to):
    d = job_dir(job["id"])
    want = "APPROVE" if to == "approved" else "ESCALATE"
    name = f"decision-{job['round']}.md"
    line = first_line(d / name)
    require(line == want, f"{name} starts with {line!r}, not {want}")
    if to == "approved":
        hits = path_matches(job)
        require(not hits, f"protected_paths or escalate_paths match {', '.join(hits)}: the owner decides, use needs-human")
