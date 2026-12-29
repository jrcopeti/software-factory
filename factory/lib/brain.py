"""The brain: pinning it for a job, warning when it drifts, recording an added note and checking the spec's section."""

import re
import subprocess
import sys
import tempfile
from pathlib import Path

from lib.config import CONFIG
from lib.paths import segments_match
from lib.reports import unfenced
from lib.store import job_dir, save
from lib.tools import Refused, ToolFailed, die, require


BRAIN_TIMEOUT = 30
# The agents a passage in the spec's Brain context can be for. spec-writer.md lists the same names.
ROLES = ("builder", "prose-writer", "reviewer-code", "reviewer-spec", "reviewer-adversarial", "reviewer-mutant",
         "approver")
RULE_HEADINGS = ("### Rules that apply", "### Not for this job")
CONTEXT_HEADINGS = (*RULE_HEADINGS, "### Notes")
HEADINGS_SHOWN = ", ".join(f"`{h}`" for h in CONTEXT_HEADINGS)
RULE_ENTRY = re.compile(r"- `([^`]+)`:(.*)")
# What a path and a role look like. A message repeats an unknown one only when it has this form.
PATH_FORM, ROLE_FORM = re.compile(r"[!-~]+\.md"), re.compile(r"[a-z-]+")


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
    pin = job.get("brain")
    pin = pin.get("commit") if isinstance(pin, dict) else None
    if not pin or not isinstance(pin, str):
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
        brain_warn(f"the brain is at {head[:7]}, not the job's pin {pin[:7]}; only the spec-writer reads the live brain")
    if status.returncode == 0 and status.stdout.strip():
        brain_warn("the brain has uncommitted changes to tracked files; only the spec-writer reads the live brain")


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


def rules_match(index, rules):
    """Whether a rules glob matches the index's path, by the same Path.glob that pin_brain uses. The path is made in
    an empty temporary folder, so the live brain stays closed."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / index
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
        for pattern in rules:
            try:
                if path in Path(tmp).glob(pattern):
                    return True
            except (NotImplementedError, ValueError):
                continue  # pin_brain takes a glob Python refuses as one that matches nothing
    return False


def pinned_paths(pin):
    """The pin's rules files and its added notes. The index counts as a rules file only when a brain.rules glob
    matches it. A broken pin or config raises ToolFailed, so the owner sees it and not the spec-writer."""
    if not (isinstance(pin, dict) and all(isinstance(pin.get(k), list) and all(isinstance(p, str) for p in pin[k])
                                          for k in ("files", "added"))):
        raise ToolFailed("job.json has a malformed brain pin: it must be an object whose files and added are lists of "
                         "paths. The owner must repair it there, or delete the `brain` key to run the job without "
                         "the brain")
    block = CONFIG.get("brain")
    block = block if isinstance(block, dict) else {}
    rules, index = block.get("rules"), block.get("index")
    if not (isinstance(rules, list) and all(isinstance(r, str) for r in rules) and isinstance(index, str)):
        raise ToolFailed("the job has a brain pin, but in config.json brain.rules isn't a list of globs or brain.index "
                         "isn't a string: the owner must put them back")
    # The pin holds normalised paths, so an index written as ./list.md is compared in that form.
    return [f for f in pin["files"] if f != Path(index).as_posix() or rules_match(index, rules)], pin["added"]


def shown(name, n, form):
    """A name from line n for a message, or only the line when it hasn't the form, since it may be a note's text."""
    return f"`{name}` (line {n})" if form.fullmatch(name) else f"line {n}"


def stray(n):
    return (f"line {n} of spec.md doesn't fit the Brain context's shape: every line of a passage starts with `> `, "
            "and anything else is a heading, a list entry, a Roles line or `None.`")


def context_parts(text):
    """The (line number, line) pairs under each heading of the Brain context, blank lines left out."""
    # Split on newlines only, as the readers that cut the section do.
    lines = list(zip(text.split("\n"), unfenced(text).split("\n")))
    starts = [i for i, (_, kept) in enumerate(lines) if kept.startswith("## Brain context")]
    require(starts, "spec.md has no `## Brain context` section, but job.json has a brain pin")
    require(len(starts) == 1, "spec.md has more than one `## Brain context` section")
    require(lines[starts[0]][0].rstrip() == "## Brain context",
            f"line {starts[0] + 1} of spec.md must be exactly `## Brain context`")
    body = []
    for n, (line, kept) in enumerate(lines[starts[0] + 1:], starts[0] + 2):
        if kept.startswith("## "):
            # Only the template's next heading ends the section, so an unquoted `## ` line of a note can't.
            require(line.rstrip() == "## Requirements",
                    f"line {n} of spec.md ends the Brain context, but only `## Requirements` may come after it: "
                    "a passage line starts with `> `")
            break
        require(line == kept, f"line {n} of spec.md is in a code fence: the Brain context holds none")
        if line.strip():
            body.append((n, line.rstrip()))
    require([kept.rstrip() for _, kept in lines].count("## Requirements") == 1,
            "spec.md must have exactly one `## Requirements` heading, right after the Brain context")
    for n, line in body:
        require(not line.startswith("### ") or line in CONTEXT_HEADINGS,
                f"line {n} of spec.md is a `###` heading the Brain context doesn't have: it holds only "
                f"{HEADINGS_SHOWN}")
    found = [line for _, line in body if line in CONTEXT_HEADINGS]
    for h in CONTEXT_HEADINGS:
        require(h in found, f"the spec's Brain context has no `{h}` heading")
        require(found.count(h) == 1, f"the spec's Brain context has more than one `{h}` heading")
    require(found == list(CONTEXT_HEADINGS),
            f"the spec's Brain context headings are out of order: write {HEADINGS_SHOWN}")
    parts, part = {h: [] for h in CONTEXT_HEADINGS}, None
    for n, line in body:
        if line in parts:
            part = parts[line]
            continue
        require(part is not None, stray(n))
        part.append((n, line))
    for h, part in parts.items():
        require(part, f"`{h}` in the spec's Brain context has nothing under it: write `None.`")
        nones = [n for n, line in part if line == "None."]
        require(not nones or len(part) == 1, f"`{h}` in the spec's Brain context has `None.` beside other lines")
    return {h: [] if part[0][1] == "None." else part for h, part in parts.items()}


def check_rule_lists(parts, rules):
    """Each rules file is one entry with a reason across the two lists, and nothing else is. Returns the paths of
    the rules that apply, in the spec's order."""
    listed = {}  # path: [line number, whether it has a reason]
    for h in RULE_HEADINGS:
        for i, (n, line) in enumerate(parts[h]):
            entry = RULE_ENTRY.match(line)
            if not entry:
                # An indented line wraps the reason above it, unless it is a nested entry.
                require(i and line[0] in " \t" and not RULE_ENTRY.match(line.strip()), stray(n))
                listed[path][1] = True
                continue
            path = entry.group(1)
            require(path in rules, f"{shown(path, n, PATH_FORM)} in the spec's Brain context isn't one of "
                                   "the job's rules files")
            require(path not in listed, f"`{path}` (line {n}) is listed twice in the spec's Brain context")
            listed[path] = [n, bool(entry.group(2).strip())]
    for path, (n, has_reason) in listed.items():
        require(has_reason, f"`{path}` (line {n}) has no reason in the spec's Brain context")
    for path in rules:
        require(path in listed, f"the rules file `{path}` is listed under neither `{RULE_HEADINGS[0]}` nor "
                                f"`{RULE_HEADINGS[1]}` in the spec's Brain context")
    return [entry.group(1) for _, line in parts[RULE_HEADINGS[0]] if (entry := RULE_ENTRY.match(line))]


