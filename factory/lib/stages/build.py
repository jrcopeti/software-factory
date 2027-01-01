"""The build stage: its route, its moves and the checks before gate or prose."""

import re

from lib.config import JOBS
from lib.issue import epic_marker
from lib.owners import (check_owners_route, check_owners_state, prose_work, require_ticked, round_prose_files,
                        start_prose, write_brief_add)
from lib.paths import changed_paths, close_out_files, conflicts, is_regular, not_from_base, round_base
from lib.reports import first_line, read_bookkeeping, section, section_in, unfenced, verdict
from lib.reviews import fix_pin, fix_prompt, is_rerun, review_findings, start_rerun
from lib.stages.shared import (build_prompt, earlier_round_files, escalate, feedback_round, open_pr,
                               prose_prompt, pushed_refusal, written_this_round)
from lib.store import job_dir, round_dir
from lib.tools import BASE, Refused, ToolFailed, git, require


def route(job):
    n, jid, d = job["round"], job["id"], job_dir(job["id"])
    fix = job.get("fix")
    failed = [round_dir(job) / "checks.md"] if fix else []  # a fix pass's agent writes after the failed gate
    status = first_line(d / "build.md")
    earlier = [d / "spec.md", *d.glob("feedback-*.md"), *earlier_round_files(job, n), *failed]
    if (fix or status == "STATUS: BLOCKED") and not written_this_round(d / "build.md", earlier):
        status = None  # before the failed gate, or blocked in an earlier round; builder_ran, below, judges a READY
        # one, except in a fix pass, where READY with no commit is the round's one re-run
    if status == "STATUS: BLOCKED":
        return "needs-human", "none", "none"
    if "owners" not in job:
        return "build", "none", "none"  # route_next says why
    if status is None and fix:
        return "build", "builder", fix_prompt("build", n, fix["passes"], fix_pin(job, fix["head"])[1])
    if status is None or not (fix or builder_ran(job, earlier)):
        return "build", "builder", build_prompt(job, n)
    try:
        check_build_ready(job)
        if prose_work(job):
            return "prose", "prose-writer", prose_prompt(job, n)
        is_rerun(job, "build")
    except ToolFailed:
        raise
    except Refused as e:
        return "build", "builder", str(e)
    return "gate", f"factory/bin/gate {jid}", "none"


def move(job, to):
    d = job_dir(job["id"])
    if to in {"gate", "prose"}:
        prose = check_build_ready(job)
        if to == "gate":
            require(not prose_work(job), f"this round has prose work: advance {job['id']} prose")
            if is_rerun(job, "build"):
                start_rerun(job, "build")
        else:
            require(prose_work(job), f"no prose is needed this round: advance {job['id']} gate")
        if builds_branch(job) and not job["pr"]:  # else the PR comes from prose
            pr = open_pr(job)
            job["pr"], job["pr_url"] = pr["number"], pr["url"]
        if to == "prose":
            write_brief_add(job)
            start_prose(job, prose, "brief")

    else:  # → needs-human
        status = first_line(d / "build.md")
        require(status == "STATUS: BLOCKED", f"build.md starts with {status!r}, not STATUS: BLOCKED")
        escalate(job, "The builder is blocked:\n\n" + (section(d / "build.md", "Blocked") or "(no Blocked section)"))


def check_build_ready(job):
    """Whether a build may leave for gate or prose, read-only, reading the branch on origin with ls-remote;
    returns owners.prose. advance and the route both call it. Without builds_branch, no commit, push, PR or
    bookkeeping.md is needed, and the files the close-out writes aren't checked."""
    status = first_line(job_dir(job["id"]) / "build.md")
    require(status == "STATUS: READY", f"build.md starts with {status!r}, not STATUS: READY")
    require(not git(job, "status", "--porcelain").stdout.strip(), "the worktree has uncommitted changes")
    check_owners_state(job)
    base_refusal(job)  # before the push check, whose refusal would invite a forced push of a rewritten branch
    if builds_branch(job):
        require(int(git(job, "rev-list", "--count", f"origin/{BASE}..HEAD").stdout) > 0,
                f"{job['branch']} has no commits on top of origin/{BASE}")
        pushed_refusal(job)
        if not job["pr"]:
            open_pr(job)
    edited = round_prose_files(job)
    require(not edited, f"the round's commits change prose files ({', '.join(edited)}): the builder must not edit them, "
                        f"so pass the facts with `job brief-add {job['id']} <path> <fact>` instead")
    if builds_branch(job):
        check_records(job)
    require_ticked(job, "build.md", "build")
    if feedback_round(job, job["round"]) and not committed_this_round(job):
        log = section_in(unfenced((job_dir(job["id"]) / "build.md").read_text()), "Log") or ""
        require(re.search(rf"^### Round {job['round']}(?!\d)", log, re.M),
                f"build.md has no `### Round {job['round']}` under `## Log`: the builder must rewrite build.md for "
                "this round")
    return check_owners_route(job)


