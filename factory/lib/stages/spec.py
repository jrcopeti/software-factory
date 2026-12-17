"""The spec stage: its route and its move into build."""

from lib.owners import check_spec_brief, check_spec_criteria, spec_owners
from lib.stages.shared import next_round
from lib.tools import Refused, ToolFailed


def route(job):
    n = job["round"]
    try:
        owners = spec_owners(job)
        check_spec_brief(job, owners)
        check_spec_criteria(job, owners)
    except ToolFailed:
        raise
    except Refused as e:
        return "spec", "spec-writer", str(e)
    return "build", "builder", f"<header> Build round {n + 1}."


def move(job, to):
    owners = spec_owners(job)
    check_spec_brief(job, owners)
    check_spec_criteria(job, owners)
    job["owners"] = owners
    next_round(job)
