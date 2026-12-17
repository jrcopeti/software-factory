"""The stages: sync from the job's files, check and make each move, and pick the next one."""

import json
import re
from pathlib import Path

from lib.config import CONFIG
from lib.cost import cost_usd
from lib.issue import write_issue_md
from lib.owners import (check_owners_route, check_spec_brief, check_spec_criteria, no_owners, prose_work, require_ticked,
                        round_prose_files, spec_owners, start_prose, write_brief_add)
from lib.paths import changed_paths, matching, path_matches, round_base
from lib.reports import first_line, header, section
from lib.reviews import (check_reviews_done, fix_pin, fix_prompt, fix_target, head_moved, is_rerun, malformed_reviews,
                         missing_reviews, pick_reviewers, review_tags, review_target, round_reviewers, start_rerun)
from lib.store import (TRANSITIONS, TERMINAL, WAITING, job_dir, save, last_move_into, check_conflicts, require_slot,
                       round_dir, record_move, rename_after_save)
from lib.tools import (BASE, BRANCH_TYPES, LABELS, Refused, ToolFailed, comment, die, gh, gh_json, git, label, now,
                       pr_state, require, run)


# ---- Sync: fields derived from files ---------------------------------------


def sync(job):
    d = job_dir(job["id"])
    intake = d / "intake.md"
    if intake.exists():
        h = header(intake)
        job["intake"] = {
            "decision": h.get("DECISION"),
            "rescoped": h.get("RESCOPED") == "yes",
            "type": h.get("TYPE"),
            "risk": h.get("RISK"),
            "surfaces": [s.strip() for s in h.get("SURFACES", "").split(",")
                         if s.strip() and s.strip() != "none"],
        }
    if job["round"]:
        rd = round_dir(job)
        gate = header(rd / "checks.md").get("GATE") if (rd / "checks.md").exists() else None
        job["gate"] = gate
        if job["agents"] and job["stage"] in {"review", "approve", "approved", "merged", "needs-human"}:
            names = round_reviewers(job)
            job["reviews"] = {}
            for r in names:
                line = first_line(rd / f"review-{r}.md")
                m = re.fullmatch(r"VERDICT:\s*(PASS|CHANGES)", line or "")
                job["reviews"][r] = m.group(1) if m else ("pending" if line is None else "invalid")
    job["cost_usd"] = cost_usd(job)
    return job


# ---- Transitions -----------------------------------------------------------


def escalate(job, why):
    """Write decision.md for an escalation the approver didn't make."""
    (job_dir(job["id"]) / "decision.md").write_text(f"ESCALATE\n\n## Why\n{why}\n")


def next_round(job):
    job["round"] += 1
    job["round_head"] = git(job, "rev-parse", "HEAD").stdout.strip()
    round_dir(job).mkdir(exist_ok=True)
    job["gate"] = None
    job["reviews"] = {}
    job.pop("fix", None)


def require_legal(job, stage):
    old = job["stage"]
    require(stage in TRANSITIONS.get(old, set()) or (stage == "merged" and old not in TERMINAL),
            f"{job['id']}: {old} → {stage} is not a legal transition")


