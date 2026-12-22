"""The job files: the only module that reads and writes job.json and events.jsonl.
Locking, saving, the stage sets and the slot check."""

import fcntl
import json
import os
import re
from datetime import datetime, timezone

from lib.config import CONFIG, JOBS, MODEL_NAME

# lib.tools is imported inside the functions that use it: it indexes config keys as it is imported, and gate and
# preflight must run without them.

TRANSITIONS = {
    "intake": {"needs-info", "rejected", "spec"},
    "needs-info": {"intake", "rejected"},
    "spec": {"build"},
    "build": {"gate", "prose", "needs-human"},
    "prose": {"gate", "needs-human"},
    "gate": {"review", "build", "prose", "needs-human"},
    "review": {"approve", "build", "prose", "needs-human"},
    "approve": {"approved", "needs-human"},
    "approved": {"build", "rejected", "needs-human", "gate", "prose"},
    "needs-human": {"build", "prose", "rejected"},
}
TERMINAL = {"merged", "rejected"}
# Any unfinished job can move to merged once the owner merges its PR on GitHub.
# Parked jobs wait on the author or the owner and free the slot. An approved job
# waits on the owner's merge but keeps the slot (ADR 5). Agent time stops for both.
PARKED = {"needs-info", "needs-human"}
WAITING = PARKED | {"approved"}


def job_dir(job_id):
    return JOBS / job_id


def read(job_id):
    """A job.json, parsed without the lock. Raises OSError or ValueError on a file it can't read or parse."""
    return json.loads((job_dir(job_id) / "job.json").read_text())


_locks = {}


def has_job(job_id):
    """Whether the job's folder holds a job.json. Raises PermissionError when the folder can't be searched."""
    try:
        (job_dir(job_id) / "job.json").stat()
    except PermissionError:
        raise
    except OSError:  # absent, a stray file, a symlink loop
        return False
    return True


def _has_job_or_refuse(job_id):
    from lib.tools import Refused
    try:
        return has_job(job_id)
    except PermissionError:
        folder = f"factory/jobs/{job_id}"
        raise Refused(f"cannot search {folder}, so it can't tell whether that job is running: "
                      f"run chmod u+rwx {folder}") from None


# The keys `job queue`, `job summary` and `job archive` read without a default, and the types load() accepts.
_CORE_KEYS = {
    "id": (str,), "issue": (int,), "title": (str,), "stage": (str,), "round": (int,), "worktree": (str,),
    "pr": (int, type(None)), "cost_usd": (int, float), "started": (str,), "ended": (str, type(None)),
}


def load(job_id, lock=True):
    """Read a job, holding its lock until this process exits, or without the lock for a read-only command.
    Refuses a job.json it can't read or parse, that isn't a JSON object, that lacks a core key, has one of
    the wrong type, or whose id is not its folder name."""
    from lib.tools import Refused, die
    if not _has_job_or_refuse(job_id):
        die(f"no job {job_id}")
    if lock and job_id not in _locks:
        _locks[job_id] = open(job_dir(job_id) / ".lock", "w")
        fcntl.flock(_locks[job_id], fcntl.LOCK_EX)
    path = f"factory/jobs/{job_id}/job.json"
    fix = f"repair it or move factory/jobs/{job_id} out of factory/jobs/"
    try:
        job = read(job_id)
    except (OSError, ValueError, RecursionError):
        raise Refused(f"cannot read or parse {path}: {fix}") from None
    if not isinstance(job, dict):
        raise Refused(f"{path} is not a JSON object: {fix}")
    bad = []
    for key, types in _CORE_KEYS.items():
        if key not in job:
            bad.append(f"{key} missing")
        elif isinstance(job[key], bool) or not isinstance(job[key], types):
            bad.append(f"{key} wrong type")
        elif key == "id" and job[key] != job_id:
            bad.append("id not the folder name")
    if bad:
        raise Refused(f"{path} has bad keys ({', '.join(bad)}): {fix}")
    return job


_moves = []  # (job id, from, to, at) for each advance() move not saved yet


