"""The digest: the brain's rules that apply to a job, in full, and each note's passages under their roles."""

import re
import subprocess

from lib.brain import BRAIN_TIMEOUT, ROLES, brain_file_problem, brain_root, brain_warn, check_brain_context
from lib.store import job_dir
from lib.tools import Refused, ToolFailed, require

COMMIT = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
# A line's leading #s, when a space or the line's end follows. A lone \r starts a line too, as it does for read_text.
HEADING = re.compile(r"(?<![^\r\n])( {0,3}#+)(?=[ \r\n]|\Z)")


def brain_git(root, *args):
    return subprocess.run(["git", "-C", str(root), "--literal-pathspecs", *args], capture_output=True,
                          timeout=BRAIN_TIMEOUT)


def rule_text(root, commit, rel):
    """A rule's text, and whether it came from the live brain because the commit holds no regular file there."""
    problem = brain_file_problem(root, rel)
    require(problem in (None, "is not a regular file"), f"`{rel}` {problem}")
    entry = brain_git(root, "ls-tree", commit, "--", rel)
    require(entry.returncode == 0, f"git could not look up `{rel}` in that commit")
    live = not entry.stdout.startswith(b"100")  # the mode of a regular file, not of a symlink or a folder
    if live:
        require(problem is None, f"`{rel}` is in neither that commit nor the live brain")
        data = (root / rel).read_bytes()
    else:
        shown = brain_git(root, "show", f"{commit}:{rel}")
        require(shown.returncode == 0, f"git could not read `{rel}` in that commit")
        data = shown.stdout
    try:
        return data.decode("utf-8"), live
    except UnicodeDecodeError:
        raise Refused(f"`{rel}` is not valid UTF-8")


def digest_text(job):
    """The digest's text and the rules read from the live brain. Raises when the spec, the pin or the brain is bad."""
    applies, notes = check_brain_context(job)
    root = brain_root()
    require(root is not None, "no brain is set (brain.path in config.json is missing or null)")
    commit = job["brain"].get("commit")
    require(isinstance(commit, str) and COMMIT.fullmatch(commit), "that is not a full commit id")
    require(brain_git(root, "cat-file", "-e", f"{commit}^{{commit}}").returncode == 0,
            f"git can't read that commit in the brain {root}")
    parts, from_live = [f"DIGEST: brain {commit[:7]}", "## Every agent"], []
    for rel in applies:
        text, live = rule_text(root, commit, rel)
        parts += [f"### {rel}", HEADING.sub(r"\1###", text).removesuffix("\n")]
        if live:
            from_live.append(rel)
    if not applies:
        parts.append("None.")
    for role in ROLES:
        parts.append(f"## {role}")
        found = {rel: ["\n".join(lines) for _, roles, lines in blocks if role in roles]
                 for rel, blocks in notes.items()}
        for rel, passages in found.items():
            if passages:
                parts += [f"### {rel}", *passages]
        if not any(found.values()):
            parts.append("None.")
    return "\n\n".join(parts) + "\n", from_live


def write_digest(job):
    """Write digest.md for a job with a brain pin, at the start of the round in job["round"]. A problem refuses round
    1 for the owner. In a later round it only warns, and an existing digest.md stays as it was."""
    if "brain" not in job:
        return
    path = job_dir(job["id"]) / "digest.md"
    tmp = path.with_suffix(".tmp")
    commit = job["brain"].get("commit") if isinstance(job["brain"], dict) else None
    try:
        text, from_live = digest_text(job)
        try:
            tmp.write_text(text, encoding="utf-8", newline="")
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)
    except (Refused, OSError, ValueError, subprocess.SubprocessError) as e:
        problem = f"digest.md could not be written from the brain at the job's pinned commit {commit!r}: {e}"
        if job["round"] == 1:
            raise ToolFailed(f"{problem}. The owner must fix it: make the commit, and any file named here, readable "
                             "in the brain again, or delete the `brain` key from job.json to run the job without "
                             "the brain")
        brain_warn(f"{problem}; " + ("the job keeps the digest.md it has" if path.exists()
                                     else "the job has no digest.md"))
        return
    for rel in from_live:
        brain_warn(f"{rel} is not in the job's pinned commit {commit[:7]}; digest.md has the live brain's text")
