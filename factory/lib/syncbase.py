"""Bring a job's branch up to the base: resolve what conflicts by script, or hand it to the resolver."""

import fnmatch
import json
import re
import shlex
import sys
from pathlib import Path

from lib.config import BIN, CONFIG
from lib.conflicts import (BASE_MARKER, CLOSE_MARKER, OPEN_MARKER, Unresolvable, conflict_hunks, count_conflicted_lines,
                           count_marker_lines, fence, resolve_appends, resolve_rows, table_header)
from lib.reviews import head_moved
from lib.stages.machine import advance, hand_to_owner, route_next
from lib.stages.shared import origin_head, sync
from lib.store import check_conflicts, round_dir, save
from lib.tools import BASE, Refused, comment, git, require, run


RESOLVABLE = {"PLAN.md", "DEVLOG.md", "CHANGELOG.md"}
MARKER_LINE = re.compile(r"^(<<<<<<<|\|\|\|\|\|\|\||>>>>>>>)( |$)|^=======$")


class SmallConflict(Exception):
    """A conflict the script can't resolve but one resolver agent may; main exits 3."""


def conflicted_lines(job, files):
    """{file: conflicted lines} for the files of a merge that stopped on conflicts."""
    worktree = Path(job["worktree"])
    return {name: count_conflicted_lines((worktree / name).read_bytes().decode(errors="replace"))
            for name in files if (worktree / name).is_file() and not (worktree / name).is_symlink()}


def is_small_conflict(job, files, counts, base):
    """Whether one resolver agent may take this conflict instead of the owner."""
    patterns = CONFIG.get("protected_paths", []) + CONFIG.get("escalate_paths", [])
    if job["stage"] != "approved" or base in job.get("resolver_bases", []):
        return False
    if any(fnmatch.fnmatch(name, p) for name in files for p in patterns):
        return False
    if sorted(counts) != sorted(files) or not all(counts.values()) or sum(counts.values()) > check_conflicts()[0]:
        return False
    return all({"2", "3"} <= {l.split()[2] for l in git(job, "ls-files", "-u", "--", name).stdout.splitlines()}
               for name in files)


def resolve_conflicts(job, files):
    """Resolve each conflicted file in place and stage it. Returns {file: [resolved hunks]}.
    Raises Unresolvable, naming the cause, when any hunk or the result can't be trusted."""
    worktree = Path(job["worktree"])
    resolved = {}
    for name in files:
        if Path(name).name not in RESOLVABLE:
            raise Unresolvable(f"{name} conflicts and only {', '.join(sorted(RESOLVABLE))} resolve by script")
        stages = {l.split()[2] for l in git(job, "ls-files", "-u", "--", name).stdout.splitlines()}
        if not {"2", "3"} <= stages:
            raise Unresolvable(f"{name} was deleted or renamed on one side")
        require(not (worktree / name).is_symlink(), f"{name} is a symlink")
        git(job, "checkout", "--conflict=diff3", "--", name)
        text, hunks = [], []
        for part in conflict_hunks(name, (worktree / name).read_bytes().decode()):
            if part[0] == "text":
                text += part[1]
                continue
            _, ancestor, ours, theirs = part
            if Path(name).name == "PLAN.md":
                lines = resolve_rows(name, table_header(text), ancestor, ours, theirs)
            else:
                lines = resolve_appends(name, ancestor, ours, theirs)
            text += lines
            hunks.append(lines)
        if not hunks:
            raise Unresolvable(f"{name} conflicts without a text hunk to resolve")
        known = set()
        for ref in (f"origin/{BASE}", "HEAD"):
            shown = git(job, "show", f"{ref}:{name}", check=False)
            known |= {l.strip() for l in shown.stdout.splitlines()} if shown.returncode == 0 else set()
        for line in text:
            if MARKER_LINE.match(line.rstrip("\r\n")):
                raise Unresolvable(f"the result for {name} has a leftover conflict marker")
            if line.strip() and line.strip() not in known:
                raise Unresolvable(f"the result for {name} has a line that neither side has: {line.strip()!r}")
        (worktree / name).write_bytes("".join(text).encode())
        git(job, "add", "--", name)
        resolved[name] = hunks
    return resolved


