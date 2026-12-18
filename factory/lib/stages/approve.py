"""The approve stage: its route and its moves on the decision."""

from lib.paths import path_matches
from lib.reports import first_line
from lib.stages.shared import written_this_round
from lib.store import job_dir, round_dir
from lib.tools import require


def route(job):
    n, path = job["round"], job_dir(job["id"]) / "decision.md"
    # a decision.md older than the round's reviews is from an earlier round: the approver runs again
    line = first_line(path) if written_this_round(path, round_dir(job).glob("review-*.md")) else None
    if line == "ESCALATE":
        return "needs-human", "none", "none"
    if line != "APPROVE":
        return "approve", "approver", f"<header> PR: #{job['pr']}. Final round: {n}."
    hits = path_matches(job)
    if hits:
        return ("approve", "approver", f"Rewrite decision.md as ESCALATE, naming {', '.join(hits)}: "
                                       "they match protected_paths or escalate_paths.")
    return "approved", "none", "none"


def move(job, to):
    path = job_dir(job["id"]) / "decision.md"
    want = "APPROVE" if to == "approved" else "ESCALATE"
    require(not path.exists() or written_this_round(path, round_dir(job).glob("review-*.md")),
            "decision.md is older than the round's reviews: the approver decides again")
    line = first_line(path)
    require(line == want, f"decision.md starts with {line!r}, not {want}")
    if to == "approved":
        hits = path_matches(job)
        require(not hits, f"protected_paths or escalate_paths match {', '.join(hits)}: the owner decides, use needs-human")
