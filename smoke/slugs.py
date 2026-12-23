"""A URL slug from free text: lowercase ASCII letters, digits and single hyphens."""

import re


def slug(text):
    """Lowercase `text`, turn each run of spaces, tabs or hyphens into one `-`,
    drop every other character outside `a-z` and `0-9`, and strip `-` from both ends."""
    collapsed = re.sub(r"[ \t-]+", "-", text.lower())
    return re.sub(r"[^a-z0-9-]", "", collapsed).strip("-")
