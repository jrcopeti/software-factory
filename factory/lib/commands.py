"""The functions behind the `job` commands; syncbase holds sync-base and resolve-check, and closeout
holds close-out."""

import re
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

from lib import leakcheck
from lib.brain import brain_drift, pin_brain
from lib.config import CONFIG, JOBS, REPO
from lib.cost import elapsed
from lib.issue import fetch_issue, replied_since_question, write_issue_md
from lib.owners import check_owners_state, check_path, feedback_items, no_owners, spec_owners
from lib.paths import conflicts, is_ancestor, matching, path_matches, unresolved
from lib.reports import first_line
from lib.reviews import reviewed_head
from lib.stages.machine import advance, hand_to_owner, route_next, route_target, take_merged
from lib.stages.shared import (Unmarkable, branch_conflicts, create_pr, open_prs, pushed_refusal, slugify, sync,
                               take_origins_merges)
from lib.stages.waiting import resolved
from lib.store import (TERMINAL, WAITING, job_dir, save, all_jobs, running, check_concurrency, check_conflicts,
                       require_finished, require_slot, resolve, set_archived)
from lib.tools import (BASE, CONCURRENCY, LABELS, Refused, comment, die, gh, gh_json, git, now, operator,
                       pr_text_refusal, require)


def cmd_owners(job):
    require(job["stage"] == "spec", f"{job['id']} is in {job['stage']}: owners run only in spec")
    job["owners"] = spec_owners(job)
    save(job)
    for kind in ("prose", "build"):
        print(f"{kind}: {', '.join(job['owners'][kind]) or 'none'}")


def cmd_brief_add(job, path, fact):
    require(job["stage"] == "build", f"{job['id']} is in {job['stage']}: brief-add runs only in build")
    require("owners" in job, no_owners(job))
    check_owners_state(job)
    check_path(path, "brief-add")
    require(matching([path], CONFIG.get("prose_paths", [])), f"{path} matches no prose_paths pattern")
    require(fact.strip(), "the fact is empty: name what the prose-writer must write")
    require(not set(fact.strip()) & {"\n", "\r"}, "the fact has a line break: pass one line per `job brief-add` call")
    job.setdefault("brief_add", []).append({"round": job["round"], "path": path, "fact": fact.strip()})
    if path not in job["owners"]["prose"]:
        job["owners"]["prose"].append(path)
    save(job)
    print(f"{job['id']}: added a round {job['round']} fact for {path}")


def cmd_create(number):
    existing = [j for j in all_jobs() if j["issue"] == int(number)]
    if existing:
        die(f"issue #{number} already has job {existing[0]['id']} ({existing[0]['stage']})")
    try:
        require_slot(None)
    except Refused as e:
        die(str(e))
    issue = fetch_issue(number)
    if issue["state"] != "OPEN":
        die(f"issue #{number} is {issue['state'].lower()}")
    if LABELS["queue"] not in {l["name"] for l in issue["labels"]}:
        die(f"issue #{number} isn't labeled {LABELS['queue']}")
    JOBS.mkdir(parents=True, exist_ok=True)
    numbers = [int(p.name.split("-")[0]) for p in JOBS.iterdir() if p.name[:3].isdigit()]
    job_id = f"{max(numbers, default=0) + 1:03d}-{slugify(issue['title'])}"
    job_dir(job_id).mkdir()
    job = {
        "id": job_id, "issue": issue["number"], "title": issue["title"], "issue_url": issue["url"],
        "pr": None, "pr_url": None,
        "branch": None,  # set from intake's TYPE when the job is accepted
        "worktree": str(REPO / ".worktrees" / job_id),
        "stage": "intake", "round": 0, "round_limit": CONFIG["max_rounds"],
        "intake": None, "agents": None, "gate": None, "reviews": {},
        "cost_usd": 0.0, "started": now(), "ended": None,
    }
    pin = pin_brain()
    if pin:
        job["brain"] = pin
    write_issue_md(job)
    save(job)
    print(job_id)


