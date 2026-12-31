"""Helpers every part of job uses: the gh and git calls, the refusal errors and the config constants.

Also the issue and PR comment and label calls, the leak check that guards a posted comment, and the checks
that guard a PR's title and body and the text a close-out adds.
"""

import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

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


class TextRefused(Refused):
    """A check refused a text. `reason` says which one, fit for a public comment: it never holds the copied
    words, a brain file's name or a scanner's output. The message may hold all three, so print it only locally."""

    def __init__(self, msg, reason):
        super().__init__(msg)
        self.reason = reason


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
        hits = leakcheck.check(CONFIG, REPO, BASE, {what: body})
    except leakcheck.LeakCheckError as e:
        raise Refused(f"the leak check could not run, so nothing was posted: {e}")
    if hits:
        raise TextRefused(f"nothing was posted: the {what} copies the brain: "
                          + "; ".join(f'{rel} ("{run}")' for _, rel, run in hits),
                          f"the {what} copies a brain file")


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


def scan_refusal(cmd, name, what):
    """Run one scanner of a PR's title or body or a close-out's text, named by `what`. A scanner that is missing,
    can't run or exits non-zero is a refusal."""
    try:
        res = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)
    except OSError as e:
        raise Refused(f"{name} could not run, so nothing was posted: {e}")
    if res.returncode != 0:
        reason = f"{name} refused the {what}"
        raise TextRefused(f"{reason} (exit {res.returncode}), so nothing was posted: "
                          + (res.stderr or res.stdout).strip(), reason)


def pr_text_refusal(text, what, source):
    """Refuse, with nothing posted, a PR title or body or a close-out's text that hides text from a scanner, copies
    the brain, or fails gitleaks or private-values. `what` names the text and `source` where it came from."""
    for hidden, why in (("gitleaks:allow" in text.lower(), "a gitleaks:allow marker, which hides a line from the scan"),
                        (re.search(r" -{24} >8 -{24}$", text, re.M),
                         "a scissors line, which hides the text after it from private-values")):
        if hidden:
            raise TextRefused(f"{source} has {why}", f"the {what} has {why}")
    leak_refusal(text, what)
    # The copy goes in a temporary folder that is removed even on a refusal, since it may hold the flagged text.
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "pr-text.md"
        copy.write_text(text, encoding="utf-8")
        gitleaks = ["gitleaks", "dir", str(copy), "--no-banner", "--redact"]
        if (REPO / ".gitleaks.toml").exists():
            gitleaks += ["--config", str(REPO / ".gitleaks.toml")]
        scan_refusal(gitleaks, "gitleaks", what)
        scan_refusal([str(REPO / ".githooks" / "private-values"), "--message", str(copy)],
                     "the private-values check", what)
