"""The move and route every stage shares, over the stage modules."""

import re
import shutil
from pathlib import Path

from lib.brain import ROLES
from lib.config import REPO

from lib.owners import no_owners
from lib.reviews import malformed_reviews, missing_reviews
from lib.stages import approve, build, gate, intake, prose, review, spec, waiting
from lib.stages.shared import escalate, sync
from lib.store import TRANSITIONS, TERMINAL, WAITING, job_dir, save, last_move_into, record_move
from lib.tools import LABELS, comment, die, gh, gh_json, label, now, pr_state, require, run


STAGES = {
    "intake": intake,
    "needs-info": waiting,
    "spec": spec,
    "build": build,
    "prose": prose,
    "gate": gate,
    "review": review,
    "approve": approve,
    "approved": waiting,
    "needs-human": waiting,
}

# The builder's and the reviewers' scratch worktrees, at .worktrees/<job-id><suffix>, removed when the job ends.
SCRATCH_SUFFIXES = ("-mutant", "-adversarial", "-flips")


def require_legal(job, stage):
    old = job["stage"]
    require(stage in TRANSITIONS.get(old, set()) or (stage == "merged" and old not in TERMINAL),
            f"{job['id']}: {old} → {stage} is not a legal transition")


def advance(job, stage, why=None, heading="needs a human"):
    """Check and make one move, with its side effects. The CLI's `job advance` first checks the move is the one
    `job next` picks, or exempt (route_target). `job feedback`, `job reject`, `job queue`, `job merge`,
    `job resolve-check`, hand_to_owner and take_merged (`job queue`, `job close-out`) call this directly.
    `heading` is the title of the comment a move to needs-human posts."""
    old = job["stage"]
    require_legal(job, stage)
    require("owners" in job or old not in {"build", "prose", "gate", "review"} or stage in {"needs-human", "merged"},
            no_owners(job))
    d = job_dir(job["id"])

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

    else:
        stage = STAGES[old].move(job, stage) or stage  # a move that escalates returns the stage it entered

    if stage in {"needs-human", "approved"}:
        title = heading if stage == "needs-human" else "approved, the owner merges"
        decision = (d / f"decision-{job['round']}.md").read_text().split("\n", 1)[1].strip()
        body = f"### Factory: {title}\n\n{decision}"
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
    if stage in TERMINAL:
        remove_scratch(job)

    job["stage"] = stage
    job["ended"] = now() if stage in TERMINAL | WAITING else None
    record_move(job, old, stage)
    return job


def take_merged(job):
    """Move an unfinished job whose PR is merged on GitHub to merged and save it, with merged_by set to the owner
    unless the factory merged it. Returns the PR's state, or None for a finished job or one with no PR."""
    if job["stage"] in TERMINAL or not job["pr"]:
        return None
    state = pr_state(job)
    if state == "MERGED":
        job = advance(sync(job), "merged")
        if job.get("merged_by") != "factory":
            job["merged_by"] = "owner"
        save(job)
    return state


def remove_scratch(job):
    """Remove the job's scratch worktrees by exact path, then prune. A failure here never fails the move.
    A symlink is unlinked without git, which would follow it and remove the worktree it points to."""
    for suffix in SCRATCH_SUFFIXES:
        path = REPO / ".worktrees" / f"{job['id']}{suffix}"
        try:
            if path.is_symlink():
                path.unlink()
            elif path.exists():
                # A crash during `git worktree add` leaves it locked, and remove and prune skip a locked worktree.
                run(["git", "worktree", "unlock", str(path)], check=False)
                run(["git", "worktree", "remove", "--force", str(path)], check=False)
                if path.exists():
                    shutil.rmtree(path)
        except OSError:
            pass
    run(["git", "worktree", "prune"], check=False)


def route_next(job):
    """The stage a synced job should be next, what runs there and its one-line prompt: the only route.
    Reads files, git and gh; writes nothing, moves nothing, and never fetches: it reads origin with ls-remote.
    A gh or git failure raises ToolFailed, never a route.
    The `<header>` prompt of a digest reader ends with the sentence that tells it to read digest.md."""
    old = job["stage"]
    stage, agent, prompt = STAGES[old].route(job) if old in STAGES else (old, "none", "none")
    if "owners" not in job and job["stage"] in {"build", "prose", "gate", "review"} and stage != "needs-human":
        stage, agent, prompt = job["stage"], "none", no_owners(job)
    prompt = re.sub(r"\s*\n\s*", " ", prompt)
    readers = [name for name in agent.split(", ") if name in ROLES]
    has_digest = "brain" in job or (job_dir(job["id"]) / "digest.md").exists()  # round 1's is written after `job next`
    if readers and has_digest and prompt.startswith("<header>"):
        # The factory skill has two copies of this sentence, for the reviewer lines the orchestrator writes itself.
        prompt += (f' Before anything else, {", ".join(readers)}: read "## Every agent" and the section with your own '
                   "name in digest.md in the job folder, and no other agent ever opens that file.")
    return stage, agent, prompt


def exempt(job, stage):
    """Whether job's move to stage is one `job next` doesn't route (ADR 9). advance() still checks each one.
    The feedback move to prose isn't listed: only `job feedback` makes it, by calling advance() directly."""
    old = job["stage"]
    return any((
        stage == "merged",  # `advance <id> merged` from any open stage: needs the PR merged on GitHub
        # `advance <id> rejected`: needs rejection.md
        stage == "rejected" and old in {"needs-info", "needs-human", "approved"},
        # `advance <id> build`: needs a newer feedback file, or for an approved job a conflict with the base, which
        # starts a conflict round. Feedback to prose goes only through `job feedback`
        stage == "build" and old in {"needs-human", "approved"},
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
    require(stage == named or (old, stage) not in {("needs-human", "prose"), ("approved", "prose")},
            f"only `job feedback {jid}` moves a {old} job to prose{lines}")
    require(stage == named, f"{jid}: next picks {named}, not {stage}: run `job advance {jid}` "
                            f"or follow `job next {jid}`{lines}")
    return stage


def hand_to_owner(job, why, heading="needs a human"):
    """Send an approved job to needs-human, because the merge or its conflict round can't go ahead, and exit non-zero.
    `heading` is the title of its comment. A job already in needs-human stays there."""
    if job["stage"] != "needs-human":
        save(advance(sync(job), "needs-human", why=why, heading=heading))
    die(f"{job['id']}: {why} The job is needs-human; nothing was merged.")
