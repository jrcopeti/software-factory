"""The dashboard's board: every card worked out from the job folders, read-only, with no config."""

import json
import math
import re

from lib.reports import first_line, reviewers, round_reviewers, verdict

COLUMNS = [
    {"label": "Intake", "who": "intake", "stages": ["intake", "needs-info"], "cls": ""},
    {"label": "Spec", "who": "spec-writer", "stages": ["spec"], "cls": ""},
    {"label": "Build", "who": "builder · prose-writer · gate", "stages": ["build", "prose", "gate"], "cls": ""},
    {"label": "Review", "who": "routed reviewers", "stages": ["review"], "cls": ""},
    {"label": "Approve", "who": "approver", "stages": ["approve"], "cls": ""},
    {"label": "Owner", "who": "you merge or give feedback", "stages": ["approved", "needs-human"], "cls": "human"},
    {"label": "Done", "who": "merged · rejected", "stages": ["merged", "rejected"], "cls": "merged-col"},
]
LIVE = {"intake", "spec", "build", "prose", "gate", "review", "approve"}
OWNER = {"approved", "needs-human"}
# The stages where job.reviews holds the current round's pick.
PICKED = {"review", "approve", "approved", "needs-human", "merged"}
FLAGS = {"approved": "MERGE IT", "needs-human": "your call", "needs-info": "asked author", "rejected": "rejected"}
FIELDS = ("id", "title", "stage", "issue", "issue_url", "pr", "pr_url", "started", "ended")
ISSUE_URL = re.compile(r"^https://[^/]+/([^/]+/[^/]+)/issues/")
# The most rounds one card reads; a job.json with a higher round is a problem line, so a huge one can't hang a poll.
MAX_ROUNDS = 100


def board(jobs_dir):
    """The repo line, the problems, the seven columns with their job ids newest first, and one entry per job.
    A folder whose job.json can't be read, parsed or isn't an object, whose id an earlier folder has, or whose
    fields the card can't use, is one problem line and no entry."""
    folders = sorted(d for d in jobs_dir.iterdir() if d.is_dir()) if jobs_dir.is_dir() else []
    columns = [{**c, "stages": list(c["stages"]), "jobs": []} for c in COLUMNS]
    problems, jobs = [], []
    for folder in folders:
        try:
            job = json.loads((folder / "job.json").read_text(encoding="utf-8-sig"),
                             parse_int=number, parse_float=number, parse_constant=no_constant)
        except FileNotFoundError:
            continue
        except OSError as err:
            problems.append(f"Job {folder.name}: job.json can't be read ({err.strerror or err})")
            continue
        except (ValueError, RecursionError) as err:
            problems.append(f"Job {folder.name}: job.json is not valid JSON ({err})")
            continue
        if not isinstance(job, dict):
            problems.append(f"Job {folder.name}: job.json is not a JSON object")
            continue
        if job.get("id") in [j["id"] for j in jobs]:
            problems.append(f'Job {folder.name}: id "{job.get("id")}" is already used by another job folder')
            continue
        try:
            entry = card(folder, job)
        except Exception as err:
            problems.append(f"Job {folder.name}: job.json has a field the board can't use "
                            f"({type(err).__name__}: {err})")
            continue
        column = next((c for c in columns if c["label"] == entry["column"]), None)
        if column:
            column["jobs"].insert(0, entry["id"])
        else:
            problems.append(f'Job {entry["id"]} has unknown stage "{entry["stage"]}"')
        jobs.append(entry)
    return {"repo": repo(jobs_dir, jobs), "problems": problems, "columns": columns, "jobs": jobs}


def number(text):
    """A job.json number, refused beyond a float's range, which board.json can't carry."""
    if not math.isfinite(float(text)):
        raise ValueError(f"number {text[:20]} is out of range")
    return int(text) if text.lstrip("-").isdigit() else float(text)


def no_constant(name):
    raise ValueError(f"{name} is not a JSON number")


