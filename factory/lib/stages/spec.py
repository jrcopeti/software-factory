"""The spec stage: its route and its move into build."""

from lib.brain import check_brain_context
from lib.owners import check_spec_brief, check_spec_criteria, spec_owners
from lib.stages.shared import next_round
from lib.store import job_dir
from lib.tools import Refused, ToolFailed


def route(job):
    n = job["round"]
    if not (job_dir(job["id"]) / "spec.md").exists():
        return "spec", "spec-writer", "<header>"
    try:
        owners = spec_owners(job)
        check_spec_brief(job, owners)
        check_spec_criteria(job, owners)
        check_brain_context(job)
    except ToolFailed:
        raise
    except Refused as e:
        return "spec", "spec-writer", str(e)
    return "build", "builder", f"<header> Build round {n + 1}."


def move(job, to):
    owners = spec_owners(job)
    check_spec_brief(job, owners)
    check_spec_criteria(job, owners)
    context = check_brain_context(job)
    if context is not None:
        job["brain"]["applies"] = context[0]
    job["owners"] = owners
    next_round(job)
