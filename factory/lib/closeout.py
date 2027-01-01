"""`job close-out`: write the plan rows, devlog entries and changelog lines of merged jobs that no record shows yet.

Everything is worked out in memory first (`Files`, `waiting_records`). `--yes` then writes it in its own worktree and
opens a PR, and `--here` writes it into the checkout the command runs in.
"""

import json
import os
import re
import shutil
from collections import namedtuple
from datetime import datetime, timezone
from pathlib import Path

from lib.config import JOBS, REPO
from lib.issue import epic_marker
from lib.leakcheck import LeakCheckError, git_bytes, read_text
from lib.paths import is_regular
from lib.reports import CHANGELOG_SECTIONS, read_bookkeeping, unfenced
from lib.stages.machine import take_merged
from lib.store import TERMINAL, all_jobs, job_dir
from lib.tools import BASE, BRANCH_TYPES, Refused, gh, gh_json, pr_text_refusal, require, run

CHANGELOG = "CHANGELOG.md"
CHANGELOG_WIDTH = 120  # the longest last line of an item, in characters, that keeps its link
BRANCH_PREFIX = "chore/close-out-"
WORKTREE = REPO / ".worktrees" / "close-out"
JOB_BRANCH = re.compile(rf"(?:{'|'.join(map(re.escape, BRANCH_TYPES))})/issue-[0-9]+-")
PR_URL = r"https://[!-'*-~]+/pull/"  # printable ASCII with no space or parenthesis
ITEM = re.compile(r"[-*+] ")
HEADING = re.compile(r"#{1,6}(\s|$)")
RULE = re.compile(r"(?:(?:- *){3,}|(?:\* *){3,}|(?:_ *){3,})$")
COMMENT = re.compile(r" {0,3}<!--")
LINK_REFERENCE = re.compile(r"\[[^\]]+\]:")
STEP_MARKER = re.compile(r"<!-- epic:(docs/(?!\.{1,2}/)[A-Za-z0-9._-]+/PLAN\.md) step:([0-9]+[a-z]*) -->")
# what a failed call or a value of the wrong type in a gh answer or a job file raises
UNREADABLE = (Refused, OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError)

Row = namedtuple("Row", "prefix step status start end")  # start and end: the Status cell in the plan's text
# What one job still lacks. plan is None with no row to write, devlog and changelog are empty with nothing to add.
Record = namedtuple("Record", "job name plan num heading devlog changelog")


def say(*fields):
    print("\t".join(" ".join(str(field).split()) for field in fields))


class Files:
    """The shared files of a run, in memory. `read` gives a path's bytes, or None when it is missing."""

    def __init__(self, read):
        self.read, self.old, self.new = read, {}, {}

    def text(self, name):
        """The file's text with the run's changes so far. Raises ValueError when it is missing or isn't UTF-8."""
        if name not in self.old:
            self.old[name] = self.read(name)
        data = self.new.get(name, self.old[name])
        if data is None:
            raise ValueError(f"{name} is missing")
        text = read_text(data)
        if text is None:
            raise ValueError(f"{name} isn't UTF-8 text")
        return text

    def write(self, name, text):
        self.new[name] = text.encode("utf-8")


def checkout_reader(top):
    def read(name):
        try:
            return (top / name).read_bytes() if is_regular(top, name) else None
        except OSError:
            return None
    return read


def commit_reader(commit):
    def read(name):
        try:
            mode, kind, sha = (git_bytes(REPO, "ls-tree", "--full-tree", commit, "--", name).split() + [b""] * 3)[:3]
            return git_bytes(REPO, "cat-file", "blob", sha.decode()) if kind == b"blob" and mode != b"120000" else None
        except LeakCheckError as e:
            raise Refused(str(e))
    return read


# ---- reading a job and the shared files

def epic_step(job):
    """The (plan path, step number) in the marker on the first line of the issue's body, or None with no marker.
    Raises ValueError when issue.md can't be read or the marker has another form."""
    line = epic_marker(job)
    if line is None:
        return None
    marker = STEP_MARKER.fullmatch(line)
    if not marker:
        raise ValueError("the epic marker in issue.md isn't `<!-- epic:docs/<folder>/PLAN.md step:<n> -->`")
    return marker[1], marker[2]


