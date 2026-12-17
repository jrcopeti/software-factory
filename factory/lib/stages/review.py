"""The review stage: its route and its moves on the verdicts."""

from lib.owners import start_prose, write_brief_add
from lib.reviews import (check_reviews_done, head_moved, malformed_reviews, missing_reviews, review_tags, review_target,
                         round_reviewers)
from lib.stages.shared import build_prompt, escalate, next_round
from lib.tools import require


def route(job):
    n = job["round"]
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


def move(job, to):
    if to == "needs-human" and (missing_reviews(job) or malformed_reviews(job)):
        missing, bad = missing_reviews(job), malformed_reviews(job)
        parts = ([f"missing reviews from: {', '.join(missing)}"] if missing else []) + \
                ([f"malformed reviews from: {'; '.join(f'{r} ({why})' for r, why in bad.items())}"] if bad else [])
        escalate(job, f"Round {job['round']} has {' and '.join(parts)}, after one resume and one respawn.")

    else:
        check_reviews_done(job)
        want = review_target(job)
        require(to == want, f"round {job['round']} of {job['round_limit']}: the reviews send the job to {want}")
        changes = [r for r, v in job["reviews"].items() if v == "CHANGES"]
        if to == "needs-human" and not review_tags(job, job["round"]):  # code pushed during review
            escalate(job, f"{head_moved(job)}: a commit reached the branch after the gate, so the reviews passed "
                          "code that was never gated. Give feedback to build it again, or reject the job.")
        elif to == "needs-human":
            escalate(job, f"Review rounds exhausted. Outstanding CHANGES in round-{job['round']}/ "
                          f"from: {', '.join(changes)}.")
        elif to in {"build", "prose"}:
            next_round(job)
        if to == "prose":
            start_prose(job, job["owners"]["prose"], "brief")
            write_brief_add(job)
