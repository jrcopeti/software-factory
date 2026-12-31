"""Readers for the agents' Markdown files (first line, KEY: value header, `## ` sections) and a job's reviewers."""

import re

from lib import leakcheck


def first_line(path):
    return path.read_text().split("\n", 1)[0].strip() if path.exists() else None


def verdict(path):
    """A review's PASS or CHANGES, read the way the review stage reads it, else None."""
    m = re.fullmatch(r"VERDICT:\s*(PASS|CHANGES)", first_line(path) or "")
    return m.group(1) if m else None


def reviewers(job):
    return list(job["agents"]["reviewers"])


def round_reviewers(job):
    """The current round's reviewers: the routed ones that are keys of job.reviews, in routing order, or every
    routed one when that leaves none."""
    return [r for r in reviewers(job) if r in (job.get("reviews") or {})] or reviewers(job)


def header(path):
    """KEY: value lines at the top of an agent's file, up to the first blank line."""
    fields = {}
    for line in path.read_text().splitlines():
        if not line.strip():
            break
        key, _, value = line.partition(":")
        fields[key.strip().upper()] = value.strip()
    return fields


def section(path, heading):
    """Body of a `## heading` section, or None."""
    return section_in(path.read_text(), heading)


def section_in(text, heading):
    m = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1).strip() if m else None


def unfenced(text):
    """Indent code-fence lines, so a numbered line or heading pasted in a fence isn't read as markdown.
    As in CommonMark, only a bare run of the opening character, at least as long, closes a fence."""
    lines, fence = [], None
    for line in text.split("\n"):
        if fence:
            lines.append("    " + line)
            if re.fullmatch(rf"\s*{re.escape(fence[0])}{{{len(fence)},}}\s*", line):
                fence = None
            continue
        opening = re.match(r"\s*(`{3,}(?=[^`]*$)|~{3,})", line)
        fence = opening and opening.group(1)
        lines.append("    " + line if fence else line)
    return "\n".join(lines)


CHANGELOG_SECTIONS = ("Upgrading", "Added", "Changed", "Fixed")
PR_LINK = re.compile(r"/pull/[0-9]+\)")


def read_bookkeeping(path):
    """The Devlog items and the {section: items} of the Changelog in a job's bookkeeping.md, each item's text as the
    file has it. `None.` gives no items. Raises ValueError, with a reason that names no local path, for a file that
    can't be read or has any other shape, and for a Changelog item that links a pull request."""
    try:
        text = leakcheck.read_text(path.read_bytes())
    except OSError:
        raise ValueError("bookkeeping.md can't be read") from None
    if text is None:
        raise ValueError("bookkeeping.md isn't UTF-8 text")
    text = text.replace("\r\n", "\n")
    if "\r" in text:
        raise ValueError("bookkeeping.md has a carriage return inside a line")
    # unfenced changes exactly the lines of a fence, and the extra last line only when a fence is still open
    raw = [*text.split("\n"), "end"]
    shown = unfenced("\n".join(raw)).split("\n")
    lines = [(n, line, line != seen) for n, (line, seen) in enumerate(zip(raw, shown), 1)]
    if lines.pop()[2]:
        raise ValueError("bookkeeping.md has a code fence that never closes")
    (_, before), *parts = _split_at(lines, "## ")
    if any(line.strip() for _, line, _ in before):
        raise ValueError("bookkeeping.md has text before its first `## ` heading")
    if [heading for heading, _ in parts] != ["## Devlog", "## Changelog"]:
        raise ValueError("bookkeeping.md needs exactly two `## ` headings, `## Devlog` then `## Changelog`")
    (_, devlog), (_, changelog) = parts
    sections = {}
    if not _is_none(changelog):
        (_, before), *blocks = _split_at(changelog, "### ")
        if not blocks or any(line.strip() for _, line, _ in before):
            raise ValueError("the Changelog of bookkeeping.md must be `None.` or start with a `### ` section")
        for heading, block in blocks:
            name = heading.removeprefix("### ")
            if name not in CHANGELOG_SECTIONS:
                raise ValueError("the Changelog of bookkeeping.md has a section that isn't one of "
                                 + ", ".join(CHANGELOG_SECTIONS))
            items = _items(block, name)
            if any(item[-1][2] for item in items):
                raise ValueError(f"an item under {name} in bookkeeping.md ends with a code fence, "
                                 "so it can't take a link")
            if any(PR_LINK.search(line) for item in items for _, line, _ in item):
                raise ValueError(f"an item under {name} in bookkeeping.md links a pull request: write it as `#<n>` "
                                 "with no link")
            sections.setdefault(name, []).extend(items)
    return ([] if _is_none(devlog) else _texts(_items(devlog, "Devlog")),
            {name: _texts(items) for name, items in sections.items()})


def _split_at(lines, mark):
    """[(None, the lines before the first heading), (heading, its lines), ...]. A heading starts with mark and is
    outside a fence."""
    parts = [(None, [])]
    for entry in lines:
        if entry[1].startswith(mark) and not entry[2]:
            parts.append((entry[1], []))
        else:
            parts[-1][1].append(entry)
    return parts


def _is_none(lines):
    return [line for _, line, _ in lines if line.strip()] == ["None."]


def _items(lines, where):
    """The `- ` items in lines, each a list of its (number, line, fenced) entries without trailing blank lines."""
    items = []
    for n, line, fenced in lines:
        if not line.strip() or line[0] in " \t":
            if items:
                items[-1].append((n, line, fenced))
            elif line.strip():
                raise ValueError(f"line {n} of bookkeeping.md is indented but belongs to no item")
        elif re.match(r"- +(`{3,}[^`]*$|~{3})", line):
            raise ValueError(f"line {n} of bookkeeping.md starts an item with a code fence")
        elif fenced or not re.match(r"- +\S", line):
            raise ValueError(f"line {n} of bookkeeping.md is neither a `- ` item nor an indented line of one")
        else:
            items.append([(n, line, fenced)])
    if not items:
        raise ValueError(f"{where} in bookkeeping.md has no item")
    for item in items:
        while not item[-1][1].strip():
            item.pop()
    return items


def _texts(items):
    return ["\n".join(line for _, line, _ in item) for item in items]