def by_hand(job, *steps):
    """These git steps in the job's worktree as one shell line, for a refusal to print for the owner."""
    return " && ".join(f"git -C {shlex.quote(job['worktree'])} {step}" for step in steps)


def require_origins_commits(job):
    """Refuse a worktree that lacks commits its branch has on origin, such as a merge made on GitHub. Reads the
    fetched origin/<branch>. The owner takes them in by hand, because no factory agent made them, and never
    during a build round, which can't leave build with commits of the base."""
    branch, theirs = job["branch"], f"origin/{job['branch']}"
    if git(job, "merge-base", "--is-ancestor", theirs, "HEAD", check=False).returncode == 0:
        return
    lacks = f"{branch} on origin isn't the local HEAD: it has commits the worktree lacks"
    require(job["stage"] != "build",
            f"{lacks}, and build round {job['round']} can't take them in. The builder writes `STATUS: BLOCKED` in "
            f"build.md and names this as the reason. Once the job is needs-human, the owner runs "
            f"`job sync-base {job['issue']}`, which prints the command that takes them in, and then gives feedback, "
            "which starts a new round at the new head")
    behind = git(job, "merge-base", "--is-ancestor", "HEAD", theirs, check=False).returncode == 0
    require(not behind, f"{lacks}. Look at them, run `{by_hand(job, f'merge --ff-only {theirs}')}`, then try again")
    command = by_hand(job, f"merge --no-edit {theirs}", f"push origin HEAD:refs/heads/{branch}")
    raise Refused(f"{lacks}, and the worktree has commits that aren't on origin. Look at both, run `{command}`, which "
                  "keeps and pushes them all, then try again. If the merge conflicts, resolve and commit it, then run "
                  "the push")


def undo_merge(job, head):
    """Put the worktree, and a build job's round_head, back at the commit before the sync's merge."""
    git(job, "reset", "--hard", head)
    if job.pop("sync_from", None):
        job["round_head"] = head
        save(job)


def begin_round_at_head(job):
    """Start the build round at the sync's pushed merge, without the merge's gate result, which would otherwise
    stand in for the round's."""
    for name in ("checks.md", "checks.log"):
        (round_dir(job) / name).unlink(missing_ok=True)
    job["round_head"], job["gate"] = git(job, "rev-parse", "HEAD").stdout.strip(), None
    job.pop("sync_from", None)
    save(job)


def settle_interrupted_sync(job):
    """Finish a build sync that was cut off once origin held its merge, or undo one that was cut off before. Only
    while HEAD is still that merge or the commit before it. Keeps uncommitted changes, or refuses."""
    before, merge = job.get("sync_from"), job.get("round_head")
    if not before or git(job, "rev-parse", "HEAD").stdout.strip() not in (before, merge):
        return
    if origin_head(job) == merge:
        git(job, "reset", "--keep", merge)
        begin_round_at_head(job)
        return
    git(job, "reset", "--keep", before)
    job["round_head"] = job.pop("sync_from")
    save(job)


