"""What more than one stages module, or an outside caller, needs."""

import re
import shlex
from pathlib import Path

from lib.cost import cost_and_tokens
from lib.digest import write_digest
from lib.paths import MARKERS, clean_base_merge, conflicts, is_ancestor, is_regular, merged_base, round_base, unresolved
from lib.reports import header, verdict
from lib.reviews import round_reviewers
from lib.store import job_dir, round_dir
from lib.tools import BASE, Refused, gh, gh_json, git, pr_text_refusal, require

UNCOMMITTED = ("the worktree has uncommitted changes, which undoing a failed merge would erase: commit and push "
               "them, or discard them, then sync again")


class Unmarkable(Refused):
    """git can't mark a conflict with the base. `handover` tells the owner the same for a public comment: it holds no
    absolute path."""

    def __init__(self, msg, handover):
        super().__init__(msg)
        self.handover = handover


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
                p = rd / f"review-{r}.md"
                job["reviews"][r] = verdict(p) or ("invalid" if p.exists() else "pending")
    job["cost_usd"], job["tokens"] = cost_and_tokens(job)
    return job


def escalate(job, why):
    """Write the round's decision-<round>.md for an escalation the approver didn't make."""
    (job_dir(job["id"]) / f"decision-{job['round']}.md").write_text(f"ESCALATE\n\n## Why\n{why}\n")


def round_limit_reached(job):
    """The sentence that names the round's reviewers at CHANGES, in routing order, or "" when there is none."""
    changes = [r for r, v in job["reviews"].items() if v == "CHANGES"]
    return f"Round limit reached with CHANGES from: {', '.join(changes)}." if changes else ""


def approver_prompt(job):
    """The approver's prompt for the round, ending with round_limit_reached's sentence when there is one."""
    return f"<header> PR: #{job['pr']}. Final round: {job['round']}. {round_limit_reached(job)}".rstrip()


def next_round(job):
    job["last_picked"] = [r for r in (job.get("agents") or {}).get("reviewers", {}) if r in (job.get("reviews") or {})]
    job["round"] += 1
    job["round_head"] = git(job, "rev-parse", "HEAD").stdout.strip()
    write_digest(job)  # before the round's folder is made, so a refusal leaves none
    round_dir(job).mkdir(exist_ok=True)
    job["gate"] = None
    job["reviews"] = {}
    job.pop("fix", None)


def origin_head(job):
    """The branch's commit on origin, read with ls-remote and no fetch, or "" when origin has no such branch."""
    return (git(job, "ls-remote", "origin", f"refs/heads/{job['branch']}").stdout.split() or [""])[0]


def by_hand(job, *steps):
    """These git steps in the job's worktree as one shell line, for a refusal to print for the owner."""
    return git_steps(job["worktree"], *steps)


def git_steps(worktree, *steps):
    """These git steps in the worktree at this path as one shell line."""
    return " && ".join(f"git -C {shlex.quote(worktree)} {step}" for step in steps)


def require_origins_commits(job):
    """Refuse a worktree that lacks commits its branch has on origin, such as a merge made on GitHub. Reads the
    fetched origin/<branch>. The owner takes them in by hand, because no factory agent made them."""
    branch, theirs = job["branch"], f"origin/{job['branch']}"
    if git(job, "merge-base", "--is-ancestor", theirs, "HEAD", check=False).returncode == 0:
        return
    lacks = f"{branch} on origin isn't the local HEAD: it has commits the worktree lacks"
    later = "`job merge` then sends an approved job to needs-human if the round's gate never checked those commits"
    behind = git(job, "merge-base", "--is-ancestor", "HEAD", theirs, check=False).returncode == 0
    require(not behind, f"{lacks}. Look at them, run `{by_hand(job, f'merge --ff-only {theirs}')}`, then try again. {later}")
    merge, push = f"merge --no-edit {theirs}", f"push origin HEAD:refs/heads/{branch}"
    marked = unresolved(job)
    if marked:  # a push in the same command as the merge would put these markers on origin
        raise Refused(f"{lacks}, and the worktree has commits that aren't on origin. Look at both, run "
                      f"`{by_hand(job, merge)}`, which keeps them all. If the merge conflicts, resolve and commit it. An "
                      f"earlier try left conflict markers in {', '.join(marked)}. While any file still holds markers, "
                      "don't push: try again, and the next round's builder resolves them. Once you have resolved and "
                      f"committed them all, run `{by_hand(job, push)}`, then try again. {later}")
    command = by_hand(job, merge, push)
    raise Refused(f"{lacks}, and the worktree has commits that aren't on origin. Look at both, run `{command}`, which "
                  "keeps and pushes them all, then try again. If the merge conflicts, resolve and commit it, then run "
                  f"the push. {later}")


