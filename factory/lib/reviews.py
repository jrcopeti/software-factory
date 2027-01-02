"""The review round: who reviews, what the reviews say, where the round goes next and the fix passes."""

import re

from lib import checkskey
from lib.config import CONFIG, FACTORY
from lib.paths import changed_paths, clean_base_merge, is_ancestor, matching, not_from_base, round_base
from lib.reports import header, reviewers, round_reviewers, section_in, unfenced, verdict
from lib.store import read_events, round_dir
from lib.tools import BASE, git, require


def has_tests(job):
    """Whether a path in owners.build or owners.prose, or one the branch changed against the base, matches
    test_paths. With test_paths missing or empty, no job has tests."""
    patterns = CONFIG.get("test_paths") or []
    owners = job.get("owners") or {}
    return bool(patterns) and bool(matching(owners.get("build", []) + owners.get("prose", [])
                                            + changed_paths(job, f"origin/{BASE}...HEAD"), patterns))


def pick_reviewers(job):
    """The reviewers for the round about to be reviewed, in routing order, as routed_pick picks them, except mutant:
    a job without tests (has_tests) never gets it, and a job with tests gets it whenever no earlier round has a
    review-mutant.md, else by routed_pick's rule, as the other reviewers do."""
    routed, picked = reviewers(job), routed_pick(job)
    if "mutant" not in routed:
        return picked
    if not has_tests(job):
        return [r for r in picked if r != "mutant"]
    if not any((round_dir(job, n) / "review-mutant.md").exists() for n in range(1, job["round"])):
        return [r for r in routed if r in picked or r == "mutant"]
    return picked


def routed_pick(job):
    """The reviewers for the round about to be reviewed, in routing order: every routed one in round 1 or when the
    round changed a file outside owners.prose that not_from_base keeps, or last round wrote no review, else spec
    plus each that said VERDICT: CHANGES last round, or every routed one when that leaves none. A file both sides
    changed, where a base merge kept the base's version, counts as a change of the round. A prose-only round also
    gets each reviewer last round picked (last_picked, or every routed one when job.json has none) whose review is
    missing or malformed. A resolver round (small_conflict.round) is measured from the head before the merge, counts
    the conflicted files too and keeps the older rule, where the base's version of a file doesn't count. A round
    that doesn't start at the commit last round's gate passed (code pushed during review, or a base merge made when the
    round started) gets every routed one."""
    routed, n = reviewers(job), job["round"]
    if n <= 1:
        return routed
    sc = job.get("small_conflict") or {}
    resolver = sc.get("round") == n  # the round began at a resolver's merge
    start = sc["head"] if resolver else round_base(job)
    gated = round_dir(job, n - 1) / "checks.md"
    if not gated.exists() or header(gated).get("COMMIT") != start:  # code reached the branch after last round's gate
        return routed
    prose = (job.get("owners") or {}).get("prose", [])
    paths = changed_paths(job, f"{start}..HEAD") + (sc["files"] if resolver else [])  # a conflict kept as the branch's
    if not_from_base(job, start, [p for p in paths if p not in prose], branch_side=not resolver):
        return routed
    last = round_dir(job, n - 1)
    if not any((last / f"review-{r}.md").exists() for r in routed):  # last round's code never reached review
        return routed
    picked_last = job.get("last_picked", routed)
    picked = [r for r in routed if r == "spec"
              or verdict(last / f"review-{r}.md") == "CHANGES"
              or r in picked_last and (not (last / f"review-{r}.md").exists()
                                       or review_problem(job, r, last / f"review-{r}.md"))]
    return picked or routed


def missing_reviews(job):
    rd = round_dir(job)
    return [r for r in round_reviewers(job) if not (rd / f"review-{r}.md").exists()]


def findings_heading(r):
    return "Caused by this change" if r == "adversarial" else "Findings"


def review_findings(r, path):
    """(number, tag or None, text) for each numbered finding under review-<r>.md's findings heading."""
    body = section_in(unfenced(path.read_text()), findings_heading(r)) or ""
    found = []
    for finding in re.split(r"^(?=\d+\. )", body, flags=re.M):
        if re.match(r"\d+\. ", finding):
            n, _, text = finding.partition(". ")
            tag = re.match(r"\[[^\]\s]*\]", text)
            found.append((n, tag.group(0) if tag else None, finding))
    return found


