"""The brain: pinning it for a job, warning when it drifts and recording an added note."""

import subprocess
import sys
from pathlib import Path

from lib.config import CONFIG
from lib.paths import segments_match
from lib.store import save
from lib.tools import Refused, die


BRAIN_TIMEOUT = 30


def brain_warn(text):
    print(f"warn brain: {text}", file=sys.stderr)


def brain_root():
    """The configured brain directory, or None when no brain is set. Raises Refused when it is set but unreadable."""
    block = CONFIG.get("brain")
    if not isinstance(block, dict) or block.get("path") is None:
        return None
    path = block["path"]
    if not isinstance(path, str) or not path.startswith("~/"):
        raise Refused("brain.path must be a string starting with ~/")
    root = Path.home() / path[2:]
    if not root.is_dir():
        raise Refused(f"the brain {root} is not a directory")
    try:
        top = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-toplevel"], capture_output=True,
                             text=True, timeout=BRAIN_TIMEOUT)
    except (OSError, subprocess.SubprocessError):
        raise Refused(f"git could not read the brain {root}")
    if top.returncode != 0 or Path(top.stdout.strip()).resolve() != root.resolve():
        raise Refused(f"the brain {root} is not the root of a git checkout")
    return root


def brain_commit(root):
    try:
        head = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True,
                              timeout=BRAIN_TIMEOUT)
    except (OSError, subprocess.SubprocessError):
        raise Refused(f"git could not read the commit of the brain {root}")
    if head.returncode != 0 or not head.stdout.strip():
        raise Refused(f"git could not read the commit of the brain {root}")
    return head.stdout.strip()


def brain_file_problem(root, rel):
    """Why `rel` (relative to the brain) may not be recorded, or None: a symlink anywhere on the way, a path
    that resolves outside the brain, or not a regular file."""
    parts = Path(rel).parts
    if ".." in parts or Path(rel).is_absolute():
        return "is outside the brain"
    path = root
    for part in parts:
        path = path / part
        if path.is_symlink():
            return "is a symlink"
    if not path.resolve().is_relative_to(root.resolve()):
        return "is outside the brain"
    if not path.is_file():
        return "is not a regular file"
    return None


def pin_brain():
    """The brain's pin for a new job: its commit and the rules and index files, or None.
    A brain that is set but unreadable warns and gives no pin, so a half record never looks complete."""
    try:
        root = brain_root()
        if root is None:
            return None
        block = CONFIG["brain"]
        rules, index = block.get("rules"), block.get("index")
        if not isinstance(rules, list) or not all(isinstance(r, str) for r in rules) or not isinstance(index, str):
            raise Refused("brain.rules must be a list of globs and brain.index a string")
        commit = brain_commit(root)
    except Refused as e:
        brain_warn(f"{e}; the job has no brain pin")
        return None
    files = []
    try:
        for pattern in [*rules, index]:
            try:
                matches = sorted(root.glob(pattern))
            except (NotImplementedError, ValueError):
                matches = []
            if not matches:
                brain_warn(f"nothing in {root} matches {pattern}; skipped")
            for match in matches:
                rel = match.relative_to(root).as_posix()
                problem = brain_file_problem(root, rel)
                if problem == "is not a regular file" and not match.is_symlink():
                    continue  # a directory a glob matched
                if problem:
                    brain_warn(f"{rel} {problem}; skipped")
                elif rel not in files:
                    (root / rel).open("rb").close()  # an unreadable file raises OSError
                    files.append(rel)
    except OSError as e:
        brain_warn(f"{e}; the job has no brain pin")
        return None
    return {"commit": commit, "files": files, "added": []}


def brain_drift(job):
    """Warn when the live brain is not at the job's pin or has changes to tracked files."""
    pin = (job.get("brain") or {}).get("commit")
    if not pin:
        return
    try:
        root = brain_root()
        if root is None:
            return
        head = brain_commit(root)
        status = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"],
                                capture_output=True, text=True, timeout=BRAIN_TIMEOUT)
    except (Refused, OSError, subprocess.SubprocessError) as e:
        brain_warn(f"{e}; could not check the brain against the job's pin")
        return
    if head != pin:
        brain_warn(f"the brain is at {head[:7]}, not the job's pin {pin[:7]}; agents read the live brain")
    if status.returncode == 0 and status.stdout.strip():
        brain_warn("the brain has uncommitted changes to tracked files; agents read the live brain")


def cmd_brain_add(job, path):
    try:
        root = brain_root()
    except Refused as e:
        die(f"{e}; nothing recorded")
    if root is None:
        die("no brain is set (brain.path in config.json is missing or null)")
    block = CONFIG["brain"]
    context, limit = block.get("context"), block.get("max_context")
    if not isinstance(context, list) or not all(isinstance(c, str) for c in context) or type(limit) is not int:
        die("brain.context must be a list of globs and brain.max_context an integer")
    p = Path(path)
    if p.is_absolute():
        for base in (root, root.resolve()):
            if p.is_relative_to(base):
                p = p.relative_to(base)
                break
        else:
            die(f"{path} is outside the brain")
    rel = p.as_posix()
    problem = brain_file_problem(root, rel)
    if problem:
        die(f"{path} {problem}; nothing recorded")
    if not any(segments_match(rel, c) for c in context):
        die(f"{rel} matches no brain.context glob; nothing recorded")
    pin = job.get("brain")
    if not isinstance(pin, dict) or not isinstance(pin.get("commit"), str) or not isinstance(pin.get("added"), list):
        die(f"job {job['id']} has no brain pin in job.json; nothing recorded")
    added = pin["added"]
    if rel not in added:
        if len(added) >= limit:
            die(f"{rel} would make {len(added) + 1} added files, over brain.max_context ({limit}); nothing recorded")
        added.append(rel)
        save(job)
    print(f"{job['id']}: added {rel} at {pin['commit'][:12]}")
