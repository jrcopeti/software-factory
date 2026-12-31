"""The dashboard's board: every card worked out from the job folders, read-only, with no config."""

import json
import math
import os
import re
from pathlib import Path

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
# A tuple, so `in` compares and a list or object stage in a bad job.json is just not done.
DONE = tuple(COLUMNS[-1]["stages"])
LIVE = {"intake", "spec", "build", "prose", "gate", "review", "approve"}
OWNER = {"approved", "needs-human"}
# The stages where job.reviews holds the current round's pick.
PICKED = {"review", "approve", "approved", "needs-human", "merged"}
FLAGS = {"approved": "MERGE IT", "needs-human": "your call", "needs-info": "asked author", "rejected": "rejected"}
FIELDS = ("id", "title", "stage", "issue", "issue_url", "pr", "pr_url", "started", "ended")
TOKENS = ("input", "output", "cache_write", "cache_read")
# The largest count the page reads exactly; a larger one could add up to a sum board.json can't carry.
MAX_COUNT = 2 ** 53 - 1
ISSUE_URL = re.compile(r"^https://[^/]+/([^/]+/[^/]+)/issues/")
# The most rounds one card reads; a job.json with a higher round is a problem line, so a huge one can't hang a poll.
MAX_ROUNDS = 100
ORDER = ["issue.md", "intake.md", "spec.md", "build.md", "prose.md", "decision.md", "rejection.md"]
ROUND_ORDER = ["checks", "review-code", "review-spec", "review-adversarial", "review-mutant", "review-security",
               "review-ux", "review-ui"]


def board(jobs_dir, answers=None, archive=False):
    """The repo line, the problems, the seven columns with their job ids newest first, one entry per job, the
    sum of the entries' token counts, and the number of archived jobs.
    The board view leaves out every job whose job.json has `archived`; the archive view lists only those, newest
    `ended` first, ties by id. A folder whose job.json can't be read, parsed or isn't an object, whose id an
    earlier folder has, or whose fields the card can't use, is one problem line and no entry. `answers` maps a
    PR number to its last `gh pr view` answer."""
    folders = job_folders(jobs_dir)
    columns = [{**c, "stages": list(c["stages"]), "jobs": []} for c in COLUMNS]
    problems, cards, jobs = [], [], []
    archived = 0
    for folder in folders:
        job, problem = read_job(folder)
        if problem:
            problems.append(problem)
        if job is None:
            continue
        if job.get("id") in [j["id"] for j in cards]:
            problems.append(f'Job {folder.name}: id "{job.get("id")}" is already used by another job folder')
            continue
        try:
            entry = card(folder, job, answers)
        except Exception as err:
            problems.append(f"Job {folder.name}: job.json has a field the board can't use "
                            f"({type(err).__name__}: {err})")
            continue
        cards.append(entry)
        column = next((c for c in columns if c["label"] == entry["column"]), None)
        if not column:
            problems.append(f'Job {entry["id"]} has unknown stage "{entry["stage"]}"')
        archived += "archived" in job
        if ("archived" in job) != archive:
            continue
        if column:
            column["jobs"].insert(0, entry["id"])
        jobs.append(entry)
    if archive:
        jobs.sort(key=lambda j: j["id"])
        # reverse keeps a stable sort's order, so ties stay by id, and "" puts a missing ended last
        jobs.sort(key=lambda j: j["ended"] if isinstance(j["ended"], str) else "", reverse=True)
        for column in columns:
            column["jobs"] = [j["id"] for j in jobs if j["column"] == column["label"]]
    total = sum(sum(j["tokens"].values()) for j in jobs if j["tokens"])
    return {"repo": repo(jobs_dir, cards), "problems": problems, "columns": columns, "jobs": jobs, "tokens": total,
            "archived": archived}


def job_folders(jobs_dir):
    """The folders in jobs_dir, sorted by name; none when it is not a folder."""
    return sorted(d for d in jobs_dir.iterdir() if d.is_dir()) if jobs_dir.is_dir() else []