def review_tags(job, n):
    """The tags of the findings in round n's VERDICT: CHANGES reviews: the round's reviewers for the current round,
    every routed one for an earlier round, where a reviewer that wasn't picked wrote no file."""
    rd = round_dir(job, n)
    names = [] if not job["agents"] else round_reviewers(job) if n == job["round"] else reviewers(job)
    return {tag for r in names
            if verdict(rd / f"review-{r}.md") == "CHANGES"
            for _, tag, _ in review_findings(r, rd / f"review-{r}.md")}


def head_moved(job):
    """Why HEAD isn't the commit the round's checks.md gated, or None when it is."""
    checks = round_dir(job) / "checks.md"
    gated = header(checks).get("COMMIT") if checks.exists() else None
    if gated == git(job, "rev-parse", "HEAD").stdout.strip():
        return None
    return f"HEAD isn't the commit round {job['round']}'s checks.md gated ({(gated or 'none')[:7]})"


def reviewed_head(job):
    """Why HEAD may hold code no reviewer of the round saw, or None when the round's gate passed HEAD, or an ancestor
    of it with only clean merges of the base on top. Reads the local origin/<base>."""
    checks = round_dir(job) / "checks.md"
    fields = header(checks) if checks.exists() else {}
    gated = fields.get("COMMIT", "")
    known = re.fullmatch(r"[0-9a-f]{40}", gated)
    if known and fields.get("GATE") == "PASS" and is_ancestor(job, gated, "HEAD") and all(
            clean_base_merge(job, c)
            for c in git(job, "rev-list", "--first-parent", f"{gated}..HEAD").stdout.split()):
        return None
    return (f"HEAD isn't the commit round {job['round']}'s checks.md gated ({gated[:7] if known else 'none'}) with "
            "GATE: PASS, nor that commit with only clean merges of the base on top.")


def review_target(job):
    """Where a review round goes once every routed review is in and well-formed: approve when all pass on the
    gated commit, needs-human when all pass but HEAD moved after the gate. With findings, approve at the round
    limit, where the approver always escalates, else build for any [build] finding, else prose. The next round's
    pick names every reviewer when HEAD moved."""
    tags = review_tags(job, job["round"])
    if not tags:
        return "needs-human" if head_moved(job) else "approve"
    if job["round"] >= job["round_limit"]:
        return "approve"
    return "build" if "[build]" in tags else "prose"


def last_pass(job, f):
    """The commit of the last recorded checks.sh PASS under the current key that is an ancestor of f, not f itself
    (a gate can fail on a commit whose checks.sh passed), or None. A line that isn't such a record, or whose sha
    isn't 40 lowercase hex, is skipped."""
    key = checkskey.checks_key(FACTORY / "checks.sh", CONFIG)
    for event in reversed(read_events(job["id"])):
        if not (isinstance(event, dict) and event.get("kind") == "checks" and event.get("key") == key
                and type(event.get("exit")) is int and event["exit"] == 0):
            continue
        sha = event.get("sha")
        if isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{40}", sha) and sha != f and \
                git(job, "merge-base", "--is-ancestor", sha, f, check=False).returncode == 0:
            return sha
    return None


def fix_pin(job, f):
    """(stage, since) for a gate failure on commit f: prose when every file changed since the last recorded PASS
    (or the merge base) is in owners.prose, else build, including when nothing changed. Files that only a base merge
    changed don't count. since names that commit."""
    start = last_pass(job, f)
    since = f"{start[:7]}, the last recorded checks.sh pass" if start else None
    if not start:
        start = git(job, "merge-base", "HEAD", f"origin/{BASE}").stdout.strip()
        since = f"the merge base {start[:7]}"
    changed = not_from_base(job, start, changed_paths(job, f"{start}..{f}"), branch_side=True)
    prose = (job.get("owners") or {}).get("prose", [])
    return ("prose" if changed and all(p in prose for p in changed) else "build"), since


def max_fix_passes():
    """max_fix_passes from config.json, or a refusal naming the key when it isn't a positive whole number."""
    value = CONFIG.get("max_fix_passes")
    require(isinstance(value, int) and not isinstance(value, bool) and value >= 1,
            f"max_fix_passes must be a positive whole number (1 or more) in factory/config.json, not {value!r}"
            if "max_fix_passes" in CONFIG else "factory/config.json has no max_fix_passes: add it, a positive whole number")
    return value


