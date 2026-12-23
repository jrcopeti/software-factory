"""A word count of free text, where a word is a run of non-whitespace characters."""


def word_count(text):
    """Return the number of runs of non-whitespace characters in `text`.
    Punctuation counts as a word. An empty or all-whitespace string gives 0."""
    return len(text.split())