def read_job(folder):
    """A folder's job.json as (job, None), or (None, its problem line); (None, None) when it has no job.json."""
    try:
        job = json.loads((folder / "job.json").read_text(encoding="utf-8-sig"),
                         parse_int=number, parse_float=number, parse_constant=no_constant)
    except FileNotFoundError:
        return None, None
    except OSError as err:
        return None, f"Job {folder.name}: job.json can't be read ({err.strerror or err})"
    except (ValueError, RecursionError) as err:
        return None, f"Job {folder.name}: job.json is not valid JSON ({err})"
    if not isinstance(job, dict):
        return None, f"Job {folder.name}: job.json is not a JSON object"
    return job, None


def job_folder(jobs_dir, job_id):
    """The folder in jobs_dir named exactly job_id, found by comparing names, never by joining a path; else None."""
    folders = jobs_dir.iterdir() if jobs_dir.is_dir() else []
    return next((d for d in folders if d.name == job_id and d.is_dir()), None)


def job_files(jobs_dir, job_id, answers=None):
    """The drawer's data for one job: its card, None when the board can't draw one, and its .md files in the
    drawer's order. None when job_id is not the name of a folder in jobs_dir. `answers` is as for board()."""
    folder = job_folder(jobs_dir, job_id)
    if folder is None:
        return None
    job, _ = read_job(folder)
    try:
        entry = card(folder, job, answers) if job is not None else None
    except Exception:
        entry = None
    files = [{"path": p, "group": file_group(p), "tone": tone(line_of(folder / p))}
             for p in sorted(md_files(folder), key=file_rank)]
    return {"card": entry, "files": files}


def pr_status(answer):
    """A `gh pr view --json state,mergeable,isDraft` answer as one word, or None for no answer or an unknown state."""
    if not isinstance(answer, dict):
        return None
    state = answer.get("state")
    if state == "MERGED":
        return "Merged"
    if state == "CLOSED":
        return "Closed"
    if state != "OPEN":
        return None
    if answer.get("isDraft") is True:
        return "Draft"
    mergeable = answer.get("mergeable")
    if mergeable == "MERGEABLE":
        return "Mergeable"
    if mergeable == "CONFLICTING":
        return "Conflict"
    return "Open"


def open_pr(job):
    """The job's PR number when it is a positive int and the job is not in Done, else None."""
    pr = job.get("pr")
    if type(pr) is int and pr > 0 and job.get("stage") not in DONE:
        return pr
    return None


def pr_numbers(jobs_dir):
    """The PR numbers of the jobs outside Done whose job.json reads as an object and whose pr is a positive int."""
    jobs = (read_job(folder)[0] for folder in job_folders(jobs_dir))
    return [pr for job in jobs if job is not None and (pr := open_pr(job)) is not None]


def md_files(folder):
    """Every .md file under the folder, as a path relative to it with / separators; symlinked folders not followed."""
    return [Path(root, name).relative_to(folder).as_posix()
            for root, _, names in os.walk(folder) for name in names if name.endswith(".md")]


def file_rank(path):
    """Stage files in ORDER, each decision-<r>.md just before decision.md, then the other top-level files, then the
    round files by round and ROUND_ORDER, ties by path."""
    if path in ORDER:
        return 0, ORDER.index(path), path
    m = re.fullmatch(r"decision-([0-9]+)\.md", path)
    if m:
        return 0, ORDER.index("decision.md") - 1 / (int(m.group(1)) + 1), path
    m = re.fullmatch(r"round-([0-9]+)/(.+)\.md", path)
    if m:
        name = m.group(2)
        return 2, int(m.group(1)) * 10 + (ROUND_ORDER.index(name) if name in ROUND_ORDER else -1), path
    return 1, 0, path  # intake-<k>.md, feedback-<k>.md, resolver-<k>.md


def file_group(path):
    """Job for a top-level file, else its first folder, with round-<n> read as Round <n>."""
    return re.sub(r"^round-", "Round ", path.split("/")[0]) if "/" in path else "Job"