def fix_target(job):
    """(stage, k, since) for a failed gate on HEAD: k is the fix pass it starts, the same one for a re-run of
    fix.head; needs-human past max_fix_passes, else the pin and the commit it compared against."""
    f, fix = git(job, "rev-parse", "HEAD").stdout.strip(), job.get("fix")
    k = (fix["passes"] if fix["head"] == f else fix["passes"] + 1) if fix else 1
    if k > max_fix_passes():
        return "needs-human", k, None
    stage, since = fix_pin(job, f)
    return stage, k, since


def fix_prompt(stage, n, k, since):
    """The builder's or prose-writer's prompt for fix pass k of round n, pinned on the files changed since since."""
    pinned = f" It is yours because of the files changed since {since}."
    if stage == "build":
        return (f"<header> Build round {n}, fix pass {k}. The gate failed: read round-{n}/checks.md and checks.log, "
                f"fix it, push, and update build.md.{pinned}")
    return (f"<header> Prose round {n}, fix pass {k}. The gate failed: read round-{n}/checks.md and checks.log, "
            f"fix it inside prose.files, run the failing test, push, and update prose.md.{pinned}")


def is_rerun(job, stage):
    """Whether a move to gate re-runs fix.head unchanged. Refuses it when stage (build or prose) already used
    its one re-run this round."""
    fix = job.get("fix")
    if not fix or git(job, "rev-parse", "HEAD").stdout.strip() != fix["head"]:
        return False
    require(stage not in fix["rerun"], f"HEAD is still {fix['head'][:7]}, the commit the gate failed on, and your "
                                       f"one re-run is used this round: commit a fix and push it, or write STATUS: "
                                       f"BLOCKED in {stage}.md")
    return True


def start_rerun(job, stage):
    """Record that stage (build or prose) used its one re-run this round, and set the failed checks.md and
    checks.log aside as checks-rerun.*, so the route runs the gate on the same commit."""
    job["fix"]["rerun"].append(stage)
    for ext in ("md", "log"):
        old = round_dir(job) / f"checks.{ext}"
        if old.exists():
            old.replace(round_dir(job) / f"checks-rerun.{ext}")


# The reviewers whose review needs a `## Where I ran` section, each with its other bullet form beside `- Ran:`.
WHERE_I_RAN = {"adversarial": "No test", "mutant": "No mutant"}


def review_problem(job, r, path):
    """Why review-<r>.md is malformed, or None: no verdict on the first line, an adversarial review with no
    `- Ran:` or `- No test:` line under `## Where I ran`, a mutant review with no `- Ran:` or `- No mutant:` line there,
    or a CHANGES review whose findings aren't each tagged [build] or [prose]."""
    v = verdict(path)
    if not v:
        return "no verdict on the first line"
    if r in WHERE_I_RAN:
        ran = section_in(unfenced(path.read_text()), "Where I ran")
        if ran is None:
            return "no `## Where I ran` section"
        # Up to three spaces of indent, as in Markdown: unfenced() indents fenced lines by four.
        if not re.search(rf"^ {{0,3}}- (Ran|{WHERE_I_RAN[r]}):", ran, re.M):
            return f"no `- Ran:` or `- {WHERE_I_RAN[r]}:` line under `## Where I ran`"
    if v == "PASS":
        return None
    findings = review_findings(r, path)
    if not findings:
        return f"no tagged finding under `## {findings_heading(r)}`"
    prose = (job.get("owners") or {}).get("prose", [])
    for n, tag, finding in findings:
        if tag not in ("[build]", "[prose]"):
            return f"finding {n} has tag {tag or 'none'}, not [build] or [prose]"
        if tag == "[prose]" and not any(p in finding for p in prose):
            files = ", ".join(prose) if prose else "it is empty"
            return f"[prose] finding {n} names no file in owners.prose ({files})"
    return None


def malformed_reviews(job):
    """Each malformed review in the round, with its reason."""
    rd = round_dir(job)
    found = {r: review_problem(job, r, rd / f"review-{r}.md") for r in round_reviewers(job)
             if (rd / f"review-{r}.md").exists()}
    return {r: why for r, why in found.items() if why}


def check_reviews_done(job):
    missing = missing_reviews(job)
    require(not missing, f"round {job['round']} is missing reviews from: {', '.join(missing)}")
    bad = malformed_reviews(job)
    require(not bad, "malformed reviews: " + ", ".join(f"review-{r}.md: {why}" for r, why in bad.items()))
