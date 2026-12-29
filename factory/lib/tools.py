"""Helpers every part of job uses: the gh and git calls, the refusal errors and the config constants.

Also the issue and PR comment and label calls, with the leak check that guards a posted comment.
"""

import json
import subprocess
import sys
from datetime import datetime, timezone

from lib import leakcheck
from lib.config import CONFIG, MARKER, REPO

LABELS = CONFIG["labels"]
BASE = CONFIG["base_branch"]
CONCURRENCY = CONFIG["concurrency"]
BRANCH_TYPES = CONFIG["branch_types"]


class Refused(Exception):
    pass


class ToolFailed(Refused):
    """A gh or git command exited non-zero, or only the owner can fix the problem: an error, never a route."""


def die(msg):
    print(f"job: {msg}", file=sys.stderr)
    sys.exit(1)


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def run(cmd, cwd=REPO, check=True):
    res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if check and res.returncode != 0:
        raise ToolFailed(f"`{' '.join(cmd)}` failed: {(res.stderr or res.stdout).strip()}")
    return res


def gh(*args):
    return run(["gh", *args]).stdout


def gh_json(*args):
    return json.loads(gh(*args))


_operator = None


def operator():
    """The GitHub user running the factory. Its comments carry MARKER."""
    global _operator
    if _operator is None:
        _operator = gh("api", "user", "--jq", ".login").strip()
    return _operator


def quote(text):
    return "\n".join("> " + line for line in (text.strip() or "(empty)").splitlines())


def leak_refusal(body, what):
    """Refuse, with nothing posted, when `body` copies the brain (config.json `brain`)."""
    try:
        brain = leakcheck.load(CONFIG)
        hits = brain.matches(body, brain.base_runs(REPO, BASE)) if brain else []
    except leakcheck.LeakCheckError as e:
        raise Refused(f"the leak check could not run, so nothing was posted: {e}")
    if hits:
        raise Refused(f"nothing was posted: the {what} copies the brain: "
                      + "; ".join(f'{rel} ("{run}")' for rel, run in hits))


def comment(kind, number, body):
    """Post a factory comment, unless the body copies the brain (config.json `brain`): then post nothing and refuse."""
    leak_refusal(body, "comment")
    gh(kind, "comment", str(number), "--body", f"{MARKER}\n{body}")


def label(kind, number, add=None, remove=None):
    args = [kind, "edit", str(number)]
    if add:
        args += ["--add-label", add]
    if remove:
        args += ["--remove-label", remove]
    gh(*args)


def require(cond, msg):
    if not cond:
        raise Refused(msg)


def git(job, *args, check=True):
    return run(["git", *args], cwd=job["worktree"], check=check)


def pr_state(job):
    return gh_json("pr", "view", str(job["pr"]), "--json", "state")["state"]


def scan_refusal(cmd, name):
    """Run one scanner of the PR body. A scanner that is missing, can't run or exits non-zero is a refusal."""
    try:
        res = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)
    except OSError as e:
        raise Refused(f"{name} could not run, so nothing was posted: {e}")
    if res.returncode != 0:
        raise Refused(f"{name} refused the PR body (exit {res.returncode}), so nothing was posted: "
                      + (res.stderr or res.stdout).strip())
