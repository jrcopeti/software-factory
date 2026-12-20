"""Readers for the agents' Markdown files: the first line, the KEY: value header and `## ` sections."""

import re


def first_line(path):
    return path.read_text().split("\n", 1)[0].strip() if path.exists() else None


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


def headings(text):
    """Text of every `## ` heading, in order, skipping any inside a code fence."""
    return re.findall(r"^## (.*)$", unfenced(text), re.M)


def bullets(text, heading, limit=None):
    """Text of each `- ` item in the `## heading` section, in order, skipping any inside a code fence.
    An empty list when the section is missing. With `limit`, at most the first `limit` items."""
    body = section_in(unfenced(text), heading) or ""
    items = [line[2:].strip() for line in body.split("\n") if line.startswith("- ")]
    return items if limit is None else items[:limit]


def fields(path):
    """The KEY: value header with its keys sorted, or an empty dict when the file is missing."""
    return dict(sorted(header(path).items())) if path.exists() else {}


def has_section(path, heading):
    """True when the file has a `## heading` section, False when it lacks one or is missing."""
    return section(path, heading) is not None if path.exists() else False
