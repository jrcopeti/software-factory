"""The paths a branch changed, matching paths against config.json patterns, whether a path is a regular file, and
whether git can merge two commits by itself, and which changed files hold conflict markers after a base merge."""

import fnmatch
import os
import re
import stat
import subprocess
from pathlib import PurePosixPath

from lib.config import CONFIG
from lib.tools import BASE, ToolFailed, git

CLOSE_OUT_FILES = ("docs/*/PLAN.md", "docs/*/DEVLOG.md", "CHANGELOG.md")
# The lines git puts around a conflict with the base. It adds `:<path>` when the two sides name the file differently.
MARKERS = re.compile(rb"^(?:<<<<<<< HEAD|>>>>>>> " + re.escape(f"origin/{BASE}").encode() + rb")(?:[:\r]|$)", re.M)
# The base's path for a file, from each closing line where git adds one.
BASE_PATH = re.compile(rb"^>>>>>>> " + re.escape(f"origin/{BASE}").encode() + rb":(.+?)\r?$", re.M)


def changed_paths(job, span):
    """Paths a git diff span adds, changes, deletes or renames, both paths of a rename or copy."""
    fields = git(job, "diff", "--name-status", "-z", span).stdout.split("\0")
    paths = []
    i = 0
    while i < len(fields) and fields[i]:
        count = 3 if fields[i][0] in "RC" else 2  # status, then one path, or two for R and C
        paths += [p for p in fields[i + 1:i + count] if p not in paths]
        i += count
    return paths


def matching(paths, patterns):
    return [p for p in paths if any(fnmatch.fnmatch(p, pat) for pat in patterns)]


def path_matches(job):
    """Files the branch added, changed, deleted or renamed that match protected_paths or escalate_paths."""
    patterns = CONFIG.get("protected_paths", []) + CONFIG.get("escalate_paths", [])
    return matching(changed_paths(job, f"origin/{BASE}...HEAD"), patterns)


def round_base(job):
    """The round's first HEAD: round_head, or the merge base for an older job."""
    return job.get("round_head") or git(job, "merge-base", "HEAD", f"origin/{BASE}").stdout.strip()


def not_from_base(job, start, paths, *, branch_side=False):
    """The paths, less each file a merge in start..HEAD brought in from a base commit: changed by the merge and by the
    base side since the merge base, untouched by the branch's own commits in the span, still at that commit's version.
    With branch_side, a file the merge's branch side changed since the merge base is never left out."""
    merges = [line.split() for line in git(job, "rev-list", "--merges", "--parents", f"{start}..HEAD").stdout.splitlines()]
    merged = [(sha, set(changed_paths(job, f"{m[1]}..{m[0]}")) & set(changed_paths(job, f"{m[1]}...{sha}"))
               - (set(changed_paths(job, f"{sha}...{m[1]}")) if branch_side else set()))
              for m in merges for sha in m[2:]
              if git(job, "merge-base", "--is-ancestor", sha, f"origin/{BASE}", check=False).returncode == 0]
    own = set(git(job, "log", "--no-merges", "--no-renames", "--name-only", "-z", "--format=", "HEAD", f"^{start}",
                  f"^origin/{BASE}").stdout.split("\0")) if merged else set()
    return [p for p in paths if p in own or not any(p in touched and git(job, "diff", "--quiet", sha, "HEAD", "--", p,
                                                    check=False).returncode == 0 for sha, touched in merged)]


def is_ancestor(job, commit, of):
    """Whether `of` holds commit."""
    return git(job, "merge-base", "--is-ancestor", commit, of, check=False).returncode == 0


def conflicts(job, ours, theirs):
    """Whether merging two commits conflicts, read-only. A merge git can't try raises ToolFailed."""
    res = git(job, "merge-tree", "--write-tree", ours, theirs, check=False)
    if res.returncode not in {0, 1}:
        raise ToolFailed(f"git merge-tree failed (it needs git 2.38 or newer): {(res.stderr or res.stdout).strip()}")
    return res.returncode == 1


def base_merges(job, commit):
    """The two parents of each merge of the base in the branch up to commit, newest first."""
    merges = [line.split()[1:] for line in git(job, "rev-list", "--merges", "--parents", commit,
                                               f"^origin/{BASE}").stdout.splitlines()]
    return [m for m in merges if len(m) == 2 and is_ancestor(job, m[1], f"origin/{BASE}")]


def merged_base(job, commit="HEAD"):
    """The newest base commit a merge brought into the branch up to commit. Another job's fetch doesn't move it."""
    return base_merges(job, commit)[0][1]


def read_blob(job, commit, name):
    """The bytes of a file at commit, or None when it isn't there. git() decodes text, which drops carriage returns and
    fails on other encodings."""
    res = subprocess.run(["git", "cat-file", "blob", f"{commit}:{name}"], cwd=job["worktree"], capture_output=True)
    return res.stdout if res.returncode == 0 else None


def unresolved(job, commit="HEAD"):
    """Every file the branch changed that holds one of git's conflict markers at commit, whether or not it conflicted,
    once the branch up to commit holds a merge of the base that conflicted. Else none."""
    if not any(conflicts(job, ours, theirs) for ours, theirs in base_merges(job, commit)):
        return []
    # three dots: a fetch that moves origin/<base> doesn't make a file only the base changed the branch's
    changed = changed_paths(job, f"origin/{BASE}...{commit}")
    return [name for name in sorted(changed) if MARKERS.search(read_blob(job, commit, name) or b"")]


def not_settled(job, start, paths):
    """The paths, less each that unresolved names at start and holds at HEAD the version of the base merged by then. A
    file that base doesn't have under its own name is read from the first path in git's markers at start that it has."""
    settled = set()
    for name in set(unresolved(job, start)) & set(paths):
        names = [name, *map(os.fsdecode, BASE_PATH.findall(read_blob(job, start, name)))]
        versions = [v for v in (read_blob(job, merged_base(job, start), n) for n in names) if v is not None]
        if read_blob(job, "HEAD", name) in versions[:1]:
            settled.add(name)
    return [p for p in paths if p not in settled]


def clean_base_merge(job, commit):
    """Whether commit is a merge of the base exactly as git makes it with no conflict. Reads the local origin/<base>."""
    parents = git(job, "rev-list", "--parents", "-n", "1", commit).stdout.split()[1:]
    if len(parents) != 2 or not is_ancestor(job, parents[1], f"origin/{BASE}"):
        return False
    res = git(job, "merge-tree", "--write-tree", *parents, check=False)
    return res.returncode == 0 and res.stdout.strip() == git(job, "rev-parse", f"{commit}^{{tree}}").stdout.strip()


def segments_match(rel, pattern):
    """fnmatch each path segment, so `*` never crosses a `/`."""
    a, b = rel.split("/"), pattern.split("/")
    return len(a) == len(b) and all(fnmatch.fnmatchcase(x, y) for x, y in zip(a, b))


def close_out_files(paths):
    """The paths that only `job close-out` writes, whatever prose_paths matches."""
    return [p for p in paths if any(segments_match(p, pattern) for pattern in CLOSE_OUT_FILES)]


def is_regular(root, name):
    """Whether name under root is a regular file with no symlink on the way to it."""
    path = root
    try:
        for part in PurePosixPath(name).parts:
            path = path / part
            mode = path.lstat().st_mode
            if stat.S_ISLNK(mode):
                return False
        return stat.S_ISREG(mode)
    except OSError:
        return False