def cmd_queue():
    """Rows in the order to start them. `resume` and `new` rows fit in the
    concurrency slots; the rest show as `hold` until a running job finishes."""
    jobs = {j["issue"]: j for j in all_jobs()}
    # A job is done once its PR is merged on GitHub, which also closes the issue.
    check_concurrency()
    check_conflicts()
    for j in jobs.values():
        if take_merged(j) == "CLOSED" and j["stage"] == "approved":
            save(advance(sync(j), "needs-human"))
    issues = gh_json("issue", "list", "--label", LABELS["queue"], "--state", "open",
                     "--limit", "200", "--json", "number,title")
    open_numbers = {i["number"] for i in issues}
    running_rows, replied_rows, new_rows, other_rows = [], [], [], []
    for issue in sorted(issues, key=lambda i: i["number"]):
        n = issue["number"]
        j = jobs.get(n)
        if not j:
            new_rows.append(("new", n, "-", "-", issue["title"]))
        elif j["stage"] == "needs-info":
            if replied_since_question(fetch_issue(n)):
                replied_rows.append(("resume", n, j["id"], j["stage"], "author replied"))
            else:
                other_rows.append(("wait", n, j["id"], j["stage"], "waiting for the author"))
        elif j["stage"] == "approved" and j.get("small_conflict") and "merge" not in j["small_conflict"]:
            running_rows.append(("resume", n, j["id"], j["stage"], "resolver merge waiting for resolve-check"))
        elif j["stage"] in {"needs-human", "approved"}:
            other_rows.append(("wait", n, j["id"], j["stage"], f"owner: merge PR #{j['pr']}, or give feedback"
                               if j["pr"] else "give feedback"))
        elif j["stage"] == "rejected":
            other_rows.append(("skip", n, j["id"], j["stage"], f"rejected; delete factory/jobs/{j['id']} to retry"))
        elif j["stage"] == "merged":
            other_rows.append(("skip", n, j["id"], j["stage"], "merged"))
        else:
            running_rows.append(("resume", n, j["id"], j["stage"], f"round {j['round']}"))
    for n, j in sorted(jobs.items()):
        if n not in open_numbers and j["stage"] not in TERMINAL:
            other_rows.append(("skip", n, j["id"], j["stage"], f"issue is closed or no longer labeled {LABELS['queue']}"))
    # Jobs already in a running stage hold a slot whether or not an agent is on them.
    in_use = len(running(jobs.values()))
    slots = CONCURRENCY - in_use
    given = 0  # rows of this listing that took a free slot
    rows = list(running_rows)
    for row in replied_rows + new_rows:
        if slots > 0:
            rows.append(row)
            slots -= 1
            given += 1
        else:
            parts = ([f"{in_use} in use"] if in_use else []) + \
                ([f"behind {given} issue{'' if given == 1 else 's'}"] if given else [])
            note = f"concurrency {CONCURRENCY} reached" + (": " + ", ".join(parts) if parts else "")
            rows.append(("hold",) + row[1:4] + (note,))
    for row in rows + other_rows:
        print("\t".join(str(c) for c in row))


def cmd_feedback(job, text):
    if job["stage"] not in {"needs-human", "approved"}:
        die(f"{job['id']} is in {job['stage']}, not needs-human or approved")
    if not text.strip():
        die("no feedback on stdin")
    items = feedback_items(job, text)  # refuses before anything is written
    d = job_dir(job["id"])
    # all-[prose] feedback skips the builder only when a READY build already reached a PR
    prose_only = items and all(tag == "[prose]" for tag, _, _ in items) and job["pr"] \
        and first_line(d / "build.md") == "STATUS: READY"
    # the move to prose would take the resolver's path and leave the items unbriefed
    require(not (prose_only and job["stage"] == "approved" and resolved(job)),
            f"resolve-check accepted a merge for {job['id']} that hasn't moved yet: run `job advance {job['id']}` "
            "first, and give the [prose] feedback when the job is waiting again")
    git(job, "fetch", "origin", BASE)
    if prose_only and (conflicts(job, "HEAD", f"origin/{BASE}") or unresolved(job)):
        prose_only = False  # only the builder resolves a conflict
    k = len(list(d.glob("feedback-*.md"))) + 1
    feedback = d / f"feedback-{k}.md"
    feedback.write_text(f"# Feedback {k}\n\nFrom @{operator()} after the job was {job['stage']}.\n\n{text.strip()}\n")
    try:  # the move reads the feedback file, so it is written first and removed when the move or its save fails
        job = sync(job)
        entries = [{"round": job["round"] + 1, "path": p, "fact": fact}
                   for tag, fact, named in items if tag == "[prose]" for p in named]
        if entries:
            job.setdefault("brief_add", []).extend(entries)
        save(advance(job, "prose" if prose_only else "build"))
    except BaseException:
        feedback.unlink()
        raise
    print(f"{job['id']}: feedback-{k}.md, round {job['round']}")