def take_origins_merges(job):
    """Fast-forward the worktree over the clean base merges only origin's branch has, such as GitHub's. Refuse any other
    commit it lacks, as require_origins_commits does. Reads the fetched origin/<branch> and origin/<base>."""
    theirs = f"origin/{job['branch']}"
    lacks = git(job, "rev-list", "--first-parent", f"HEAD..{theirs}").stdout.split()
    if lacks and is_ancestor(job, "HEAD", theirs) and all(clean_base_merge(job, c) for c in lacks):
        git(job, "merge", "--ff-only", theirs)
    require_origins_commits(job)


def fetch_tips(job):
    """Fetch the base, and the job's branch when origin has it. Returns whether origin has it."""
    pushed = bool(origin_head(job))
    git(job, "fetch", "origin", BASE, *([job["branch"]] if pushed else []))
    return pushed


def branch_conflicts(job):
    """Whether the branch conflicts with the newest base or holds markers of a conflict merge. Fetches first, and tests
    the branch on origin when the worktree is only behind it, as after a merge of the base made on GitHub."""
    theirs = f"origin/{job['branch']}"
    tip = theirs if fetch_tips(job) and is_ancestor(job, "HEAD", theirs) else "HEAD"
    return conflicts(job, tip, f"origin/{BASE}") or bool(unresolved(job, tip))


def take_base(job):
    """Bring the job's branch to the newest base for a round: take in the clean base merges only origin's branch has,
    merge the base, and push when origin has the branch. A conflict is committed with git's markers and not pushed.
    Any other failure refuses and undoes the merge. It runs no gate and saves nothing."""
    unfinished = git(job, "rev-parse", "-q", "--verify", "MERGE_HEAD", check=False).returncode == 0
    require(not unfinished and not git(job, "status", "--porcelain", "--untracked-files=no").stdout.strip(), UNCOMMITTED)
    base, pushed = f"origin/{BASE}", fetch_tips(job)
    if pushed:
        take_origins_merges(job)
    if is_ancestor(job, base, "HEAD"):
        return
    head = git(job, "rev-parse", "HEAD").stdout.strip()
    # with the owner's rerere on, git would replay an old resolution and leave no marker
    merged = git(job, "-c", "rerere.enabled=false", "merge", "--no-edit", base, check=False)
    if merged.returncode != 0:
        commit_conflict(job, (merged.stderr or merged.stdout).strip())
    elif pushed and not unresolved(job):  # markers from an earlier try stay off origin
        try:
            git(job, "push", "origin", f"HEAD:refs/heads/{job['branch']}")
        except Refused:
            git(job, "reset", "--hard", head)
            raise


def unmarkable(job, names):
    """The refusal of a conflict with the base that git can't mark in these files. It also names the files that hold
    markers from an earlier try, since the push it prints would publish them."""
    base, marked = f"origin/{BASE}", unresolved(job)
    resolve = "resolve the conflict" + (f" and the conflict markers an earlier try left in {', '.join(marked)}"
                                        if marked else "")

    def steps(worktree):
        return (f"`{git_steps(worktree, f'merge --no-edit {base}')}`, {resolve} and commit it, run "
                f"`{git_steps(worktree, 'push origin HEAD:refs/heads/' + job['branch'])}`, then")
    found = (f"{base} conflicts with {job['branch']} in a way git can't mark in the file, for example because it is "
             f"binary or one side deleted or renamed it: {', '.join(names)}.")
    return Unmarkable(f"{found} Run {steps(job['worktree'])} send the feedback again",
                      f"{found} From the main checkout, run {steps('.worktrees/' + job['id'])} give any feedback, which "
                      "starts the next round.")


def commit_conflict(job, said):
    """Commit the merge of the base that stopped on a conflict, with git's markers left in the files. Abort it and
    refuse when git can't mark a file, when a hook refuses the commit, or when the merge failed for another reason,
    which `said`, git's message, tells."""
    base, stages = f"origin/{BASE}", {}
    for entry in git(job, "ls-files", "-u", "-z").stdout.split("\0")[:-1]:
        info, name = entry.split("\t", 1)
        stages.setdefault(name, set()).add(info.split()[2])
    root = Path(job["worktree"])
    unmarked = [name for name, found in stages.items() if not {"2", "3"} <= found or not is_regular(root, name)
                or not MARKERS.search((root / name).read_bytes())]
    try:
        # git merge exits 1 for a conflict and for an untracked file in the way, which leaves no unmerged path
        require(stages and conflicts(job, "HEAD", base), f"merging {base} into {job['branch']} failed: {said}")
        if unmarked:
            raise unmarkable(job, unmarked)
        git(job, "commit", "-a", "--no-edit")
    except Refused:
        git(job, "merge", "--abort", check=False)  # a merge git refused to start leaves nothing to abort
        raise