def is_done(status):
    """The same test as is_done in the plan-epic skill's sync-issues.py."""
    return re.match(r"[^a-z]*done\b", status.lower()) is not None


def cell_spans(line):
    """(start, end) of each cell of a table row, split where a pipe has no backslash before it."""
    pipes = [m.start() for m in re.finditer(r"(?<!\\)\|", line)]
    return [(a + 1, b) for a, b in zip(pipes, pipes[1:])]


def cells(line):
    return [line[a:b].strip().replace("\\|", "|") for a, b in cell_spans(line)]


def find_row(text, plan, num):
    """Row num of the Steps table in the plan's text. Raises ValueError unless there is exactly one, and it has the
    header's cells."""
    table, offset, in_steps = [], 0, False
    for line in text.split("\n"):
        if in_steps and line.startswith("|"):
            table.append((offset, line))
        elif in_steps and (table or line.startswith("## ")):
            break
        in_steps = in_steps or re.match(r"##\s+Steps\s*$", line) is not None
        offset += len(line) + 1
    head = [cell.lower() for cell in cells(table[0][1])] if table else []
    if not {"prefix", "#", "step", "status"} <= set(head):
        raise ValueError(f"{plan} has no Steps table with the columns Prefix, #, Step and Status")
    at = {name: head.index(name) for name in head}
    rows = [(start, line) for start, line in table[2:] if cells(line)[at["#"]:][:1] == [num]]
    if len(rows) != 1:
        raise ValueError(f"{plan} has {len(rows)} rows for step {num}" if rows else f"{plan} has no row for step {num}")
    (start, line), = rows
    row = cells(line)
    if len(row) != len(head):
        raise ValueError(f"the row of step {num} in {plan} has {len(row)} cells, the header {len(head)}")
    a, b = cell_spans(line)[at["status"]]
    return Row(row[at["prefix"]], row[at["step"]], row[at["status"]], start + a, start + b)


def changelog_text(files):
    """The changelog's text. Raises ValueError, with the reason, when a close-out can't write it."""
    text = files.text(CHANGELOG)
    if "## Unreleased" not in changelog_lines(text):
        raise ValueError(f"{CHANGELOG} has no `## Unreleased` heading")
    return text


def headings(text):
    """The text's lines, right-stripped, with the ones in a code fence indented so none reads as a heading."""
    return [line.rstrip() for line in unfenced(text).split("\n")]


def changelog_lines(text):
    """The lines of `headings`, with each line after the first of an HTML comment shown as an indented `<!--`, so it
    reads as a comment and never as an item or a heading."""
    lines, in_comment = [], False
    for line in headings(text):
        lines.append(" <!--" if in_comment else line)
        in_comment = (in_comment or COMMENT.match(line) is not None) and "-->" not in line
    return lines


def find_record(job, files):
    """What no record shows yet of a merged job, or None when there is nothing to write for it.
    Raises ValueError with the reason when the job needs a person to look."""
    has_file = is_regular(JOBS, f"{job['id']}/bookkeeping.md")
    try:
        step = epic_step(job)
        row = find_row(files.text(step[0]), *step) if step else None
    except ValueError:
        if has_file:
            raise
        return None  # a job from before the file existed, whose plan is gone
    if row and is_done(row.status) or not row and not has_file:
        return None
    if not has_file:
        raise ValueError(f"step {step[1]} in {step[0]} isn't done, and the job has no bookkeeping.md")
    try:
        links = changelog_text(files)
    except ValueError:
        if not row:
            return None
        links = None
    pr, url = job["pr"], job.get("pr_url")
    if pr is None or pr < 1:
        raise ValueError("job.json has no pull request")
    if not isinstance(url, str) or not re.fullmatch(f"{PR_URL}{pr}", url):
        raise ValueError(f"pr_url in job.json isn't an https:// URL that ends /pull/{pr}")
    linked = links is None or f"/pull/{pr})" in links
    if linked and not row:
        return None
    devlog, changelog = read_bookkeeping(job_dir(job["id"]) / "bookkeeping.md")
    if linked:
        changelog = {}
    if not row:
        return Record(job, "no step", None, None, None, [], changelog) if changelog else None
    if not devlog:
        raise ValueError("the Devlog of bookkeeping.md is None., but the job built an epic step")
    name = f"{row.prefix}-{step[1]}"
    written = any(line.startswith("## ") and line.endswith(f"(#{pr})")
                  for line in headings(files.text(devlog_of(step[0]))))
    return Record(job, name, *step, f"{name} {row.step} (#{pr})", [] if written else devlog, changelog)