def advance(job, stage, why=None):
    """Check and make one move, with its side effects. The CLI's `job advance` first checks the move is the one
    `job next` picks, or exempt (route_target). `job feedback`, `job reject`, `job queue`, `job merge`,
    `job resolve-check` and hand_to_owner call this directly."""
    old = job["stage"]
    require_legal(job, stage)
    require("owners" in job or old not in {"build", "prose", "gate", "review"} or stage in {"needs-human", "merged"},
            no_owners(job))
    d = job_dir(job["id"])
    decision = header(d / "intake.md").get("DECISION") if (d / "intake.md").exists() else None
    intake_body = lambda: "\n".join((d / "intake.md").read_text().split("\n\n", 1)[1:]).strip()

    if stage == "merged":
        require(job["pr"] and pr_state(job) == "MERGED", "the PR isn't merged")
        run(["git", "push", "origin", "--delete", job["branch"]], check=False)
        if old == "needs-human":
            label("issue", job["issue"], remove=LABELS["needs_human"])
        elif old == "approved":
            label("issue", job["issue"], remove=LABELS["approved"])

    elif old == "approved" and stage == "needs-human":
        if why:
            escalate(job, why)
        else:
            require(pr_state(job) == "CLOSED", "only a PR closed without merging sends an approved job to needs-human")
            escalate(job, f"PR #{job['pr']} was closed without merging. Give feedback to build it again, "
                          "or reject the job.")
        label("issue", job["issue"], remove=LABELS["approved"])

    elif stage == "rejected" and old in WAITING:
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

    elif old == "intake":
        want = {"needs-info": "NEEDS-INFO", "rejected": "REJECT", "spec": "ACCEPT"}[stage]
        require(decision == want, f"intake.md says DECISION: {decision}, not {want}")
        title = f"### Factory intake: {decision}"
        if stage == "spec":
            require(job["agents"], "route the job first: factory/bin/route " + job["id"])
            branch = check_spec_ready(job)
            i = job["intake"]
            title += f" (risk {i['risk']}, surfaces: {', '.join(i['surfaces']) or 'none'})"
        comment("issue", job["issue"], f"{title}\n\n{intake_body()}")
        if stage == "needs-info":
            label("issue", job["issue"], add=LABELS["needs_info"])
        elif stage == "rejected":
            label("issue", job["issue"], remove=LABELS["queue"])
        else:
            job["branch"] = branch
            run(["git", "fetch", "origin", BASE])
            Path(job["worktree"]).parent.mkdir(parents=True, exist_ok=True)
            run(["git", "worktree", "add", "-b", job["branch"], job["worktree"], f"origin/{BASE}"])

    elif old == "needs-info":
        require_slot(job["id"])
        k = len(list(d.glob("intake-*.md"))) + 1
        (d / "intake.md").rename(d / f"intake-{k}.md")
        job["intake"] = None
        write_issue_md(job)
        label("issue", job["issue"], remove=LABELS["needs_info"])

    elif old == "spec":
        owners = spec_owners(job)
        check_spec_brief(job, owners)
        check_spec_criteria(job, owners)
        job["owners"] = owners
        next_round(job)

    elif old == "build" and stage in {"gate", "prose"}:
        prose = check_build_ready(job)
        if stage == "gate":
            require(not prose_work(job), f"this round has prose work: advance {job['id']} prose")
            if is_rerun(job, "build"):
                start_rerun(job, "build")
        else:
            require(prose_work(job), f"no prose is needed this round: advance {job['id']} gate")
        if not job["pr"]:
            pr = open_pr(job)
            job["pr"], job["pr_url"] = pr["number"], pr["url"]
        if stage == "prose":
            write_brief_add(job)
            start_prose(job, prose, "brief")

    elif old == "build":  # → needs-human
        status = first_line(d / "build.md")
        require(status == "STATUS: BLOCKED", f"build.md starts with {status!r}, not STATUS: BLOCKED")
        escalate(job, "The builder is blocked:\n\n" + (section(d / "build.md", "Blocked") or "(no Blocked section)"))

    elif old == "prose" and stage == "gate":
        check_prose_ready(job)
        if is_rerun(job, "prose"):
            start_rerun(job, "prose")

    elif old == "prose":  # → needs-human
        status = first_line(d / "prose.md")
        require(status == "STATUS: BLOCKED", f"prose.md starts with {status!r}, not STATUS: BLOCKED")
        escalate(job, "The prose-writer is blocked:\n\n" + (section(d / "prose.md", "Blocked") or "(no Blocked section)"))

    elif old == "gate":
        checks = round_dir(job) / "checks.md"
        require(checks.exists(), f"run the gate first: factory/bin/gate {job['id']}")
        h = header(checks)
        require(h.get("COMMIT") == git(job, "rev-parse", "HEAD").stdout.strip(),
                "checks.md was written for another commit; run the gate again")
        if stage == "review":
            require(h.get("GATE") == "PASS", "the gate didn't pass")
            job["reviews"] = {r: "pending" for r in pick_reviewers(job)}
        else:
            require(h.get("GATE") == "FAIL", "the gate passed")
            want, k, _ = fix_target(job)
            require(stage == want, f"the gate failed on {h['COMMIT'][:7]}: go to {want}")
            if stage == "needs-human":
                escalate(job, f"The gate failed in round {job['round']} after the allowed fix passes (max_fix_passes). "
                              f"See round-{job['round']}/checks.md.")
            else:
                job["fix"] = {"head": h["COMMIT"], "passes": k, "rerun": (job.get("fix") or {}).get("rerun", [])}
                if stage == "prose":
                    start_prose(job, job["owners"]["prose"], "fix")

    elif old == "review" and stage == "needs-human" and (missing_reviews(job) or malformed_reviews(job)):
        missing, bad = missing_reviews(job), malformed_reviews(job)
        parts = ([f"missing reviews from: {', '.join(missing)}"] if missing else []) + \
                ([f"malformed reviews from: {'; '.join(f'{r} ({why})' for r, why in bad.items())}"] if bad else [])
        escalate(job, f"Round {job['round']} has {' and '.join(parts)}, after one resume and one respawn.")

    elif old == "review":
        check_reviews_done(job)
        want = review_target(job)
        require(stage == want, f"round {job['round']} of {job['round_limit']}: the reviews send the job to {want}")
        changes = [r for r, v in job["reviews"].items() if v == "CHANGES"]
        if stage == "needs-human" and not review_tags(job, job["round"]):  # code pushed during review
            escalate(job, f"{head_moved(job)}: a commit reached the branch after the gate, so the reviews passed "
                          "code that was never gated. Give feedback to build it again, or reject the job.")
        elif stage == "needs-human":
            escalate(job, f"Review rounds exhausted. Outstanding CHANGES in round-{job['round']}/ "
                          f"from: {', '.join(changes)}.")
        elif stage in {"build", "prose"}:
            next_round(job)
        if stage == "prose":
            start_prose(job, job["owners"]["prose"], "brief")
            write_brief_add(job)

    elif old == "approve":
        want = "APPROVE" if stage == "approved" else "ESCALATE"
        line = first_line(d / "decision.md")
        require(line == want, f"decision.md starts with {line!r}, not {want}")
        if stage == "approved":
            hits = path_matches(job)
            require(not hits, f"protected_paths or escalate_paths match {', '.join(hits)}: the owner decides, use needs-human")

    elif old == "approved" and stage in {"gate", "prose"}:
        require((job.get("small_conflict") or {}).get("checked") == git(job, "rev-parse", "HEAD").stdout.strip(),
                f"only `job resolve-check` moves an approved job to {stage}")
        (d / "decision.md").rename(d / f"decision-{job['round']}.md")  # the approver writes a new one
        job["small_conflict"].pop("checked")
        job["round_limit"] = job["round"] + CONFIG["max_rounds"]
        next_round(job)
        job["small_conflict"]["round"] = job["round"]  # the resolver round, which pick_reviewers measures from head
        label("issue", job["issue"], remove=LABELS["approved"])
        if stage == "prose":
            start_prose(job, matching(job["small_conflict"]["files"], CONFIG.get("prose_paths", [])), "conflict")

    elif old in {"needs-human", "approved"}:
        # feedback newer than the last move into needs-human, or than decision.md when none is recorded
        since = last_move_into(job, "needs-human") if old == "needs-human" else None
        since = (d / "decision.md").stat().st_mtime if since is None else since
        require(any(f.stat().st_mtime > since for f in d.glob("feedback-*.md")),
                f"use `job feedback {job['id']}` to send a job back to the builder")
        parked = job["round"]
        job["round_limit"] = job["round"] + CONFIG["max_rounds"]
        next_round(job)
        label("issue", job["issue"], remove=LABELS["needs_human"] if old == "needs-human" else LABELS["approved"])
        rename_after_save(job, d / "decision.md", d / f"decision-{parked}.md")  # the approver writes a new one

    if stage in {"needs-human", "approved"}:
        heading = "needs a human" if stage == "needs-human" else "approved, the owner merges"
        body = f"### Factory: {heading}\n\n{(d / 'decision.md').read_text().split(chr(10), 1)[1].strip()}"
        if job["pr"]:
            view = gh_json("pr", "view", str(job["pr"]), "--json", "isDraft,state")
            if view["isDraft"] and view["state"] == "OPEN":
                gh("pr", "ready", str(job["pr"]))
            comment("pr", job["pr"], body)
        else:
            comment("issue", job["issue"], body)
        label("issue", job["issue"], add=LABELS["needs_human"] if stage == "needs-human" else LABELS["approved"])

    if stage in TERMINAL and Path(job["worktree"]).exists():
        run(["git", "worktree", "remove", "--force", job["worktree"]])
        run(["git", "branch", "-D", job["branch"]], check=False)

    job["stage"] = stage
    job["ended"] = now() if stage in TERMINAL | WAITING else None
    record_move(job, old, stage)
    return job