def pushed_refusal(job):
    """Refuse when HEAD isn't the branch on origin, read with ls-remote instead of a fetch."""
    head = git(job, "rev-parse", "HEAD").stdout.strip()
    remote = origin_head(job)
    require(head == remote, f"{job['branch']} isn't pushed: local {head[:7]}, origin {remote[:7] or 'missing'}")


def open_prs(job):
    return gh_json("pr", "list", "--head", job["branch"], "--state", "open", "--json", "number,url")


def open_pr(job):
    """The one open PR from the job's branch, or refuse."""
    prs = open_prs(job)
    require(len(prs) == 1, f"expected one open PR from {job['branch']}, found {len(prs)}")
    return prs[0]


def create_pr(job, title, body):
    """Open the job's draft PR with this title and body and return it. A text a check refuses opens nothing."""
    pr_text_refusal(title, "PR title", "the PR title")
    pr_text_refusal(body, "PR body", "the PR body")
    gh("pr", "create", "--draft", "--base", BASE, "--head", job["branch"], f"--title={title}", f"--body={body}")
    return open_pr(job)


def earlier_round_files(job, n):
    """The files in round n-1's folder, none for round 1."""
    last = round_dir(job, n - 1) if n > 1 else None
    return [p for p in last.iterdir() if p.is_file()] if last and last.is_dir() else []


def written_this_round(path, earlier):
    """Whether path exists and was written after every existing file in earlier, the files that began the round."""
    return path.exists() and all(path.stat().st_mtime > p.stat().st_mtime for p in earlier if p.exists())


def feedback_round(job, n):
    """The newest feedback-*.md when it came after every file in round n-1, else None; never in round 1."""
    feedback = max(job_dir(job["id"]).glob("feedback-*.md"), key=lambda p: p.stat().st_mtime, default=None)
    files = earlier_round_files(job, n)
    return feedback if n > 1 and feedback and all(feedback.stat().st_mtime > p.stat().st_mtime for p in files) else None


def gate_failed_on(job, n, commit):
    """Whether round n's checks.md says GATE: FAIL for commit, a full sha."""
    checks = round_dir(job, n) / "checks.md"
    fields = header(checks) if checks.exists() else {}
    return fields.get("GATE") == "FAIL" and fields.get("COMMIT") == commit


def failed_start(job, n):
    """The sentence that ends a first prompt of round n when round n-1's gate failed on the commit round n began
    at, else ""."""
    if n == 1 or not gate_failed_on(job, n - 1, round_base(job)):
        return ""
    return (f" The gate failed on the commit this round began at: read round-{n - 1}/checks.md and checks.log, "
            "and fix what is yours to fix.")


def build_prompt(job, n):
    """The builder's prompt for round n, with what the round is for: the owner's feedback when it came after
    everything in round n-1, else round n-1's CHANGES reviews. Files with conflict markers add a sentence, and it
    ends with failed_start's. Reads the local origin/<base>."""
    prompt = f"<header> Build round {n}."
    marked = unresolved(job)
    conflict = (f" `job` merged {merged_base(job)[:7]} of origin/{BASE} and left conflict markers in "
                f"{', '.join(marked)}: resolve them by editing the files before the round's other work, and never run a "
                "merge.") if marked else ""
    if n == 1:
        return prompt + conflict
    files, feedback = earlier_round_files(job, n), feedback_round(job, n)
    if feedback:
        prompt += f" The user gave feedback: read {feedback.name} and address it, push, and update build.md for round {n}."
    elif any(verdict(p) == "CHANGES" for p in files if p.name.startswith("review-")):
        prompt += (f" Round {n - 1} reviews are in round-{n - 1}/. "
                   f"Address every VERDICT: CHANGES, push, and update build.md for round {n}.")
    return prompt + conflict + failed_start(job, n)


def prose_prompt(job, n):
    """The prose-writer's prompt for round n, with failed_start's sentence until it has written prose.md this round."""
    d = job_dir(job["id"])
    wrote = written_this_round(d / "prose.md", [*d.glob("feedback-*.md"), *earlier_round_files(job, n)])
    return f"<header> Prose round {n}." + ("" if wrote else failed_start(job, n))


def slugify(title):
    """A job id's slug: `PRW-23-one-decision-file` for a `<PREFIX>-<#>-<Name>` title, else four lowercase words."""
    step = re.fullmatch(r"([A-Z]{3})-([0-9]+[a-z]*)-(.*)", title, re.DOTALL)
    if step:
        return "-".join([step[1], step[2]] + re.findall(r"[a-z0-9]+", step[3].lower())[:3])
    words = re.findall(r"[a-z0-9]+", title.lower())[:4]
    return "-".join(words) or "issue"