def card(folder, job):
    stage = job.get("stage")
    brain = job.get("brain") or {}
    last = job.get("round") or 0
    if last > MAX_ROUNDS:
        raise ValueError(f"round {last} is above {MAX_ROUNDS}")
    cost = float(job.get("cost_usd") or 0)
    if not math.isfinite(cost):
        raise ValueError("cost_usd is not a finite number")
    return {
        **{key: job.get(key) for key in FIELDS},
        "column": next((c["label"] for c in COLUMNS if stage in c["stages"]), None),
        "live": stage in LIVE,
        "owner": stage in OWNER,
        "flag": FLAGS.get(stage),
        "risk": (job.get("intake") or {}).get("risk"),
        "cost": cost,
        "brain": brain_line(brain) if brain.get("commit") else None,
        "builder": stage_badge(folder, stage, "build", "builder"),
        "prose": stage_badge(folder, stage, "prose", "prose"),
        "rounds": [round_entry(folder, job, n) for n in range(1, last + 1)],
        "resolvers": resolver_entries(folder, job),
    }


def brain_line(brain):
    paths = (brain.get("files") or []) + (brain.get("added") or [])
    used = "1 file used" if len(paths) == 1 else f"{len(paths)} files used"
    return {"line": f"brain @ {brain['commit'][:7]}, {used}", "paths": paths}


def gate_verdict(line):
    """A checks.md first line as PASS, CHANGES or FAIL, pending for a missing file, else invalid."""
    if line is None:
        return "pending"
    m = re.fullmatch(r"(?:VERDICT|GATE):\s*(PASS|CHANGES|FAIL)", line.strip())
    return m.group(1) if m else "invalid"


def line_of(path):
    """first_line, with bad bytes replaced as the page's decoder does, and a file that can't be read (a folder, say)
    read as an empty line, so one bad file costs one chip."""
    try:
        try:
            return first_line(path)
        except ValueError:
            return path.read_bytes().decode(errors="replace").split("\n", 1)[0].strip()
    except OSError:
        return ""


def review_verdict(path):
    try:
        if first_line(path) is None:
            return "pending"
        return verdict(path) or "invalid"
    except (OSError, ValueError):
        return "invalid"


def round_entry(folder, job, n):
    """A round's gate and, once the gate passed, each drawn reviewer's verdict. An earlier round leaves out a
    reviewer with no review file."""
    rd = folder / f"round-{n}"
    current = n == job.get("round")
    gate = gate_verdict(line_of(rd / "checks.md"))
    reviews = {}
    if gate == "PASS" and (job.get("agents") or {}).get("reviewers"):
        drawn = round_reviewers(job) if current and job.get("stage") in PICKED else reviewers(job)
        for r in drawn:
            v = review_verdict(rd / f"review-{r}.md")
            if current or v != "pending":
                reviews[r] = v
    return {"n": n, "current": current, "gate": gate, "reviews": reviews}


def stage_badge(folder, stage, own, label):
    """The builder or prose badge: running in its own stage, else its file's first line, or None with no file."""
    if stage == own:
        return {"label": label, "state": "run", "title": f"{label} working"}
    line = line_of(folder / f"{own}.md")
    if line is None:
        return None
    text = line or f"{own}.md empty"
    return {"label": label, "state": "PASS" if text == "STATUS: READY" else "bad", "title": text}


def resolver_entries(folder, job):
    """One entry per resolver attempt with a report, plus a running one for the last attempt of a small conflict."""
    bases = job.get("resolver_bases") or []
    entries = []
    for i in range(len(bases)):
        line = line_of(folder / f"resolver-{i + 1}.md")
        if line is None:
            if job.get("small_conflict") and i == len(bases) - 1:
                entries.append({"n": i + 1, "state": "run", "label": "resolver", "title": "resolver working"})
            continue
        text = line or "resolver report empty"
        entries.append({"n": i + 1, "state": "PASS" if text.startswith("RESOLVED ") else "bad",
                        "label": "RESOLVE: BLOCKED" if text.startswith("BLOCKED") else text, "title": text})
    return entries


def repo(jobs_dir, jobs):
    """config.json's name, read here so a broken config never stops the board, else the first issue_url's owner/name."""
    try:
        name = json.loads((jobs_dir.parent / "config.json").read_text()).get("name")
    except (OSError, ValueError, AttributeError, RecursionError):
        name = None
    if isinstance(name, str) and name.strip():
        return name.strip()
    m = next((m for j in jobs if isinstance(j["issue_url"], str) and (m := ISSUE_URL.match(j["issue_url"]))), None)
    return m.group(1) if m else ""