def pushed_refusal(job):
    """advance's refusal when HEAD isn't the branch on origin, read with ls-remote instead of its fetch."""
    head = git(job, "rev-parse", "HEAD").stdout.strip()
    remote = (git(job, "ls-remote", "origin", f"refs/heads/{job['branch']}").stdout.split() or [""])[0]
    require(head == remote, f"{job['branch']} isn't pushed: local {head[:7]}, origin {remote[:7] or 'missing'}")


def open_pr(job):
    """The one open PR from the job's branch, or refuse."""
    prs = gh_json("pr", "list", "--head", job["branch"], "--state", "open", "--json", "number,url")
    require(len(prs) == 1, f"expected one open PR from {job['branch']}, found {len(prs)}")
    return prs[0]


def check_build_ready(job):
    """Whether a build may leave for gate or prose, read-only, reading the branch on origin with ls-remote;
    returns owners.prose. advance and the route both call it."""
    status = first_line(job_dir(job["id"]) / "build.md")
    require(status == "STATUS: READY", f"build.md starts with {status!r}, not STATUS: READY")
    require(not git(job, "status", "--porcelain").stdout.strip(), "the worktree has uncommitted changes")
    require(int(git(job, "rev-list", "--count", f"origin/{BASE}..HEAD").stdout) > 0,
            f"{job['branch']} has no commits on top of origin/{BASE}")
    pushed_refusal(job)
    if not job["pr"]:
        open_pr(job)
    edited = round_prose_files(job)
    require(not edited, f"the round's commits change prose files ({', '.join(edited)}): the builder must not edit them, "
                        f"so pass the facts with `job brief-add {job['id']} <path> <fact>` instead")
    require_ticked(job, "build.md", "build")
    return check_owners_route(job)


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


