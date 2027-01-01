"""The file owners: prose and build paths, the spec and build checks on them, and the prose-writer's work."""

import re

from lib.config import CONFIG
from lib.paths import changed_paths, close_out_files, matching, not_from_base, round_base, took_base
from lib.reports import section, section_in, unfenced
from lib.reviews import review_tags
from lib.store import job_dir
from lib.tools import Refused, git, require


def round_prose_files(job):
    """Prose files this round changed, from the round's first HEAD (the merge base for an older job), or from
    fix.head once a gate failure in this round started a fix pass, less the files not_from_base leaves out, a
    conflicted file settled with the merged base's version (took_base), and the close-out's, which the build stage
    checks over the whole round."""
    start = job["fix"]["head"] if job.get("fix") else round_base(job)
    changed = changed_paths(job, f"{start}..HEAD")
    shared = close_out_files(changed)
    prose = not_from_base(job, start, matching([p for p in changed if p not in shared], CONFIG.get("prose_paths", [])))
    settled = took_base(job, start, prose)
    return [p for p in prose if p not in settled]


def check_path(path, where):
    """Refuse a path that can never match (a glob, a backslash, whitespace, or an empty, . or .. segment) and a file
    that only the close-out writes."""
    require(not (set(path) & set("*?[\\ \t\n\r") or set(path.split("/")) & {"", ".", ".."}),
            f"the {where} path {path!r} can never match: use a repo-relative path with no glob, backslash, "
            "whitespace, or empty, . or .. segment")
    require(not close_out_files([path]), f"the {where} path {path!r} is a file only `job close-out` writes: leave it "
                                         "out, because the builder writes its text in bookkeeping.md")


def spec_owners(job):
    """Sort the spec's `## Files` into prose and build paths, in order, or refuse."""
    path = job_dir(job["id"]) / "spec.md"
    require(path.exists(), "spec.md doesn't exist")
    body = section(path, "Files")
    require(body is not None, "spec.md has no `## Files` section")
    files = []
    for line in body.splitlines():
        if line.strip().startswith("```"):
            continue
        p = re.sub(r"^- ", "", line.strip()).strip().strip("`")
        require(p.lower() not in {"none", "(none)"},
                f"the spec's `## Files` says {p!r}: list every file the job creates, changes or deletes")
        if p and p not in files:
            check_path(p, "Files")
            files.append(p)
    require(files, "the spec's `## Files` section is empty")
    prose = matching(files, CONFIG.get("prose_paths", []))
    return {"prose": prose, "build": [f for f in files if f not in prose]}


def check_spec_brief(job, owners):
    """The spec's Docs brief is `none` or names exactly the prose owners."""
    path = job_dir(job["id"]) / "spec.md"
    body = section(path, "Docs brief")
    require(body is not None, "spec.md has no `## Docs brief` section: write `none` or one `### <path>` per prose file")
    if body.replace("`", "").strip().lower() == "none":
        named = []
    else:
        require(body.startswith("### "), "the spec's Docs brief is neither `none` nor one `### <path>` heading per prose file")
        named = [l[4:].strip().strip("`") for l in body.splitlines() if l.startswith("### ")]
    missing = [p for p in owners["prose"] if p not in named]
    extra = [p for p in dict.fromkeys(named) if p not in owners["prose"]]
    require(not missing and not extra,
            "the spec's Docs brief and `## Files` disagree on prose files"
            + (f"; missing from the Docs brief: {', '.join(missing)}" if missing else "")
            + (f"; not prose files in `## Files`: {', '.join(extra)}" if extra else ""))


def numbered_items(text):
    """The numbered items of text outside code fences, each with its lines up to the next numbered one."""
    items = []
    for line, kept in zip(text.split("\n"), unfenced(text).split("\n")):
        if line == kept and re.match(r"\s*\d+\.\s", line):
            items.append(line)
        elif items:
            items[-1] += "\n" + line
    return items


def names_path(text, path):
    """Whether text names path as a whole path, so templates/README.md doesn't name README.md."""
    return re.search(rf"(?<![A-Za-z0-9_./-]){re.escape(path)}(?![A-Za-z0-9_/-])", text) is not None


def feedback_items(job, text):
    """(tag, fact, prose files named) for each numbered item of tagged feedback, or [] for untagged feedback.
    Refuses an item not tagged exactly [build] or [prose], and a [prose] item naming no owners.prose file."""
    items = [re.match(r"\s*(\d+)\.\s+(.*)", item, re.S).groups() for item in numbered_items(text)]
    tags = [re.match(r"\[[^\]\n]*\]", body) for _, body in items]
    if not any(tags):
        return []
    prose = (job.get("owners") or {}).get("prose", [])
    found = []
    for (n, body), tag in zip(items, tags):
        tag = tag.group(0) if tag else None
        require(tag in ("[build]", "[prose]"),
                f"feedback item {n} has tag {tag or 'none'}: once one item is tagged, start every numbered item "
                "with exactly [build] or [prose]")
        rest = body[len(tag):]
        named = [p for p in prose if names_path(rest, p)]
        if tag == "[prose]":
            require(prose, f"feedback item {n} is [prose], but {job['id']} has no prose files in owners.prose: "
                           "tag it [build]")
            require(named, f"[prose] feedback item {n} names no file in owners.prose ({', '.join(prose)})")
        found.append((tag, " ".join(l.strip() for l in rest.splitlines() if l.strip()), named))
    return found