def tone(line):
    """The colour of a file's first line: good, warn, stop or None."""
    line = line or ""
    if re.fullmatch(r"VERDICT:\s*PASS|GATE:\s*PASS|APPROVE|STATUS:\s*READY|DECISION:\s*ACCEPT|RESOLVED \S+", line):
        return "good"
    if re.fullmatch(r"VERDICT:\s*CHANGES|DECISION:\s*NEEDS-INFO", line):
        return "warn"
    m = re.fullmatch(r"RECHECK:\s*([0-9]+) follow-up, [0-9]+ skip,(?: [0-9]+ done,)? [0-9]+ not judged", line)
    if m:  # a report from before the done count was dropped still gets its colour
        return "warn" if m.group(1).strip("0") else "good"  # no int(): a count can be too long to convert
    if line.startswith("BLOCKED:") or re.fullmatch(
            r"ESCALATE|REJECTED|STATUS:\s*BLOCKED|GATE:\s*FAIL|DECISION:\s*REJECT", line):
        return "stop"
    return None


def number(text):
    """A job.json number, refused beyond a float's range, which board.json can't carry."""
    if not math.isfinite(float(text)):
        raise ValueError(f"number {text[:20]} is out of range")
    return int(text) if text.lstrip("-").isdigit() else float(text)


def no_constant(name):
    raise ValueError(f"{name} is not a JSON number")


def card(folder, job, answers=None):
    stage = job.get("stage")
    pr = open_pr(job)
    brain = job.get("brain") or {}
    last = job.get("round") or 0
    if last > MAX_ROUNDS:
        raise ValueError(f"round {last} is above {MAX_ROUNDS}")
    cost = float(job.get("cost_usd") or 0)
    if not math.isfinite(cost):
        raise ValueError("cost_usd is not a finite number")
    tokens = token_counts(job.get("tokens"))
    return {
        **{key: job.get(key) for key in FIELDS},
        "column": next((c["label"] for c in COLUMNS if stage in c["stages"]), None),
        "live": stage in LIVE,
        "owner": stage in OWNER,
        "flag": FLAGS.get(stage),
        "risk": (job.get("intake") or {}).get("risk"),
        "cost": cost,
        "tokens": tokens,
        "brain": brain_line(brain) if brain.get("commit") else None,
        "builder": stage_badge(folder, stage, "build", "builder"),
        "prose": stage_badge(folder, stage, "prose", "prose"),
        "rounds": [round_entry(folder, job, n) for n in range(1, last + 1)],
        "resolvers": resolver_entries(folder, job),
        "pr_status": pr_status((answers or {}).get(pr)) if pr is not None else None,
        "tour": tour(folder, job),
    }


def tour(folder, job):
    """The PR tour page's path under the dashboard's root when its file exists for the job's PR, in any stage, else
    None."""
    pr = job.get("pr")
    if type(pr) is int and pr > 0 and (folder / "pr-tour" / f"tour-{pr}.html").is_file():
        return f"jobs/{folder.name}/pr-tour/tour-{pr}.html"
    return None


def token_counts(value):
    """A job.json tokens value as its four counts, or None for none; anything but four whole counts from 0 to
    MAX_COUNT raises ValueError."""
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValueError("tokens is not an object")
    for key in TOKENS:
        if type(value.get(key)) is not int or not 0 <= value[key] <= MAX_COUNT:
            raise ValueError(f"tokens {key} is not a whole number from 0 to {MAX_COUNT}")
    return {key: value[key] for key in TOKENS}


def brain_line(brain):
    """A pin's card line: its commit, and the count of its applying rules and added notes once a spec is accepted. An
    applies or added that isn't a list of strings raises ValueError."""
    line = f"brain @ {brain['commit'][:7]}"
    if "applies" not in brain:
        return {"line": line}
    added = brain.get("added")
    used = {"applies": brain["applies"], "added": [] if added is None else added}
    for key, paths in used.items():
        if not isinstance(paths, list) or not all(isinstance(p, str) for p in paths):
            raise ValueError(f"brain {key} is not a list of strings")
    n = sum(map(len, used.values()))
    return {"line": f"{line}, 1 file used" if n == 1 else f"{line}, {n} files used"}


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