def sync_with_base(job):
    """Bring the branch up to origin/<base> with a merge commit, gate it, push it.
    Conflicts only in PLAN.md, DEVLOG.md or CHANGELOG.md resolve by script, with a PR comment
    listing the hunks. Returns True when it pushed. Refuses when the PR branch on origin isn't the local HEAD.
    A gate with no verdict (exit 2) runs once more; a second one, a gate FAIL and a failed push each reset to the
    pre-merge head. A clash or a gate FAIL goes to hand_to_owner; otherwise the job's stage doesn't change.
    When the branch holds code from after the round's gate, unreviewed is set to the round before the merge's gate
    runs, because that gate's checks.md hides the code from the next round's reviewer pick. An undone merge keeps it.
    A build job's round_head is the merge from before the gate on, with the commit before it in sync_from, so an
    interrupted sync can be settled. undo_merge puts both back."""
    git(job, "fetch", "origin", BASE, job["branch"])
    head = git(job, "rev-parse", "HEAD").stdout.strip()
    remote = git(job, "rev-parse", f"origin/{job['branch']}").stdout.strip()
    require_origins_commits(job)
    require(head == remote, f"{job['branch']} on origin ({remote[:7]}) isn't the local HEAD ({head[:7]}): "
                            "push or drop the local commits, then sync again")
    if git(job, "merge-base", "--is-ancestor", f"origin/{BASE}", "HEAD", check=False).returncode == 0:
        return False
    if git(job, "rev-parse", "-q", "--verify", "MERGE_HEAD", check=False).returncode != 0:
        require(not git(job, "status", "--porcelain", "--untracked-files=no").stdout.strip(),
                "the worktree has uncommitted changes, which undoing a failed merge would erase: commit and push "
                "them, or discard them, then sync again")
    ungated = job["stage"] != "build" and head_moved(job)  # read before the merge's gate writes checks.md
    resolved = {}
    if git(job, "merge", "--no-edit", f"origin/{BASE}", check=False).returncode != 0:
        why = f"Merging origin/{BASE} into {job['branch']} conflicts."
        files, counts = [], {}
        try:
            files = [f for f in git(job, "diff", "--name-only", "-z", "--diff-filter=U").stdout.split("\0") if f]
            if not files:
                raise Unresolvable("git reports no conflicted file")
            counts = conflicted_lines(job, files)  # before the script rewrites the files
            resolved = resolve_conflicts(job, files)
            git(job, "commit", "--no-edit")
        except (Unresolvable, Refused, UnicodeDecodeError) as e:  # not UTF-8: a person must look
            base = git(job, "rev-parse", f"origin/{BASE}").stdout.strip()
            small = not isinstance(e, UnicodeDecodeError) and is_small_conflict(job, files, counts, base)
            git(job, "merge", "--abort", check=False)
            if not small:
                hand_to_owner(job, f"{why} It can't be resolved by script: {e}")
            lines, (limit, model) = sum(counts.values()), check_conflicts()
            job["small_conflict"] = {"base": base, "head": head, "files": files, "lines": lines, "small_lines": limit}
            job["resolver_bases"] = job.get("resolver_bases", []) + [base]
            save(job)
            raise SmallConflict(f"SMALL-CONFLICT {job['id']} base={base} files={json.dumps(files)} "
                                f"lines={lines} small_lines={limit} model={model}")
    if ungated:  # saved first, so an interruption after the push can't lose it
        job["unreviewed"] = job["round"]
        save(job)
    if job["stage"] == "build":
        job["sync_from"], job["round_head"] = head, git(job, "rev-parse", "HEAD").stdout.strip()
        save(job)
    for _ in range(2):  # exit 2 is no verdict: run the gate once more
        gated = run([sys.executable, str(BIN / "gate"), job["id"]], check=False)
        if gated.returncode != 2:
            break
    else:
        undo_merge(job, head)
        raise Refused(f"The gate gave no verdict twice on the merge of origin/{BASE} into {job['branch']}, "
                      f"so it was undone: {gated.stderr.strip()}")
    if gated.returncode != 0:
        undo_merge(job, head)
        hand_to_owner(job, f"The gate failed after merging origin/{BASE} into {job['branch']}, so the merge was undone. "
                           f"See round-{job['round']}/checks.md.")
    try:
        git(job, "push", "origin", f"HEAD:refs/heads/{job['branch']}")
    except Refused:
        merge = git(job, "rev-parse", "HEAD").stdout.strip()
        git(job, "reset", "--hard", head)
        if origin_head(job) != merge:
            undo_merge(job, head)
            raise
        git(job, "reset", "--hard", merge)  # the push landed and only its reply was lost
    if resolved:
        body = "### Factory: conflicts resolved\n\nMerging the base conflicted; the script resolved these hunks, "
        body += "keeping both sides, and no reviewer ran.\n"
        for name, hunks in resolved.items():
            body += f"\n`{name}`\n" + "\n".join(f"\n{fence(h)}" for h in hunks) + "\n"
        try:  # the push is final: a failed comment must not undo it
            comment("pr", job["pr"], body)
        except Refused as e:
            print(f"job: pushed, but the PR comment failed: {e}", file=sys.stderr)
    return True