def cmd_reject(job, text):
    if job["stage"] not in WAITING:
        die(f"{job['id']} is in {job['stage']}, not needs-info, needs-human or approved")
    if not text.strip():
        die("no reason on stdin")
    (job_dir(job["id"]) / "rejection.md").write_text(f"REJECTED\n\nBy @{operator()} while the job was {job['stage']}.\n\n{text.strip()}\n")
    save(advance(sync(job), "rejected"))
    print(f"{job['id']}: rejected")


def advance_and_save(job, stage):
    """Make one move and save the job. A conflict round that git can't mark sends the job to the owner instead."""
    try:
        job = advance(job, stage)
    except Unmarkable as e:
        hand_to_owner(job, e.handover, "conflict for the owner")
    save(sync(job))
    return job


def cmd_advance(job_ref, stage):
    """Move a job to the stage `job next` picks, or to the given one when allowed."""
    job = sync(resolve(job_ref))
    brain_drift(job)
    job = advance_and_save(job, route_target(job, stage))
    print(f"{job['id']}: {job['stage']} (round {job['round']})")


def cmd_next(job_ref):
    """Print the job's next stage, what runs there and the prompt line."""
    stage, agent, prompt = route_next(sync(resolve(job_ref, lock=False)))
    print(f"stage: {stage}\nrun: {agent}\nprompt: {prompt}")


def cmd_sync(job_ref):
    """Refresh the job from its files and save it."""
    job = sync(resolve(job_ref))
    save(job)
    reviews = " ".join(f"{k}:{v}" for k, v in job["reviews"].items())
    print(f"{job['id']}: {job['stage']} round {job['round']} gate {job['gate'] or '-'} {reviews}".rstrip())


def with_closes(job, body):
    """The body, with `Closes #<issue>` appended when no line of it starts with that."""
    if re.search(rf"^\s*closes #{job['issue']}(?!\d)", body, re.I | re.M):
        return body
    return body.rstrip("\n") + f"\n\nCloses #{job['issue']}\n"


def cmd_open_pr(job, title, file):
    """Open the draft PR of a job's branch, once the title and the body pass the checks `job pr-body` runs."""
    require(job["branch"], f"{job['id']} has no branch")
    try:
        body = leakcheck.read_text(Path(file).read_bytes())
    except OSError as e:
        raise Refused(f"the body file can't be read: {e}")
    require(body is not None, f"the body file {file} is not UTF-8 text")
    prs = open_prs(job)
    require(not prs, f"{job['branch']} already has an open PR: "
            + ", ".join(f"#{pr['number']} {pr['url']}" for pr in prs))
    print(create_pr(job, title, with_closes(job, body))["url"])


def cmd_pr_body(job):
    """Post pr-body.md as the job's PR body, after the leak, gitleaks and private-values checks all pass."""
    require(job["pr"], f"{job['id']} has no PR")
    require(job["stage"] in {"approved", "needs-human"}, f"{job['id']} is in {job['stage']}, not approved or needs-human")
    folder = JOBS / job["id"]
    try:
        body = (folder / "pr-body.md").read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise Refused(f"pr-body.md can't be read: {e}")
    require(body.strip(), "pr-body.md is empty")
    body = with_closes(job, body)
    pr_text_refusal(body, "PR body", "pr-body.md")
    with tempfile.TemporaryDirectory() as tmp:  # outside the job folder, so nothing is left beside pr-body.md
        final = Path(tmp) / "pr-body.md"
        final.write_text(body, encoding="utf-8")
        gh("pr", "edit", str(job["pr"]), "--body-file", str(final))
    print(f"{job['id']}: PR #{job['pr']} body updated")