def devlog_of(plan):
    return plan.removesuffix("PLAN.md") + "DEVLOG.md"


def merged_at(job):
    """When GitHub merged the job's PR, in UTC. Raises ValueError when gh gives no such time."""
    try:
        at = datetime.fromisoformat(gh_json("pr", "view", str(job["pr"]), "--json", "mergedAt")["mergedAt"]
                                    .replace("Z", "+00:00"))
        if at.tzinfo is None:
            raise ValueError("no time zone")
        return at.astimezone(timezone.utc)
    except (*UNREADABLE, OverflowError) as e:
        detail = f": {e}" if isinstance(e, Refused) else ""
        raise ValueError(f"gh gave no merge time for #{job['pr']}{detail}") from None


# ---- writing the new content, in memory

def line_end(text):
    return "\r\n" if "\r\n" in text else "\n"


def with_last_line_ended(text):
    return text if not text or text.endswith("\n") else text + line_end(text)


def is_rule(shown, i):
    """Whether line i draws a rule. A `---` right under a paragraph marks it as a heading, unless an item holds it."""
    top, no_paragraph = i, (ITEM, HEADING, RULE, LINK_REFERENCE, COMMENT)
    while shown[top - 1] and not any(kind.match(shown[top - 1]) for kind in no_paragraph):
        top -= 1
    in_paragraph = top < i and not ITEM.match(shown[top - 1]) and not shown[top].startswith((" ", "\t"))
    return RULE.match(shown[i]) is not None and not (in_paragraph and set(shown[i]) == {"-"})


def before_footer(shown, stop):
    """The line number after the last text before line stop, passing over blank lines, link references and rules, which
    belong to no section."""
    at = stop
    while not shown[at - 1] or LINK_REFERENCE.match(shown[at - 1]) or is_rule(shown, at - 1):
        at -= 1
    return at


def after_last_item(shown, start, stop):
    """The line number after the last item between two lines, its continuation lines included, or None with no item."""
    first = max((i for i in range(start, stop) if ITEM.match(shown[i]) and not RULE.match(shown[i])), default=None)
    if first is None:
        return None
    at = first + 1
    for i in range(first + 1, stop):
        # an indented line, or a line with no indent right under the item's text
        if shown[i].startswith((" ", "\t")) or (
                shown[i] and shown[i - 1] and not RULE.match(shown[i]) and not HEADING.match(shown[i])):
            at = i + 1
        elif shown[i]:
            break
    return at


def insert_block(text, at, block):
    """text with block's lines before line at. When block begins with a blank line, one also follows it."""
    lines, end = text.split("\n"), line_end(text).removesuffix("\n")
    if not block[0] and at < len(lines) and lines[at].strip():
        block = [*block, ""]
    lines[at:at] = [line + end for part in block for line in part.split("\n")]
    return "\n".join(lines)