def check_spec_ready(job):
    """Whether an ACCEPTed intake may go to spec: a known TYPE and no branch left from an earlier attempt.
    Returns the job's branch name. advance and the route both call it."""
    kind = job["intake"]["type"]
    require(kind in BRANCH_TYPES, f"intake.md says TYPE: {kind}, not one of {', '.join(BRANCH_TYPES)}")
    branch = f"{kind}/issue-{job['issue']}-{slugify(job['title'])}"
    stale = run(["git", "show-ref", "--verify", "--quiet", f"refs/heads/{branch}"], check=False).returncode == 0
    stale = stale or bool(run(["git", "ls-remote", "--heads", "origin", branch]).stdout.strip())
    require(not stale, f"{branch} already exists, here or on origin, left by an earlier "
                       f"attempt at #{job['issue']}; delete it, then advance again")
    return branch


def builder_ran(job):
    """Whether the branch has a commit since the round began, the evidence that this round's builder ran."""
    return int(git(job, "rev-list", "--count", f"{round_base(job)}..HEAD").stdout) > 0


def earlier_round_files(job, n):
    """The files in round n-1's folder, none for round 1."""
    last = round_dir(job, n - 1) if n > 1 else None
    return [p for p in last.iterdir() if p.is_file()] if last and last.is_dir() else []


def written_this_round(path, earlier):
    """Whether path exists and was written after every existing file in earlier, the files that began the round."""
    return path.exists() and all(path.stat().st_mtime > p.stat().st_mtime for p in earlier if p.exists())