def require_synced(job):
    """Refuse a job whose PR branch on origin is behind the base, or ahead of the worktree the next round starts from.
    One with no PR or no branch there passes."""
    if not job["pr"] or not origin_head(job):
        return
    git(job, "fetch", "origin", BASE, job["branch"])
    behind = git(job, "merge-base", "--is-ancestor", f"origin/{BASE}", f"origin/{job['branch']}", check=False).returncode
    require(not behind, f"{job['branch']} is behind {BASE}: run `job sync-base {job['issue']}` first, then give the feedback")
    require_origins_commits(job)


def cmd_sync_base(job):
    """Merge the base into the branch of a job the owner will merge, or of a build job at its round's start,
    without merging the PR. The build round then begins at the merge, and still runs its own gate."""
    building = job["stage"] == "build"
    require(building or job["stage"] in {"approved", "needs-human"},
            f"{job['id']} is in {job['stage']}, not approved, needs-human or build")
    require(not building or job["round"] > 1, f"{job['id']} is in build round 1: sync-base takes a build job from round 2 on")
    require(job["worktree"] and Path(job["worktree"]).is_dir(), f"{job['id']} has no worktree")
    if not job["pr"]:
        refs = [job["branch"], BASE] if origin_head(job) else [BASE]  # origin's branch may hold a merge made on GitHub
        command = by_hand(job, f"fetch origin {' '.join(refs)}", *(f"merge --no-edit origin/{ref}" for ref in refs))
        raise Refused(f"{job['id']} has no PR, which sync-base needs. If its builder is blocked on something from {BASE}, "
                      "or on commits its branch has only on origin, then once the job is needs-human the owner looks "
                      f"at those commits and runs `{command}` before giving feedback. If a merge conflicts, resolve "
                      "and commit it, then run the rest")
    require(origin_head(job), f"{job['branch']} isn't on origin")
    if building:
        require(not job.get("fix"), f"{job['id']} is in a fix pass: sync-base takes a build job only at its round's start")
        settle_interrupted_sync(job)
        head = git(job, "rev-parse", "HEAD").stdout.strip()
        require(head == job.get("round_head"), f"HEAD ({head[:7]}) isn't the commit round {job['round']} began at: "
                                               "sync-base takes a build job only at its round's start")
    synced = sync_with_base(job)
    if synced and building:
        begin_round_at_head(job)
    if synced:
        print(f"{job['id']}: pushed {git(job, 'rev-parse', '--short', 'HEAD').stdout.strip()} to {job['branch']}")
    else:
        print(f"{job['id']}: up to date with {BASE}")


def resolve_refused(job, why):
    """Reset the worktree to the pre-merge head and hand the job to the owner."""
    head = job.pop("small_conflict")["head"]
    git(job, "reset", "--hard", head)
    hand_to_owner(job, f"The resolver's merge of origin/{BASE} was refused: {why}.")