def add_to_changelog(text, section, items):
    """text with the items in a `### ` section under Unreleased: after its last item in Upgrading, above its first item
    in the others. A missing section is added in its place."""
    text = with_last_line_ended(text)
    shown = changelog_lines(text)
    top = shown.index("## Unreleased") + 1
    bottom = next((i for i in range(top, len(shown)) if shown[i].startswith("## ")), len(shown))
    found = {shown[i]: i for i in reversed(range(top, bottom)) if shown[i].startswith("### ")}
    start = found.get(f"### {section}")
    if start is not None:
        stop = min((i for i in range(start + 1, bottom) if shown[i].startswith("### ")), default=bottom)
        if section == "Upgrading":
            at = after_last_item(shown, start + 1, stop)
        else:
            at = next((i for i in range(start + 1, stop) if ITEM.match(shown[i]) and not RULE.match(shown[i])), None)
        return insert_block(text, at, items) if at else insert_block(text, before_footer(shown, stop), ["", *items])
    later = CHANGELOG_SECTIONS[CHANGELOG_SECTIONS.index(section) + 1:]
    stop = min((found[f"### {name}"] for name in later if f"### {name}" in found), default=bottom)
    return insert_block(text, before_footer(shown, stop), ["", f"### {section}", "", *items])


def write_record(record, day, files):
    """Put the record in files and return the text it added."""
    pr, added = record.job["pr"], []
    if record.plan:
        text = files.text(record.plan)
        row = find_row(text, record.plan, record.num)
        cell, status = text[row.start:row.end], f"done {day} (#{pr})"
        cell = cell.replace(cell.strip(), status) if cell.strip() else f" {status} "
        files.write(record.plan, text[:row.start] + cell + text[row.end:])
        added.append(status)
    if record.devlog:
        name = devlog_of(record.plan)
        text = with_last_line_ended(files.text(name))
        entry = f"\n## {day}: {record.heading}\n\n" + "\n".join(record.devlog) + "\n"
        files.write(name, text + entry.replace("\n", line_end(text)))
        added.append(entry)
    link = f"([#{pr}]({record.job['pr_url']}))."
    for section, items in record.changelog.items():
        linked = []
        for item in items:
            item = item.rstrip().removesuffix(".")
            one_line = f"{item} {link}"
            fits = len(one_line.split("\n")[-1]) <= CHANGELOG_WIDTH
            linked.append(one_line if fits else f"{item.rstrip()}\n  {link}")
        files.write(CHANGELOG, add_to_changelog(files.text(CHANGELOG), section, linked))
        added += linked
    return "\n\n".join(added)


# ---- the run

def merged_jobs():
    """The merged jobs, after a move to merged of each job whose PR is merged on GitHub. A job whose state can't be
    read or whose move fails gets a warn line and is left out."""
    merged = []
    for job in all_jobs():
        try:
            asked = job["stage"] not in TERMINAL and job["pr"]
            state = take_merged(job)
            if asked and state not in ("OPEN", "CLOSED", "MERGED"):
                raise ValueError("gh gave no state for its pull request")
        except UNREADABLE as e:
            say("warn", job["id"], f"can't tell whether its pull request is merged, or move it: {e}")
            continue
        if job["stage"] == "merged":
            merged.append(job)
    return merged


def waiting_records(jobs, files):
    """[(record, the text it added)] of the jobs no record shows yet, oldest merge first, written into files.
    Each job is read against what the ones before it left. Prints the warn and skip lines."""
    try:
        changelog_text(files)
    except ValueError as e:
        say("skip", f"no changelog lines are written: {e}")

    def check(job, look):
        try:
            return look()
        except ValueError as e:
            say("warn", job["id"], e)

    waiting = []
    for job in jobs:
        at = check(job, lambda: find_record(job, files) and merged_at(job))
        if at:
            waiting.append((at, job["pr"], job["id"], job))
    records = []
    for at, _, _, job in sorted(waiting, key=lambda entry: entry[:3]):
        record = check(job, lambda: find_record(job, files))
        if record:
            records.append((record, write_record(record, at.date().isoformat(), files)))
    if not records:
        print("close-out: nothing to record")
    return records


def print_records(records):
    for record, _ in records:
        say("record", record.job["id"], record.name, f"#{record.job['pr']}")


def scan(records):
    for record, added in records:
        what = f"close-out text of {record.job['id']}"
        pr_text_refusal(added, what, f"the {what}")