def record_move(job, old, new):
    """Queue a move for the next save to log, stamped with the current time."""
    _moves.append((job["id"], old, new, datetime.now(timezone.utc).isoformat(timespec="microseconds")
                   .replace("+00:00", "Z")))


def append_event(job_id, *events):
    """Append one events.jsonl line for each event, in one write. Raises OSError when it can't."""
    lines = "".join(json.dumps(event) + "\n" for event in events)
    with (job_dir(job_id) / "events.jsonl").open("ab+") as f:
        if f.seek(0, os.SEEK_END):
            f.seek(-1, os.SEEK_END)
            if f.read(1) != b"\n":  # a hand edit dropped the final newline
                lines = "\n" + lines
        f.write(lines.encode())


def save(job, *events):
    """Write job.tmp, append one events.jsonl line per queued move and per extra event, then replace job.json.
    A failed temp write refuses with job.json unchanged, no event appended and no temp file of its own left.
    A failed append refuses with job.json unchanged and no temp file."""
    from lib.tools import Refused
    path = job_dir(job["id"]) / "job.json"
    tmp = path.with_suffix(".tmp")  # load()'s exclusive lock serializes saves of a job, so no other save shares it
    try:
        tmp.write_text(json.dumps(job, indent=2) + "\n")
    except OSError as e:
        if tmp.is_file():
            tmp.unlink()
        raise Refused(f"could not write {tmp.name}, so job.json is unchanged: {e}")
    moves = [m for m in _moves if m[0] == job["id"]]
    lines = [{"at": at, "kind": "advance", "from": old, "to": new, "round": job["round"]}
             for _, old, new, at in moves] + list(events)
    if lines:
        try:
            append_event(job["id"], *lines)
        except OSError as e:
            tmp.unlink()
            what = "the move" if moves else "the change"
            raise Refused(f"could not log {what} to events.jsonl, so job.json is unchanged: {e}")
    for move in moves:
        _moves.remove(move)
    tmp.replace(path)


def require_finished(job):
    """Refuse a job whose stage is not merged or rejected, naming the job and its stage."""
    from lib.tools import require
    require(job["stage"] in TERMINAL, f"{job['id']} is in {job['stage']}: only a merged or rejected job can be "
                                      "archived or unarchived")


def set_archived(job, archived):
    """Set archived to the current time and remove kept, or remove archived and set kept, on a merged or rejected
    job, and log an archive or unarchive event with the same time. job.json and the event change together, and an
    unfinished job is refused."""
    from lib.tools import now
    require_finished(job)
    at = now()
    if archived:
        job["archived"] = at
        job.pop("kept", None)
    else:
        job.pop("archived", None)
        job["kept"] = True
    save(job, {"at": at, "kind": "archive" if archived else "unarchive"})


def read_events(job_id):
    """The parsed lines of a job's events.jsonl, in order, skipping any that don't parse."""
    path = job_dir(job_id) / "events.jsonl"
    events = []
    for raw in path.read_bytes().split(b"\n") if path.exists() else []:
        try:
            events.append(json.loads(raw))
        except (ValueError, RecursionError):  # some Pythons raise RecursionError on deep nesting
            continue
    return events


def last_move_into(job, stage):
    """The POSIX time of the last move into stage that events.jsonl records, or None.
    Refuses on a line that isn't an event, naming the file and the line."""
    from lib.tools import Refused
    path = job_dir(job["id"]) / "events.jsonl"
    times = []
    for i, raw in enumerate(path.read_bytes().split(b"\n") if path.exists() else [], 1):
        if not raw.strip():
            continue
        try:
            event = json.loads(raw.decode())
            if event.get("kind") == "advance" and event.get("to") == stage:
                times.append(datetime.fromisoformat(event["at"].replace("Z", "+00:00")).timestamp())
        except (ValueError, KeyError, TypeError, AttributeError):
            raise Refused(f"{path} line {i} is not an event: fix or remove that line")
    return times[-1] if times else None