def check_notes(lines, added):
    """Each added note has one heading with blocks under it, each a line of known roles and a quoted passage.
    Returns each note's blocks by its path, in the spec's order."""
    notes = {}  # path: its blocks, each (line number of the Roles line, its roles, the passage's lines)
    for n, line in lines:
        if line.startswith("#### "):
            path = line[5:].strip().strip("`")
            require(path in added, f"{shown(path, n, PATH_FORM)} has a heading under `### Notes`, but no "
                                   "`job brain-add` added it")
            require(path not in notes, f"the note `{path}` (line {n}) has more than one heading")
            blocks = notes[path] = []
        elif not notes:
            raise Refused(stray(n))
        elif line.startswith("Roles:"):
            roles = [r.strip() for r in line[len("Roles:"):].split(",")]
            for role in roles:
                require(role, f"the Roles line of the note `{path}` (line {n}) has an empty role: "
                              f"use {', '.join(ROLES)}")
                require(role in ROLES, f"the note `{path}` has an unknown role, {shown(role, n, ROLE_FORM)}: "
                                       f"use {', '.join(ROLES)}")
            blocks.append((n, roles, []))
        else:
            require(line.startswith(">"), stray(n))
            require(blocks, f"the note `{path}` has a passage with no Roles line above it (line {n})")
            blocks[-1][2].append(line)
    for path in added:
        require(path in notes, f"the added note `{path}` has no `#### {path}` heading under `### Notes`")
        require(notes[path], f"the note `{path}` has no Roles line and passage under its heading")
        for n, _, passage in notes[path]:
            require(any(line[1:].strip() for line in passage),
                    f"the note `{path}` has an empty passage under its Roles line (line {n})")
    return notes


def check_brain_context(job):
    """The spec's Brain context has the shape spec-writer.md gives and matches the job's pin, and a job with no pin
    has none. A message names a line by its number, never by its text, because the message becomes a prompt.
    Returns the rules that apply and each note's blocks, or None for a job with no pin."""
    text = (job_dir(job["id"]) / "spec.md").read_text()
    if "brain" not in job:
        require(not re.search(r"^## Brain context", unfenced(text), re.M),
                "spec.md has a `## Brain context` section, but job.json has no brain pin: remove the section")
        return None
    rules, added = pinned_paths(job["brain"])
    parts = context_parts(text)
    return check_rule_lists(parts, rules), check_notes(parts["### Notes"], added)