def open_pull_requests():
    """[(number, head branch)] of every open PR. Refuses an answer it can't read."""
    try:
        prs = [(pr["number"], pr["headRefName"]) for pr in
               gh_json("pr", "list", "--state", "open", "--limit", "1000", "--json", "number,headRefName")]
    except UNREADABLE as e:
        raise Refused(f"can't read the open pull requests: {e}")
    require(all(type(number) is int and isinstance(branch, str) and branch for number, branch in prs),
            "can't read the open pull requests: one has no number or no head branch")
    return prs


def refuse_open_close_out(prs):
    for number, branch in prs:
        require(not branch.startswith(BRANCH_PREFIX),
                f"the close-out pull request #{number} ({branch}) is still open: merge or close it first")


def refuse_shared_files(prs, names):
    """Refuse when an open PR that isn't a job's changes one of the files. A rename counts under both names."""
    for number, branch in prs:
        if JOB_BRANCH.match(branch):
            continue
        try:
            answer = gh("api", "--paginate", f"repos/{{owner}}/{{repo}}/pulls/{number}/files?per_page=100",
                        "--jq", ".[] | {filename, previous_filename}")
            files = [json.loads(line) for line in answer.split("\n") if line]
            changed = {file["filename"] for file in files} | {file.get("previous_filename") for file in files}
        except UNREADABLE as e:
            raise Refused(f"can't read the files of the open pull request #{number}: {e}")
        require(all(file["filename"] for file in files) and all(isinstance(name, (str, type(None))) for name in changed),
                f"can't read the files of the open pull request #{number}")
        shared = sorted(set(names) & changed)
        require(not shared, f"the open pull request #{number} ({branch}) changes {', '.join(shared)}, which this "
                            "close-out would write: merge or close it first")


def fetched_base():
    """The commit of origin/<base> after a fetch. Another job's fetch can move the ref later, so a run keeps this."""
    run(["git", "fetch", "origin", BASE])
    return run(["git", "rev-parse", "--verify", f"refs/remotes/origin/{BASE}^{{commit}}"]).stdout.strip()


def cmd_close_out(option=None):
    """List the merged jobs no record shows yet, or write them: on a branch with a PR (--yes), or into the checkout
    the command runs in (--here)."""
    if option == "--here":
        write_here()
        return
    jobs = merged_jobs()
    commit = fetched_base()
    prs = open_pull_requests() if option == "--yes" else []
    refuse_open_close_out(prs)
    files = Files(commit_reader(commit))
    records = waiting_records(jobs, files)
    if records and option == "--yes":
        refuse_shared_files(prs, files.new)
        url = open_close_out(records, files, commit)
        print_records(records)
        print(url)
    else:
        print_records(records)


# ---- --yes

def open_close_out(records, files, commit):
    """Commit the files on a new branch in the close-out's worktree, push it and open the PR. Returns its URL.
    A failure removes the worktree and the local branch, and the refusal names the branch when origin has it."""
    title = f"chore: close out {len(records)} {'job' if len(records) == 1 else 'jobs'}"
    body = "".join(f"- {record.job['id']}: {record.name}, #{record.job['pr']}\n" for record, _ in records)
    scan(records)
    pr_text_refusal(title, "close-out's PR title", "the close-out's PR title")
    pr_text_refusal(body, "close-out's PR body", "the close-out's PR body")
    remove_leftover()
    branch = new_branch(commit)
    pushing = False
    try:
        run(["git", "worktree", "add", "-q", str(WORKTREE), branch])
        for name, data in files.new.items():
            (WORKTREE / name).write_bytes(data)
        run(["git", "add", "--", *files.new], cwd=WORKTREE)
        run(["git", "commit", "-q", "-m", title], cwd=WORKTREE)
        pushing = True
        run(["git", "push", "origin", f"HEAD:refs/heads/{branch}"], cwd=WORKTREE)
        return gh("pr", "create", "--base", BASE, "--head", branch, f"--title={title}", f"--body={body}").strip()
    except BaseException as e:
        undo(branch)
        raise Refused(f"the close-out was undone: {str(e) or type(e).__name__}"
                      + (on_origin(branch) if pushing else "")) from e