def check_resolution(job, sc):
    """Why the merge commit at HEAD can't be accepted, or None."""
    parents = git(job, "rev-list", "--parents", "-n", "1", "HEAD").stdout.split()[1:]
    if parents != [sc["head"], sc["base"]]:
        return f"HEAD isn't a merge commit of {sc['base'][:7]} into {sc['head'][:7]}"
    files, worktree = sc["files"], Path(job["worktree"])
    # the merge git makes by itself, conflict markers included: the resolver may change only its conflicted files
    auto = git(job, "-c", "merge.conflictStyle=merge", "merge-tree", "--write-tree", *parents, check=False)
    require(auto.returncode in {0, 1}, f"git merge-tree failed: {auto.stderr.strip()}")
    tree = auto.stdout.split("\n")[0]
    changed = git(job, "diff", "--name-only", "-z", tree, "HEAD").stdout.split("\0")
    extra = [f for f in changed if f and f not in files]
    if extra:
        return f"it changes {', '.join(extra)}, which didn't conflict"
    for name in files:
        path = worktree / name
        if path.is_symlink() or not path.is_file():
            return f"{name} is a symlink or missing"
        lines = path.read_bytes().decode(errors="replace").splitlines()
        if any(m.match(l) for l in lines for m in (OPEN_MARKER, BASE_MARKER, CLOSE_MARKER)):  # a bare ======= can be content
            return f"{name} still has a conflict marker"
    n = 0  # lines the resolver changed beyond git's merge; removing its conflict markers is free
    for name in files:
        added, removed = git(job, "diff", "--numstat", "--no-renames", tree, "HEAD", "--", name).stdout.split("\t")[:2]
        if "-" in (added, removed):
            return f"{name} is a binary file"
        markers = count_marker_lines(git(job, "show", f"{tree}:{name}").stdout)
        n += int(added) + int(removed) - min(markers, int(removed))
    if n > sc["small_lines"]:
        return f"it changes {n} lines beyond git's merge in the conflicted files, over {sc['small_lines']}"
    return None


def cmd_resolve_check(job):
    """Accept or refuse the resolver agent's merge commit of a small conflict; an accepted one is gated, pushed and reviewed."""
    sc = job.get("small_conflict")
    resuming = job["stage"] == "gate" and sc and "merge" not in sc  # a gate that wrote no verdict last time
    require((job["stage"] == "approved" or resuming) and sc,
            f"{job['id']} has no small conflict waiting for its resolver")
    require(not git(job, "status", "--porcelain").stdout.strip(), "the worktree has uncommitted changes")
    if resuming:  # the merge commit was accepted and the round began at it
        require(git(job, "rev-parse", "HEAD").stdout.strip() == job["round_head"],
                f"HEAD isn't the merge commit {job['round_head'][:7]} resolve-check accepted: report it and stop")
    else:
        why = check_resolution(job, sc)
        if why:
            resolve_refused(job, why)
    git(job, "fetch", "origin", job["branch"])
    remote = git(job, "rev-parse", f"origin/{job['branch']}").stdout.strip()
    require(remote == sc["head"], f"{job['branch']} on origin ({remote[:7]}) isn't the head the conflict was found at ({sc['head'][:7]})")
    merge = git(job, "rev-parse", "HEAD").stdout.strip()
    if not resuming:
        sc["checked"] = merge
        job = sync(job)
        stage = route_next(job)[0]
        if stage == "prose":
            sc["merge"] = merge
            save(advance(job, stage))
            print(f"{job['id']}: merge {merge[:7]} fixes public prose; the job is in prose and the prose-writer "
                  "runs next")
            return
        save(advance(job, stage))
    passed = run([sys.executable, str(BIN / "gate"), job["id"]], check=False).returncode == 0
    job = sync(job)
    if not passed:
        sc["merge"] = merge  # the round began at the merge and the fix pass stays in it: the pick measures from head
        stage = route_next(job)[0]
        # no verdict for HEAD: job.json keeps small_conflict, so this command can run the gate again
        require(stage != "gate", f"the gate wrote no verdict for the merge commit {merge[:7]}; the job stays in gate: "
                                 f"fix what stopped the gate, then run `factory/bin/job resolve-check {job['id']}`")
        save(advance(job, stage))
        raise Refused(f"The gate failed on the merge commit {merge[:7]}; the job is {job['stage']}. See round-{job['round']}/checks.md.")
    git(job, "push", "origin", f"HEAD:refs/heads/{job['branch']}")
    sc["merge"] = merge
    save(advance(job, route_next(job)[0]))
    print(f"{job['id']}: pushed merge {merge[:7]} to {job['branch']}; review it, the merge commit only")
