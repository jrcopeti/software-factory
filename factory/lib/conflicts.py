"""Conflict text: splitting hunks, resolving plan and devlog hunks and counting marker lines."""

import re


PIPE = re.compile(r"(?<!\\)\|")
SEPARATOR = re.compile(r"^\|\s*-")
STEP_NUMBER = re.compile(r"^(\d+)([a-z]*)$")


class Unresolvable(Exception):
    pass


def conflict_hunks(name, text):
    """Split a diff3-style file into ('text', lines) and ('hunk', ancestor, ours, theirs) parts."""
    parts, plain, section, hunk = [], [], None, None
    for line in text.splitlines(keepends=True):
        bare = line.rstrip("\r\n")
        if section is None and bare.startswith("<<<<<<<"):
            parts.append(("text", plain))
            plain, hunk, section = [], {"ours": [], "ancestor": [], "theirs": []}, "ours"
        elif section == "ours" and bare.startswith("|||||||"):
            section = "ancestor"
        elif section in {"ours", "ancestor"} and bare == "=======":
            section = "theirs"
        elif section == "theirs" and bare.startswith(">>>>>>>"):
            parts.append(("hunk", hunk["ancestor"], hunk["ours"], hunk["theirs"]))
            section = None
        elif section:
            hunk[section].append(line)
        else:
            plain.append(line)
    if section is not None:
        raise Unresolvable(f"{name} has a conflict marker without its end")
    parts.append(("text", plain))
    return parts


def resolve_appends(name, ancestor, ours, theirs):
    """DEVLOG and CHANGELOG: both sides only added lines, so the base's come first."""
    if ancestor or not (ours and theirs):
        raise Unresolvable(f"a conflicted hunk in {name} is not two sides that each only added lines")
    if not theirs[-1].endswith("\n"):
        theirs = theirs[:-1] + [theirs[-1] + "\n"]
    return theirs + ours


def step_order(key):
    m = STEP_NUMBER.match(key)
    return (int(m.group(1)), m.group(2)) if m else None


def cells(line):
    return [c.strip() for c in PIPE.split(line.strip())[1:-1]]


def table_header(lines):
    """The last line that starts with | and is directly followed by a separator row, or None."""
    for i in range(len(lines) - 2, -1, -1):
        if lines[i].startswith("|") and SEPARATOR.match(lines[i + 1]):
            return lines[i]
    return None


def resolve_rows(name, header, ancestor, ours, theirs):
    """PLAN: Steps-table rows from both sides, matched by the cell under the header's # column."""
    if header is None:
        raise Unresolvable(f"a conflicted hunk in {name} has no table header above it")
    head = cells(header)
    if "#" not in head:
        raise Unresolvable(f"the table above a conflicted hunk in {name} has no # column: {header.strip()!r}")
    col = head.index("#")
    sides = {}
    for label, lines in (("ancestor", ancestor), ("ours", ours), ("theirs", theirs)):
        rows = {}
        for line in lines:
            bare = line.rstrip("\r\n")
            row = cells(bare) if bare.startswith("|") else []
            if len(row) <= col or not row[col] or row[col] in rows:
                raise Unresolvable(f"a conflicted hunk in {name} has a line that isn't a Steps-table row "
                                   f"with its own step number: {bare!r}")
            rows[row[col]] = line
        sides[label] = rows
    base, mine, theirs_rows = sides["ancestor"], sides["ours"], sides["theirs"]
    order = list(base)
    for key in list(mine) + list(theirs_rows):
        if key in order:
            continue
        mine_key = step_order(key)
        if mine_key is None:
            raise Unresolvable(f"{name} has a new row {key!r} that isn't a step number")
        later = [i for i, k in enumerate(order) if step_order(k) and step_order(k) > mine_key]
        order.insert(later[0] if later else len(order), key)
    out = []
    for key in order:
        was, mine_row, their_row = base.get(key), mine.get(key), theirs_rows.get(key)
        if was is not None and (mine_row is None or their_row is None):
            raise Unresolvable(f"a row of step {key} in {name} was deleted")
        if mine_row == their_row or their_row == was:
            out.append(mine_row)
        elif mine_row == was:
            out.append(their_row)
        else:
            raise Unresolvable(f"both sides changed the step {key} row in {name}")
    return out


def fence(lines):
    text = "".join(l if l.endswith("\n") else l + "\n" for l in lines)
    ticks = "`" * max(3, max((len(m) for m in re.findall(r"`+", text)), default=0) + 1)
    return f"{ticks}\n{text}{ticks}"


OPEN_MARKER = re.compile(r"<{7}( |$)")
BASE_MARKER = re.compile(r"\|{7}( |$)")
MID_MARKER = re.compile(r"={7}$")
CLOSE_MARKER = re.compile(r">{7}( |$)")


def count_conflicted_lines(text):
    """Lines between <<<<<<< and >>>>>>> on both sides, without the markers and any diff3 base lines."""
    count, side = 0, None
    for line in text.splitlines():
        if OPEN_MARKER.match(line):
            side = "ours"
        elif side and BASE_MARKER.match(line):
            side = "base"
        elif side and MID_MARKER.match(line):
            side = "theirs"
        elif side and CLOSE_MARKER.match(line):
            side = None
        elif side in {"ours", "theirs"}:
            count += 1
    return count


def count_marker_lines(text):
    """Conflict marker lines: the <<<<<<< and >>>>>>> lines, and the ||||||| and ======= lines inside a region."""
    count, inside = 0, False
    for line in text.splitlines():
        if OPEN_MARKER.match(line):
            inside = True
            count += 1
        elif inside and (BASE_MARKER.match(line) or MID_MARKER.match(line)):
            count += 1
        elif CLOSE_MARKER.match(line):
            inside = False
            count += 1
    return count