def remove_leftover():
    """Remove an earlier run's worktree, or refuse when it isn't one of this repo or has uncommitted changes."""
    run(["git", "worktree", "prune"])
    if not os.path.lexists(WORKTREE):
        return
    listed = run(["git", "worktree", "list", "--porcelain"]).stdout.splitlines()
    require(not WORKTREE.is_symlink() and f"worktree {os.path.realpath(WORKTREE)}" in listed,
            ".worktrees/close-out isn't a worktree of this repo: move it away, then try again")
    require(not run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=WORKTREE).stdout,
            ".worktrees/close-out has uncommitted changes: commit or discard them, then try again")
    run(["git", "worktree", "remove", str(WORKTREE)])


def new_branch(commit):
    """Make chore/close-out-<today> at commit, with -2, -3 and so on while the name is taken here or on origin."""
    first = f"{BRANCH_PREFIX}{datetime.now(timezone.utc).date().isoformat()}"
    taken = (run(["git", "for-each-ref", "--format=%(refname)", f"refs/heads/{first}*"]).stdout
             + run(["git", "ls-remote", "origin", f"refs/heads/{first}*"]).stdout).split()
    name, n = first, 1
    while f"refs/heads/{name}" in taken:
        n += 1
        name = f"{first}-{n}"
    run(["git", "branch", "--no-track", name, commit])
    return name


def undo(branch):
    """Remove the worktree and the local branch this run made. Its own failure hides nothing."""
    try:
        # an interrupted `git worktree add` leaves it locked, and remove skips a locked worktree
        run(["git", "worktree", "unlock", str(WORKTREE)], check=False)
        run(["git", "worktree", "remove", "--force", str(WORKTREE)], check=False)
        shutil.rmtree(WORKTREE, ignore_errors=True)
        run(["git", "worktree", "prune"], check=False)
        run(["git", "branch", "-D", branch], check=False)
    except OSError:
        pass


def on_origin(branch):
    """The end of a refusal after a push was tried: whether origin has the branch."""
    try:
        asked = run(["git", "ls-remote", "origin", f"refs/heads/{branch}"], check=False)
    except OSError:
        asked = None
    if asked is None or asked.returncode != 0:
        return f". The branch {branch} may be on origin, which can't be asked"
    return f". The branch {branch} is on origin" if asked.stdout.strip() else ""


# ---- --here

def current_checkout():
    """The top folder of the checkout the command runs in. Refuses one of another repo, and the base branch."""
    def ask(cwd, *args):
        return run(["git", *args], cwd=cwd, check=False).stdout.removesuffix("\n")

    try:
        here = Path.cwd()
    except OSError:
        raise Refused("the current folder is gone: change to a checkout of this repo, then try again") from None
    top = ask(here, "rev-parse", "--show-toplevel")
    common = ("rev-parse", "--path-format=absolute", "--git-common-dir")
    require(top and os.path.realpath(ask(here, *common)) == os.path.realpath(ask(REPO, *common)),
            "--here writes into the checkout it is run in, and the current folder isn't in a checkout of this repo")
    require(ask(here, "symbolic-ref", "-q", "HEAD") != f"refs/heads/{BASE}",
            f"--here doesn't write on {BASE}: switch to a branch first")
    return Path(top)


def write_here():
    top = current_checkout()
    jobs = merged_jobs()
    require(top.is_dir(), "the checkout was the worktree of a job that is merged now, so it is gone")
    refuse_open_close_out(open_pull_requests())
    files = Files(checkout_reader(top))
    records = waiting_records(jobs, files)
    if not records:
        return
    scan(records)
    dirty = run(["git", "status", "--porcelain", "--ignored", "--untracked-files=all", "--", *files.new],
                cwd=top).stdout
    require(not dirty, f"uncommitted changes in a file the close-out would write: {', '.join(dirty.split()[1::2])}")
    begun = []
    try:
        for name, data in files.new.items():
            begun.append(name)
            (top / name).write_bytes(data)
    except BaseException as e:
        for name in begun:
            try:
                (top / name).write_bytes(files.old[name])
            except OSError:
                pass
        raise Refused(f"the close-out was undone: {str(e) or type(e).__name__}") from e
    print_records(records)