def check_spec_criteria(job, owners):
    """Each acceptance criterion is tagged exactly [build] or [prose] and has a `Verify:` clause,
    [prose] only with prose files, and at least one [prose] with them."""
    # Unfence before cutting the section, so a `## ` line in a fence doesn't end it. Unfencing the
    # body again finds the same fences and indents them again, so the lines it leaves alone are outside one.
    body = section_in(unfenced((job_dir(job["id"]) / "spec.md").read_text()), "Acceptance criteria") or ""
    items = numbered_items(body)
    require(items, "the spec's `## Acceptance criteria` has no numbered criterion: write each as "
                   "`<n>. [build] <criterion>. Verify: <command, page or file>`")
    tags = []
    for item in items:
        n, text = re.match(r"\s*(\d+)\.\s+(.*)", item, re.S).groups()
        tag = re.match(r"\[[^\]\n]*\]", text)
        tag = tag.group(0) if tag else None
        tags.append(tag)
        require(tag in ("[build]", "[prose]"),
                f"acceptance criterion {n} has tag {tag or 'none'}: start it with exactly [build] or [prose]")
        require("Verify:" in item, f"acceptance criterion {n} has no `Verify:` clause: "
                                   "add one naming the command, page or file that shows it")
        require(tag == "[build]" or owners["prose"],
                f"acceptance criterion {n} is [prose], but `## Files` has no prose file: retag it [build], "
                "or add the file to `## Files` and the Docs brief")
    require(not owners["prose"] or "[prose]" in tags,
            f"`## Files` has prose files ({', '.join(owners['prose'])}) but no acceptance criterion is [prose]: "
            "tag the criteria they must meet [prose]")


def check_owners_state(job):
    """Refuse a job.json whose owners or brief_add has the wrong shape."""
    owners = job["owners"]
    require(isinstance(owners, dict) and all(isinstance(owners.get(k), list)
                                             and all(isinstance(p, str) for p in owners[k]) for k in ("prose", "build")),
            f"job.json has a malformed owners {owners!r}: it must be {{\"prose\": [paths], \"build\": [paths]}}")
    if "brief_add" in job:
        entries = job["brief_add"]
        require(isinstance(entries, list) and all(
            isinstance(e, dict) and type(e.get("round")) is int and isinstance(e.get("path"), str)
            and isinstance(e.get("fact"), str) for e in entries),
                f"job.json has a malformed brief_add {entries!r}: it must be a list of "
                "{\"round\": n, \"path\": path, \"fact\": text} objects")


def write_brief_add(job):
    """Write the brief_add entries to brief-add.md for the prose-writer, one `### <path>` per file."""
    entries = job.get("brief_add", [])
    paths = list(dict.fromkeys(e["path"] for e in entries))
    lines = ["# Brief additions", ""]
    for p in paths:
        lines += [f"### {p}"] + [f"- round {e['round']}: {e['fact']}" for e in entries if e["path"] == p] + [""]
    if not paths:
        lines += ["none", ""]
    (job_dir(job["id"]) / "brief-add.md").write_text("\n".join(lines).rstrip("\n") + "\n")


def check_owners_route(job):
    """Refuse a malformed owners or brief_add and a leftover `## Docs brief` line in build.md.
    Returns owners.prose and writes nothing."""
    check_owners_state(job)
    leftover = [l.strip() for l in (job_dir(job["id"]) / "build.md").read_text().splitlines()
                if l.startswith("## Docs brief")]
    if leftover:
        raise Refused(f"build.md has {leftover[0]!r}, but this job's prose facts go through "
                      f"`job brief-add {job['id']} <path> <fact>`: remove that section")
    return job["owners"]["prose"]


CRITERION = re.compile(r"^\s*(\d+)\.\s+\[(build|prose)\]", re.M)
TICK = re.compile(r"^\s*(\d+)\.\s+\[( |x|X)\]\s+\[(build|prose)\]", re.M)


def unticked(job, name, tag):
    """Numbers of the spec's `[tag]` acceptance criteria that `name` (build.md or prose.md) leaves unticked or out."""
    spec = job_dir(job["id"]) / "spec.md"
    wanted = [int(m[0]) for m in CRITERION.findall((spec.exists() and section(spec, "Acceptance criteria")) or "")
              if m[1] == tag]
    path = job_dir(job["id"]) / name
    ticks = TICK.findall((path.exists() and section(path, "Acceptance criteria")) or "")
    marks = {(int(t[0]), t[1].lower()) for t in ticks if t[2] == tag}
    return [k for k in wanted if (k, "x") not in marks or (k, " ") in marks]


def require_ticked(job, name, tag):
    left = unticked(job, name, tag)
    require(not left, f"{name} leaves the spec's [{tag}] acceptance criteria {', '.join(map(str, left))} unticked: "
                      f"list each as `<n>. [x] [{tag}] <criterion>: <evidence>` under `## Acceptance criteria`")


def start_prose(job, files, mode):
    """Enter prose: record the files, the head the writer starts from, the round, and how many brief_add
    entries it is given."""
    job["prose"] = {"head": git(job, "rev-parse", "HEAD").stdout.strip(), "files": files, "mode": mode,
                    "round": job["round"], "briefed": len(job.get("brief_add", []))}


def prose_work(job):
    """Whether a READY build has work for the prose-writer (ADR 9, (A) and (B)): owners.prose is set, and either
    the writer has never run (round 1, or a later round when a blocked build kept it from round 1), a review since
    its last round has a [prose] finding, or brief_add has an entry the writer hasn't been given."""
    if not job["owners"]["prose"]:
        return False
    last, n = job.get("prose"), job["round"]
    if last is None:
        return True
    if last.get("round") != n and any("[prose]" in review_tags(job, r) for r in range(last.get("round") or 1, n)):
        return True
    return len(job.get("brief_add", [])) > last.get("briefed", 0)


def no_owners(job):
    return f"{job['id']} has no owners in job.json: it was specced before step 34, so reject it and file the issue again"
