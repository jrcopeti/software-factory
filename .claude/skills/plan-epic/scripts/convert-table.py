#!/usr/bin/env python3
"""Convert a plan's Steps table to the seven-column table with Summary and Tasks.

Usage:
  convert-table.py <docs/<topic>/PLAN.md> <PREFIX>

The new table is Prefix | # | Step | Summary | Tasks | Done when | Status, and
every row gets an empty Summary cell after Step, written by hand afterwards.
It rewrites two tables in place:
- The six-column table (Prefix | # | Step | Description | Done when | Status):
  Description is renamed Tasks and no other cell changes. It refuses a plan whose
  rows carry a prefix other than PREFIX.
- The old table (# | Step | Description | Done when | Not done | Status): each
  row gets PREFIX (three capital letters) as its first cell, the Not done column
  goes, and the lettered items of a Description or Done when cell,
  (a) ...<br>(b) ..., become one <ol> with one <li> per item. It refuses a plan
  with a filled Not done cell.
Nothing else in the file changes, and a plan that already has the seven-column
table is left as it is.
"""

import re
import sys
from pathlib import Path

OLD = ["#", "step", "description", "done when", "not done", "status"]
SIX = ["prefix", "#", "step", "description", "done when", "status"]
NEW = ["prefix", "#", "step", "summary", "tasks", "done when", "status"]
HEADER = "| Prefix | # | Step | Summary | Tasks | Done when | Status |"
PIPE = re.compile(r"(?<!\\)\|")


def die(msg):
    print(f"convert-table: {msg}", file=sys.stderr)
    sys.exit(1)


def cells(line):
    return [c.strip().lower() for c in PIPE.split(line.strip())[1:-1]]


def breaks(text):
    """Offsets of each <br> outside a backtick code span."""
    found, at = [], 0
    for part in re.split(r"(`[^`]*`)", text):
        if not part.startswith("`"):
            found += [at + m.start() for m in re.finditer(r"<br>", part)]
        at += len(part)
    return found


def to_list(text):
    """Turn the lettered items of a cell into one <ol>; a cell with none stays as it is."""
    brs = breaks(text)
    if text.startswith("(a) "):
        intro, starts = "", [0]
    else:
        first = [b for b in brs if text.startswith("(a) ", b + 4)]
        if not first:
            return text
        intro, starts = text[:first[0]], [first[0] + 4]
    ends, letter = [], "b"
    for b in brs:
        if b > starts[-1] and text.startswith(f"({letter}) ", b + 4):
            ends.append(b)
            starts.append(b + 4)
            letter = chr(ord(letter) + 1)
    ends.append(len(text))
    items = [text[s + 4:e] for s, e in zip(starts, ends)]
    return intro + "<ol><li>" + "</li><li>".join(items) + "</li></ol>"


def convert_row(line, prefix):
    parts = PIPE.split(line)
    if len(parts) != 8:
        die(f"row has {len(parts) - 2} cells, the header 6: {line}")
    for i in (3, 4):
        raw = parts[i]
        body = raw.strip()
        lead = raw[:len(raw) - len(raw.lstrip())]
        trail = raw[len(raw.rstrip()):]
        parts[i] = lead + to_list(body) + trail
    del parts[5]
    parts.insert(1, f" {prefix} ")
    parts.insert(4, "  ")
    return "|".join(parts)


def add_summary(line):
    """A six-column Prefix row with an empty Summary cell after Step."""
    parts = PIPE.split(line)
    if len(parts) != 8:
        die(f"row has {len(parts) - 2} cells, the header 6: {line}")
    parts.insert(4, "  ")
    return "|".join(parts)


def main(argv):
    if len(argv) != 2:
        die(__doc__.strip())
    path, prefix = Path(argv[0]), argv[1]
    if not re.fullmatch(r"[A-Z]{3}", prefix):
        die(f"the prefix must be three capital letters, not {prefix!r}")
    try:
        text = path.read_bytes().decode()
    except OSError as e:
        die(f"can't read {argv[0]}: {e.strerror}")
    lines = text.split("\n")
    start = next((i for i, l in enumerate(lines) if re.match(r"^##\s+Steps\s*$", l)), None)
    if start is None:
        die(f"{argv[0]} has no '## Steps' heading")
    first = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("|") or lines[i].startswith("## ")), None)
    if first is None or not lines[first].startswith("|"):
        die(f"{argv[0]} has no Steps table under '## Steps'")
    end = first
    while end < len(lines) and lines[end].startswith("|"):
        end += 1
    if end - first < 2:
        die(f"{argv[0]} has no Steps table under '## Steps'")
    head = cells(lines[first])
    if head == NEW:
        print(f"{argv[0]} already has the new Steps table: nothing to change")
        return
    if head not in (OLD, SIX):
        die(f"the Steps table is neither a six-column table nor the new one; it has: {', '.join(head)}")
    rows = lines[first + 2:end]
    sep = PIPE.split(lines[first + 1])
    if len(sep) != 8:
        die(f"the separator row has {len(sep) - 2} cells, the header 6: {lines[first + 1]}")
    eol = "\r" if lines[first].endswith("\r") else ""
    if head == SIX:
        others = sorted({PIPE.split(r)[1].strip() for r in rows} - {prefix})
        if others:
            die(f"the rows carry the prefix {', '.join(others)}, not {prefix}: nothing changed")
        sep.insert(4, sep[3])
        lines[first:end] = [HEADER + eol, "|".join(sep)] + [add_summary(r) for r in rows]
        path.write_bytes("\n".join(lines).encode())
        print(f"{argv[0]}: added an empty Summary to {len(rows)} rows")
        return
    filled = [PIPE.split(r)[1].strip() for r in rows if len(PIPE.split(r)) == 8 and PIPE.split(r)[5].strip()]
    if filled:
        die(f"the Not done cell of step {', '.join(filled)} is filled: move its text out of the plan first")
    del sep[5]
    sep.insert(1, sep[1])
    sep.insert(4, sep[3])
    lines[first:end] = [HEADER + eol, "|".join(sep)] + [convert_row(r, prefix) for r in rows]
    path.write_bytes("\n".join(lines).encode())
    print(f"{argv[0]}: converted {len(rows)} rows with prefix {prefix}")


if __name__ == "__main__":
    main(sys.argv[1:])