def job_ids():
    """The sorted ids of the folders under JOBS that hold a job.json or can't be searched."""
    ids = []
    for p in sorted(JOBS.iterdir()) if JOBS.exists() else []:
        try:
            if has_job(p.name):
                ids.append(p.name)
        except PermissionError:
            ids.append(p.name)
    return ids


def all_jobs(lock=True):
    if not JOBS.exists():
        return []
    return [load(p.name, lock) for p in sorted(JOBS.iterdir()) if _has_job_or_refuse(p.name)]


def running(jobs):
    """Jobs holding the slot: every job not finished or parked. An approved job
    holds it until the owner merges, so the next job branches from a base that
    has it."""
    return [j for j in jobs if j["stage"] not in TERMINAL | PARKED]


def check_concurrency():
    from lib.tools import CONCURRENCY, require
    require(isinstance(CONCURRENCY, int) and not isinstance(CONCURRENCY, bool) and CONCURRENCY >= 1,
            f"concurrency must be a positive whole number (1 or more) in factory/config.json, not {CONCURRENCY!r}")


def check_conflicts():
    """Validate the optional conflicts block; returns (small_lines, model), defaults filled in."""
    from lib.tools import require
    block = CONFIG.get("conflicts", {})
    require(isinstance(block, dict), f"conflicts must be an object in factory/config.json, not {block!r}")
    small, model = block.get("small_lines", 20), block.get("model", "sonnet")
    require(isinstance(small, int) and not isinstance(small, bool) and small >= 1,
            f"conflicts.small_lines must be a positive whole number (1 or more) in factory/config.json, not {small!r}")
    require(isinstance(model, str) and MODEL_NAME.fullmatch(model),
            f"conflicts.model must be a model name (an alias the Agent tool takes: one word of letters, digits and . _ [ ] -, starting with a letter or digit) in factory/config.json, not {model!r}")
    return small, model


def require_slot(job_id):
    from lib.tools import CONCURRENCY, require
    check_concurrency()
    check_conflicts()
    busy = [j["id"] for j in running(all_jobs()) if j["id"] != job_id]
    require(len(busy) < CONCURRENCY,
            f"concurrency {CONCURRENCY} reached; running: {', '.join(busy)}")


STEP_NAME = re.compile(r"[A-Za-z]{3}-[0-9]+[A-Za-z]*")


def step_name(arg):
    """arg as an epic step name, prefix in capitals and number part in lowercase (`prw-8F` is `PRW-8f`),
    or None when arg doesn't have that ASCII shape."""
    if not (arg.isascii() and STEP_NAME.fullmatch(arg)):
        return None
    prefix, number = arg.split("-", 1)
    return f"{prefix.upper()}-{number.lower()}"


def issue_for_step(name):
    """The number of the one issue whose current GitHub title starts with `<name>-`. Stops on none or several."""
    from lib.tools import die, gh_json
    issues = gh_json("issue", "list", "--state", "all", "--search", f'"{name}" in:title', "--limit", "200",
                     "--json", "number,title")
    matches = [i for i in issues if i["title"].startswith(f"{name}-")]
    if not matches:
        die(f"no issue's title starts with {name}-")
    if len(matches) > 1:
        die(f"{len(matches)} issues' titles start with {name}-: "
            + ", ".join(f"#{i['number']} {i['title']}" for i in matches))
    return matches[0]["number"]


def resolve(arg, lock=True):
    """The job an issue number, a step name (`PRW-23`, either case) or a job id names. Stops on no job or several."""
    from lib.tools import die
    if arg.isascii() and arg.isdigit():
        number, named = int(arg), f"issue #{arg}"
    elif step_name(arg):
        number = issue_for_step(step_name(arg))
        named = f"{step_name(arg)} (issue #{number})"
    else:
        return load(arg, lock)
    matches = [j for j in all_jobs(lock) if j["issue"] == number]
    if not matches:
        die(f"no job for {named}")
    if len(matches) > 1:
        die(f"{len(matches)} jobs for {named}: " + ", ".join(j["id"] for j in matches))
    return matches[0]


def round_dir(job, n=None):
    return job_dir(job["id"]) / f"round-{n or job['round']}"
