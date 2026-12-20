"""Readers for the agents' Markdown files (first line, KEY: value header, `## ` sections) and a job's reviewers."""

import re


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
