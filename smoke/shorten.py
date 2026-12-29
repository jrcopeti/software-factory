"""A text cut to its first words, where a word is a run of non-whitespace characters."""

import re


def shorten(text, limit):
    """Return `text` cut after `limit` words, ending in a count of the words left out: `[+2 words]`.
    A text with `limit` words or fewer comes back unchanged.
    A `limit` below 1 raises `ValueError`."""
    if limit < 1:
        raise ValueError(f"limit must be at least 1, got {limit}")
    words = list(re.finditer(r"\S+", text))
    left_out = len(words) - limit
    if left_out <= 0:
        return text
    noun = "word" if left_out == 1 else "words"
    return f"{text[:words[limit - 1].end()]} [+{left_out} {noun}]"
