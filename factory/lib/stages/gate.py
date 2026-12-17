"""The gate stage: its route and its moves on the checks result."""

from lib.owners import start_prose
from lib.reports import header
from lib.reviews import fix_prompt, fix_target, pick_reviewers
from lib.stages.shared import escalate
from lib.store import round_dir
from lib.tools import git, require


def route(job):
    n, jid = job["round"], job["id"]
    sc = job.get("small_conflict")
    checks = round_dir(job) / "checks.md"
    h = header(checks) if checks.exists() else {}
    verdict = h.get("COMMIT") == git(job, "rev-parse", "HEAD").stdout.strip() and h.get("GATE") in ("PASS", "FAIL")
    if sc and "merge" not in sc:  # resolve-check runs the gate on its merge commit, then pushes it
        if not verdict:
            return "gate", f"factory/bin/job resolve-check {jid}", "none"
        return "gate", "none", "the merge commit was gated but not pushed: report it and stop"
    if not verdict:
        return "gate", f"factory/bin/gate {jid}", "none"
    if h["GATE"] == "PASS":
        return "review", ", ".join(f"reviewer-{r}" for r in pick_reviewers(job)), f"<header> Review round {n}."
    target, k, since = fix_target(job)
    if target == "needs-human":
        return "needs-human", "none", "none"
    return target, "builder" if target == "build" else "prose-writer", fix_prompt(target, n, k, since)


def move(job, to):
    checks = round_dir(job) / "checks.md"
    require(checks.exists(), f"run the gate first: factory/bin/gate {job['id']}")
    h = header(checks)
    require(h.get("COMMIT") == git(job, "rev-parse", "HEAD").stdout.strip(),
            "checks.md was written for another commit; run the gate again")
    if to == "review":
        require(h.get("GATE") == "PASS", "the gate didn't pass")
        job["reviews"] = {r: "pending" for r in pick_reviewers(job)}
    else:
        require(h.get("GATE") == "FAIL", "the gate passed")
        want, k, _ = fix_target(job)
        require(to == want, f"the gate failed on {h['COMMIT'][:7]}: go to {want}")
        if to == "needs-human":
            escalate(job, f"The gate failed in round {job['round']} after the allowed fix passes (max_fix_passes). "
                          f"See round-{job['round']}/checks.md.")
        else:
            job["fix"] = {"head": h["COMMIT"], "passes": k, "rerun": (job.get("fix") or {}).get("rerun", [])}
            if to == "prose":
                start_prose(job, job["owners"]["prose"], "fix")