def check_records(job):
    """Refuse a round that changes a file only the close-out writes, and a bookkeeping.md the close-out can't record:
    missing, of another shape, or, for an epic step, with no Devlog item, an item with no bold label ending in a
    period, or no item labelled `**Checks.**`."""
    start = round_base(job)
    shared = not_from_base(job, start, close_out_files(changed_paths(job, f"{start}..HEAD")))
    require(not shared, f"the round's commits change {', '.join(shared)}, which only `job close-out` writes, after the "
                        "merge: undo the change in a new commit and put the text in bookkeeping.md")
    require(is_regular(JOBS, f"{job['id']}/bookkeeping.md"),
            "the job folder has no regular file bookkeeping.md: the builder must write it")
    try:
        devlog, _ = read_bookkeeping(job_dir(job["id"]) / "bookkeeping.md")
        marker = epic_marker(job)
    except ValueError as e:
        raise Refused(str(e)) from None
    if marker is None:
        return
    require(devlog, "the Devlog of bookkeeping.md is `None.`, but the issue is an epic step, which needs Devlog items")
    labels = []
    for n, item in enumerate(devlog, 1):
        label = re.match(r"- +\*\*(?! )((?:(?!\*\*).)+)\.\*\*", item)
        require(label, f"item {n} of the Devlog of bookkeeping.md doesn't start with a bold label ending in a period: "
                       "write it as `- **<Part>.** <text>`")
        labels.append(label[1])
    require("Checks" in labels, "the Devlog of bookkeeping.md has no item labelled `**Checks.**`: add "
                                "`- **Checks.** <what was run or tried, and what it showed>`")


def base_refusal(job):
    """Refuse a round in which the base came in, except by a merge git couldn't make alone: the commit it began at
    left the branch, a commit since then is on the base, or one has the same patch as one there, empty commits aside.
    Reads the local origin/<base>."""
    start, base = round_base(job), f"origin/{BASE}"
    if git(job, "merge-base", "--is-ancestor", start, "HEAD", check=False).returncode != 0:
        found = f"the branch no longer holds {start[:7]}, the commit this round began at, so its history was rewritten"
    else:
        merged = brought_in(job, start, base)
        picked = [l[2:] for l in git(job, "cherry", base, "HEAD", start).stdout.splitlines() if l.startswith("- ")
                  and git(job, "diff", "--quiet", f"{l[2:]}^", l[2:], check=False).returncode != 0]
        if merged:
            found = f"this round brought in {merged[:7]}, a commit of {base}"
        elif picked:
            found = f"this round's commit {picked[0][:7]} has the same patch as a commit of {base}"
        else:
            return
    raise Refused(f"{found}: a script merges {BASE} when the owner's feedback starts a round, and the builder merges it "
                  "only when its prompt says the base conflicts. Undo it if it isn't pushed yet. "
                  "If it is pushed, never force-push: write `STATUS: BLOCKED` in build.md and say what you need "
                  f"from {BASE}")


def brought_in(job, start, base):
    """A base commit new in start..HEAD that came in other than as the second parent of a two-parent merge that
    conflicts, or None."""
    commits = [line.split() for line in git(job, "rev-list", "--parents", f"{start}..HEAD").stdout.splitlines()]
    own = set(git(job, "rev-list", "HEAD", f"^{start}", f"^{base}").stdout.split())
    new = {c for c, *_ in commits} - own
    if commits and commits[0][0] in new:  # HEAD itself: a fast-forward
        return commits[0][0]
    for commit, *parents in commits:
        found = [p for p in parents if p in new] if commit in own else []
        if found and (len(parents) != 2 or found != parents[1:] or not conflicts(job, *parents)):
            return found[0]
    return None


def builds_branch(job):
    """Whether the build needs a pushed commit and an open PR: owners.build is set, or the builder committed this
    round anyway, so the gate never judges an unpushed HEAD."""
    return bool(job["owners"]["build"]) or committed_this_round(job)


def committed_this_round(job):
    return int(git(job, "rev-list", "--count", f"{round_base(job)}..HEAD").stdout) > 0


def builder_ran(job, earlier):
    """Whether this round's builder ran: a commit since the round began, or a READY build.md newer than every file in
    earlier that needs none: owners.build is empty, a feedback round has a no_change_reason, or each review at CHANGES
    is a code review that bookkeeping_answers or a mutant review that claims_answer."""
    if committed_this_round(job):
        return True
    b, n = job_dir(job["id"]) / "build.md", job["round"]
    check_owners_state(job)
    ready = first_line(b) == "STATUS: READY" and written_this_round(b, earlier)
    if not job["owners"]["build"]:
        return ready
    if feedback_round(job, n):
        return ready and no_change_reason(b.read_text())
    # Only these two reviews can be answered with no commit: one more at CHANGES, or with no verdict, needs the builder.
    reviews = {p: verdict(p) for p in earlier_round_files(job, n) if re.fullmatch(r"review-.*\.md", p.name)}
    asked = [p for p, v in reviews.items() if v == "CHANGES"]
    return (ready and bool(asked) and all(reviews.values())
            and all(p.name == "review-code.md" and bookkeeping_answers(job, p, earlier)
                    or p.name == "review-mutant.md" and claims_answer(b.read_text(), p) for p in asked))


def bookkeeping_answers(job, review, earlier):
    """Whether every finding of a code review, at least one, names bookkeeping.md, and that file is newer than every
    file in earlier."""
    findings = review_findings("code", review)
    return (bool(findings) and all("bookkeeping.md" in text for _, _, text in findings)
            and written_this_round(job_dir(job["id"]) / "bookkeeping.md", earlier))


def claims_answer(text, review):
    """Whether text, a build.md, has an equivalent claim for each finding of a mutant review, at least one, and every
    finding is `[build] [SURVIVED]`."""
    findings = review_findings("mutant", review)
    claims = re.findall(r"^\d+\. ", section_in(unfenced(text), "Equivalent claims") or "", re.M)
    return (all(re.match(r"\d+\. \[build\] \[SURVIVED\]", text) for _, _, text in findings)
            and len(claims) >= max(1, len(findings)))


def no_change_reason(text):
    """Whether text has a `## No change` section that says more than `None.` outside code fences."""
    kept = [line for line, same in zip(text.split("\n"), unfenced(text).split("\n")) if line == same]
    body = section_in("\n".join(kept), "No change") or ""
    return body.lower() not in {"", "none", "none."}
