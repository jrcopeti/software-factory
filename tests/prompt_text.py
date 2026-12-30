"""The prompt-reading helpers the prompt tests share."""
import re

CONFIGS = ["templates/config.json", "factory/config.json"]


def brain_values(value):
    if isinstance(value, dict):
        for v in value.values():
            yield from brain_values(v)
    elif isinstance(value, list):
        for v in value:
            yield from brain_values(v)
    elif isinstance(value, str) and len(value) > 4:
        yield value


def digest_line(*names):
    """The sentence that ends the starting line of these digest readers."""
    return (f'Before anything else, {", ".join(names)}: read "## Every agent" and the section with your own name in '
            "digest.md in the job folder, and no other agent ever opens that file.")


def flat(text):
    """The text with every run of whitespace as one space and none at either end, so a rewrap changes nothing."""
    return " ".join(text.split())


def section(text, heading):
    """The text from `heading` up to the next `## ` heading."""
    match = re.search(rf"(?ms)^{re.escape(heading)}\n(.*?)(?=^## |\Z)", text)
    assert match, heading
    return match.group(1)