def checks_state(job):
    """"green" when the PR has checks and every one passed (skipped and neutral pass), "failing" when
    one failed, else "open": nothing failed but the result isn't final (no checks, or one pending), or GitHub still
    reports the checks of another commit than the fetched origin/<branch>, as it can just after an update."""
    pr = gh_json("pr", "view", str(job["pr"]), "--json", "headRefOid,statusCheckRollup")
    if pr["headRefOid"] != git(job, "rev-parse", f"origin/{job['branch']}").stdout.strip():
        return "open"
    rollup = pr["statusCheckRollup"] or []
    # A check run has status and conclusion; a commit status has only state.
    results = [(c.get("conclusion") or c.get("state") or "").upper() for c in rollup]
    pending = [(c.get("status") or "COMPLETED").upper() != "COMPLETED" or r in {"PENDING", "EXPECTED"}
               for c, r in zip(rollup, results)]
    if any(r not in {"SUCCESS", "SKIPPED", "NEUTRAL"} and not p for r, p in zip(results, pending)):
        return "failing"
    return "green" if rollup and not any(pending) else "open"


def refuse_listed_paths(job):
    """Refuse a branch that changes a file on protected_paths or escalate_paths at HEAD."""
    hits = path_matches(job)
    require(not hits, f"protected_paths or escalate_paths match {', '.join(hits)}: the owner merges this PR")


def cmd_merge(job):
    """The only place the factory merges a PR (ADR 6). Off unless the owner enables auto_merge. In order: the stage and
    config checks, the fetch, the paths, a failing check, then origin's clean base merges and the paths again. A branch
    behind the base then refuses, after its conflict round or GitHub's update. Then reviewed_head sends unseen code to
    the owner, and the merge needs HEAD on origin and green checks."""
    require(job["stage"] == "approved", f"{job['id']} is in {job['stage']}, not approved")
    require((CONFIG.get("auto_merge") or {}).get("enabled") is True, "auto_merge.enabled isn't true in config.json")
    require(CONFIG.get("escalate_paths"), "escalate_paths is missing or empty in config.json")
    git(job, "fetch", "origin", BASE, job["branch"])
    refuse_listed_paths(job)
    state = checks_state(job)
    require(state != "failing", f"PR #{job['pr']} has a failing check")
    take_origins_merges(job)
    refuse_listed_paths(job)  # again: a base that renamed a file moves the branch's change of it to the new path
    if not is_ancestor(job, f"origin/{BASE}", "HEAD"):
        if branch_conflicts(job):
            job = advance_and_save(job, "build")
            raise Refused(f"{job['branch']} conflicts with origin/{BASE}, so round {job['round']} started for the "
                          "builder to resolve it; nothing was merged")
        pushed_refusal(job)
        gh("pr", "update-branch", str(job["pr"]))
        raise Refused(f"PR #{job['pr']} was behind {BASE}, so GitHub updated its branch; nothing was merged: run "
                      "`job merge` again when its checks are green")
    unseen = reviewed_head(job)
    if unseen:
        hand_to_owner(job, f"{unseen} The owner's feedback starts a round in which every reviewer runs.")
    pushed_refusal(job)
    require(state == "green", f"PR #{job['pr']} has no checks yet, or one is still pending")
    gh("pr", "merge", str(job["pr"]), "--merge", "--match-head-commit", git(job, "rev-parse", "HEAD").stdout.strip())
    job["merged_by"] = "factory"
    save(job)
    save(advance(sync(job), "merged"))
    try:  # the merge is final: a failed comment must not undo the record of it
        comment("pr", job["pr"], "### Factory: merged\n\nThe factory merged this PR under `auto_merge`.")
    except Refused as e:
        print(f"job: merged, but the PR comment failed: {e}", file=sys.stderr)
    print(f"{job['id']}: merged")


