"""The waiting stages, needs-info, needs-human and approved: their route and moves."""

import json

from lib.config import CONFIG
from lib.issue import write_issue_md
from lib.owners import start_prose, write_brief_add
from lib.paths import conflicts, matching, unresolved
from lib.stages.shared import Unmarkable, next_round, take_base
from lib.store import WAITING, check_conflicts, job_dir, last_move_into, require_slot
from lib.tools import BASE, LABELS, Refused, comment, gh, git, label, require, run


def route(job):
    old, n, jid = job["stage"], job["round"], job["id"]
    if old == "approved":
        sc = job.get("small_conflict")
        if sc and sc.get("checked") and sc["checked"] == git(job, "rev-parse", "HEAD").stdout.strip():
            # resolve-check accepted the merge commit: prose when it fixed a prose file, else gate
            if matching(sc["files"], CONFIG.get("prose_paths", [])):
                return "prose", "prose-writer", f"<header> Prose round {n + 1}."
            return "gate", f"factory/bin/gate {jid}", "none"
        if sc and "merge" not in sc:  # the skill's Resuming order for a resolver merge waiting for resolve-check
            if git(job, "status", "--porcelain").stdout.strip() or \
                    git(job, "rev-parse", "-q", "--verify", "MERGE_HEAD", check=False).returncode == 0:
                return ("approved", "none", "the worktree has uncommitted changes or an unfinished merge: have the "
                                            "owner clean it or run `git merge --abort`, then run next again")
            if git(job, "rev-parse", "HEAD").stdout.strip() == sc["head"]:
                line = (f"SMALL-CONFLICT {jid} base={sc['base']} files={json.dumps(sc['files'])} "
                        f"lines={sc['lines']} small_lines={sc['small_lines']} model={check_conflicts()[1]}")
                return "approved", "conflict-resolver", f"<header> {line}"
            return "approved", f"factory/bin/job resolve-check {jid}", "none"
    return old, "none", "none"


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

    elif old == "approved" and to in {"gate", "prose"} and (to == "gate" or resolved(job)):
        stage = to
        require(resolved(job), f"only `job resolve-check` moves an approved job to {stage}")
        job["small_conflict"].pop("checked")
        job["round_limit"] = job["round"] + CONFIG["max_rounds"]
        next_round(job)
        job["small_conflict"]["round"] = job["round"]  # the resolver round, which pick_reviewers measures from head
        label("issue", job["issue"], remove=LABELS["approved"])
        if to == "prose":
            start_prose(job, matching(job["small_conflict"]["files"], CONFIG.get("prose_paths", [])), "conflict")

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
        if not fed:
            git(job, "fetch", "origin", BASE)
            require(conflicts(job, "HEAD", f"origin/{BASE}") or unresolved(job),
                    f"{job['branch']} doesn't conflict with origin/{BASE}, so no round starts: use "
                    f"`job feedback {job['id']}` to start one")
        try:
            take_base(job)
        except Unmarkable as e:
            if fed:  # only the conflict round hands the job to the owner
                raise Refused(str(e))
            raise
        job.pop("small_conflict", None)  # settled in the round: left here, it sends the gate to resolve-check
        job["round_limit"] = job["round"] + CONFIG["max_rounds"]
        next_round(job)
        label("issue", job["issue"], remove=LABELS["needs_human"] if old == "needs-human" else LABELS["approved"])
        if to == "prose":  # job feedback already put the [prose] items in brief_add
            start_prose(job, job["owners"]["prose"], "brief")
            write_brief_add(job)
        if not fed:  # last, so a try that failed before it leaves no comment to repeat
            comment("pr", job["pr"], f"### Factory: conflict round\n\nThe branch conflicts with the base, `{BASE}`. The "
                                     f"builder will resolve the conflict in round {job['round']}.")


def resolved(job):
    """Whether resolve-check accepted a resolver merge at HEAD."""
    return (job.get("small_conflict") or {}).get("checked") == git(job, "rev-parse", "HEAD").stdout.strip()