def build_prompt(job, n):
    """The builder's prompt for round n, with what the round is for: the owner's feedback when it came after
    everything in round n-1, else round n-1's CHANGES reviews."""
    prompt = f"<header> Build round {n}."
    if n == 1:
        return prompt
    d, files = job_dir(job["id"]), earlier_round_files(job, n)
    feedback = max(d.glob("feedback-*.md"), key=lambda p: p.stat().st_mtime, default=None)
    if feedback and all(feedback.stat().st_mtime > p.stat().st_mtime for p in files):
        return f"{prompt} The user gave feedback: read {feedback.name} and address it, push, and update build.md for round {n}."
    if any(first_line(p) == "VERDICT: CHANGES" for p in files if p.name.startswith("review-")):
        return (f"{prompt} Round {n - 1} reviews are in round-{n - 1}/. "
                f"Address every VERDICT: CHANGES, push, and update build.md for round {n}.")
    return prompt


def stage_route(job):
    """(stage, run, prompt) for a synced job. route_next then applies the no-owners rule; build returns early
    without owners, because its checks read them. A gh or git failure raises ToolFailed, never a route."""
    old, n, jid, d = job["stage"], job["round"], job["id"], job_dir(job["id"])
    fix = job.get("fix")
    failed = [round_dir(job) / "checks.md"] if fix else []  # a fix pass's agent writes after the failed gate
    if old == "intake":
        decision = header(d / "intake.md").get("DECISION") if (d / "intake.md").exists() else None
        if decision == "NEEDS-INFO":
            return "needs-info", "none", "none"
        if decision == "REJECT":
            return "rejected", "none", "none"
        if decision != "ACCEPT":
            return "intake", "intake", "<header>"
        if not job["agents"]:
            return "intake", f"factory/bin/route {jid}", "none"
        try:
            check_spec_ready(job)
        except ToolFailed:
            raise
        except Refused as e:
            return "intake", "none", str(e)
        return "spec", "spec-writer", "<header>"
    if old == "spec":
        try:
            owners = spec_owners(job)
            check_spec_brief(job, owners)
            check_spec_criteria(job, owners)
        except ToolFailed:
            raise
        except Refused as e:
            return "spec", "spec-writer", str(e)
        return "build", "builder", f"<header> Build round {n + 1}."
    if old == "build":
        status = first_line(d / "build.md")
        earlier = [d / "spec.md", *d.glob("feedback-*.md"), *earlier_round_files(job, n), *failed]
        if (fix or status == "STATUS: BLOCKED") and not written_this_round(d / "build.md", earlier):
            status = None  # before the failed gate, or blocked in an earlier round; a READY one needs a commit,
            # below, except in a fix pass, where READY with no commit is the round's one re-run
        if status == "STATUS: BLOCKED":
            return "needs-human", "none", "none"
        if "owners" not in job:
            return "build", "none", "none"  # route_next says why
        if status is None and fix:
            return "build", "builder", fix_prompt("build", n, fix["passes"], fix_pin(job, fix["head"])[1])
        if status is None or not (fix or builder_ran(job)):
            return "build", "builder", build_prompt(job, n)
        try:
            check_build_ready(job)
            if prose_work(job):
                return "prose", "prose-writer", f"<header> Prose round {n}."
            is_rerun(job, "build")
        except ToolFailed:
            raise
        except Refused as e:
            return "build", "builder", str(e)
        return "gate", f"factory/bin/gate {jid}", "none"
    if old == "prose":  # a prose.md from before this round began (brief-add.md, a resolver report, round n-1)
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
    if old == "gate":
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
    if old == "review":
        missing, bad = missing_reviews(job), malformed_reviews(job)
        if missing or bad:
            todo = [r for r in round_reviewers(job) if r in missing or r in bad]
            lines = [f"reviewer-{r}: Write round-{n}/review-{r}.md now." if r in missing
                     else f"reviewer-{r}: Rewrite round-{n}/review-{r}.md: {bad[r]}." for r in todo]
            return "review", ", ".join(f"reviewer-{r}" for r in todo), " ".join(lines)
        target = review_target(job)
        if target == "approve":
            return "approve", "approver", f"<header> PR: #{job['pr']}. Final round: {n}."
        if target == "needs-human":
            return "needs-human", "none", "none"
        if target == "build":
            return "build", "builder", build_prompt(job, n + 1)
        return "prose", "prose-writer", f"<header> Prose round {n + 1}."
    if old == "approve":
        line = first_line(d / "decision.md")
        if line == "ESCALATE":
            return "needs-human", "none", "none"
        if line != "APPROVE":
            return "approve", "approver", f"<header> PR: #{job['pr']}. Final round: {n}."
        hits = path_matches(job)
        if hits:
            return ("approve", "approver", f"Rewrite decision.md as ESCALATE, naming {', '.join(hits)}: "
                                           "they match protected_paths or escalate_paths.")
        return "approved", "none", "none"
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