def cmd_route(job_ref):
    """Record the agent set that config.json's routing and surface_reviewers give intake's risk and surfaces."""
    job = sync(resolve(job_ref))
    intake = job["intake"]
    require(intake, f"{job['id']} has no intake.md")
    routing, by_surface = CONFIG["routing"], CONFIG["surface_reviewers"]
    risk = routing.get(intake["risk"])
    require(risk, f"risk {intake['risk']!r} isn't in config.json routing ({', '.join(routing)})")
    reviewers = dict(risk)
    for surface in intake["surfaces"]:
        if surface == "ui" and not CONFIG["frontend"]:
            continue  # ux and ui reviewers run only in a project with a frontend
        extra = by_surface.get(surface)
        require(extra is not None,
                f"surface {surface!r} isn't in config.json surface_reviewers ({', '.join(by_surface)})")
        reviewers.update(extra)
    require(job["stage"] == "intake" and intake.get("decision") == "ACCEPT",
            f"{job['id']}: route only an intake job that intake ACCEPTed")
    job["agents"] = {"reviewers": reviewers}
    save(job)
    print(f"{job['id']}: reviewers " + ", ".join(f"{k} {v}" for k, v in reviewers.items()))


def cmd_summary(args):
    jobs = [resolve(a) for a in args] if args else all_jobs()
    rows = [("job", "issue", "stage", "round", "pr", "merged_by", "cost", "time")]
    for j in jobs:
        sync(j)  # for display only; the orchestrator owns the saved state
        rows.append((j["id"], f"#{j['issue']}", j["stage"], str(j["round"]),
                     f"#{j['pr']}" if j["pr"] else "-", j.get("merged_by") or "-", f"${j['cost_usd']:.2f}", elapsed(j)))
    widths = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
    for r in rows:
        print("  ".join(c.ljust(w) for c, w in zip(r, widths)).rstrip())
    print(f"total ${sum(j['cost_usd'] for j in jobs):.2f} (API-equivalent, factory agents only)")


def _set_all(jobs, archived, each=True):
    verb = "archived" if archived else "unarchived"
    for j in jobs:
        set_archived(j, archived)
        if each:
            print(f"{j['id']}: {verb}")
    print(f"{len(jobs)} job{'' if len(jobs) == 1 else 's'} {verb}")


def cmd_archive(refs, archived=True):
    """Archive, or unarchive, each named job. Every job is checked first: one unfinished job refuses the run
    and none is written. A job already in the asked state is skipped with a line saying so."""
    jobs = list({j["id"]: j for j in map(resolve, refs)}.values())
    for j in jobs:
        require_finished(j)
    todo = []
    for j in jobs:
        if ("archived" in j) == archived:
            print(f"{j['id']} is already {'archived' if archived else 'not archived'}: skipped")
        else:
            todo.append(j)
    _set_all(todo, archived)


def _ended_before(job, seconds):
    try:
        ended = datetime.fromisoformat(job["ended"].replace("Z", "+00:00")).timestamp()
    except (KeyError, TypeError, AttributeError, ValueError):
        return False
    return time.time() - ended > seconds


def cmd_archive_all(days=None):
    """Archive every merged or rejected job not archived yet, or with days, only those that ended more than
    days × 24 hours ago. A job whose ended is missing or doesn't parse is left alone."""
    require(days is None or (days.isascii() and days.isdigit()),
            f"--older-than {days!r}: expected a whole number of days, 0 or more")
    if days is None:
        jobs = _archivable()
    else:
        days = days.lstrip("0") or "0"
        # A count of 13 digits or more is older than any date, and int() refuses one of 4300 digits or more.
        jobs = _archivable(int(days)) if len(days) <= 12 else []
    _set_all(jobs, True)


def _archivable(days=None, skip_kept=False):
    """The merged or rejected jobs not archived yet, without a kept job when skip_kept, and with days, only those
    that ended more than days × 24 hours ago."""
    jobs = [j for j in all_jobs() if j["stage"] in TERMINAL and "archived" not in j
            and not (skip_kept and j.get("kept") is True)]
    return jobs if days is None else [j for j in jobs if _ended_before(j, days * 86400)]


def cmd_archive_auto():
    """Archive the merged or rejected jobs, not kept, that ended more than dashboard.archive_after_days days ago,
    and print only the count. A missing key or 0 does nothing, and any value but a whole number is refused."""
    dash = CONFIG.get("dashboard")
    days = dash.get("archive_after_days", 0) if isinstance(dash, dict) else 0
    require(isinstance(days, int) and not isinstance(days, bool) and days >= 0,
            f"dashboard.archive_after_days is {days!r}: set dashboard.archive_after_days to a whole number "
            "of days, 0 or more (0 turns auto-archive off), in factory/config.json")
    if days:
        _set_all(_archivable(days, skip_kept=True), True, each=False)
