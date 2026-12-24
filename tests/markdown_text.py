"""The fenced-code and heading-anchor helpers the Markdown tests share."""

import re

FENCE = re.compile(r"[\s>]*(`{3,}(?!.*`)|~{3,})")
# A code span (the `code` group) or an HTML comment, whichever starts first, so neither is read inside the other.
CODE_OR_COMMENT = re.compile(r"(?P<code>(?<!`)(?P<ticks>`+)(?!`)(?:(?!\n\s*\n).)+?(?<!`)(?P=ticks)(?!`))|<!--.*?-->",
                             re.DOTALL)
HEADING = re.compile(r"^ {0,3}#{1,6}[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$", re.MULTILINE)


def without_fences(text):
    """The text with every line of a fenced code block blank."""
    lines, fence = [], None
    for line in text.splitlines():
        mark = FENCE.match(line)
        if fence is None:
            fence = mark and mark[1]
            lines.append("" if mark else line)
        else:
            lines.append("")
            if mark and mark[1].startswith(fence) and not line[mark.end():].strip():
                fence = None
    return "\n".join(lines)


def anchors(text):
    """The anchor GitHub gives each heading."""
    found = set()
    for heading in HEADING.findall(CODE_OR_COMMENT.sub(r"\g<code>", without_fences(text))):
        visible = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
        slug = re.sub(r"[^\w\- ]", "", visible.lower()).replace(" ", "-")
        name, repeat = slug, 0
        while name in found:
            repeat += 1
            name = f"{slug}-{repeat}"
        found.add(name)
    return found