def route_next(job):
    """The stage a synced job should be next, what runs there and its one-line prompt: the only route.
    Reads files, git and gh; writes nothing, moves nothing, and never fetches: it reads origin with ls-remote."""
    stage, agent, prompt = stage_route(job)
    if "owners" not in job and job["stage"] in {"build", "prose", "gate", "review"} and stage != "needs-human":
        stage, agent, prompt = job["stage"], "none", no_owners(job)
    return stage, agent, re.sub(r"\s*\n\s*", " ", prompt)


def exempt(job, stage):
    """Whether job's move to stage is one `job next` doesn't route (ADR 9). advance() still checks each one."""
    old = job["stage"]
    return any((
        stage == "merged",  # `advance <id> merged` from any open stage: needs the PR merged on GitHub
        # `advance <id> rejected`: needs rejection.md
        stage == "rejected" and old in {"needs-info", "needs-human", "approved"},
        stage == "build" and old in {"needs-human", "approved"},  # `advance <id> build`: needs a newer feedback file
        (old, stage) == ("approved", "needs-human"),  # `advance <id> needs-human`: needs the PR closed unmerged
        (old, stage) == ("needs-info", "intake"),  # `advance <id> intake`: once the author replied
        (old, stage) == ("review", "needs-human")  # `advance <id> needs-human`: a review still missing or malformed
        and bool(missing_reviews(job) or malformed_reviews(job)),
    ))


def route_target(job, stage=None):
    """The stage `job advance` moves a synced job to: `job next`'s pick, or stage when it is that pick or an
    exempt move. Refuses anything else, and no stage when next picks the stage the job is in."""
    jid, old = job["id"], job["stage"]
    if stage is not None:
        require_legal(job, stage)
        if exempt(job, stage):
            if (old, stage) == ("needs-human", "build"):
                require(last_move_into(job, "needs-human") is not None,
                        f"events.jsonl records no move of {jid} into needs-human: use `job feedback {jid}` "
                        "to send it back to the builder")
            return stage
    named, agent, prompt = route_next(job)
    lines = f"\nstage: {named}\nrun: {agent}\nprompt: {prompt}"
    if stage is None:
        require(named != old, f"{jid}: next picks {old}, the stage it is in, so there is no move{lines}")
        return named
    require(stage == named, f"{jid}: next picks {named}, not {stage}: run `job advance {jid}` "
                            f"or follow `job next {jid}`{lines}")
    return stage


def slugify(title):
    words = re.findall(r"[a-z0-9]+", title.lower())[:4]
    return "-".join(words) or "issue"


def checks_state(job):
    """"green" when the PR has checks and every one passed (skipped and neutral pass), "failing" when
    one failed, else "open": nothing failed but the result isn't final (no checks, or one pending)."""
    rollup = gh_json("pr", "view", str(job["pr"]), "--json", "statusCheckRollup")["statusCheckRollup"] or []
    # A check run has status and conclusion; a commit status has only state.
    results = [(c.get("conclusion") or c.get("state") or "").upper() for c in rollup]
    pending = [(c.get("status") or "COMPLETED").upper() != "COMPLETED" or r in {"PENDING", "EXPECTED"}
               for c, r in zip(rollup, results)]
    if any(r not in {"SUCCESS", "SKIPPED", "NEUTRAL"} and not p for r, p in zip(results, pending)):
        return "failing"
    return "green" if rollup and not any(pending) else "open"


def checks_green(job):
    """True when the PR has checks and every one succeeded (skipped and neutral count as passing).
    A pending check, or no checks at all, is not green."""
    return checks_state(job) == "green"


def hand_to_owner(job, why):
    """Send an approved job to needs-human, because the merge can't go ahead, and exit non-zero.
    A job already in needs-human stays there."""
    if job["stage"] != "needs-human":
        save(advance(sync(job), "needs-human", why=why))
    die(f"{job['id']}: {why} The job is needs-human; nothing was merged.")
