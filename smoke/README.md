# smoke

This folder holds fixtures and small modules for the factory's smoke runs. A smoke run is a real job taken end to end to check that the workflow works. Nothing here is part of the factory itself.

`smoke/reports.py` started as a copy of `factory/lib/reports.py`. Its functions fall into two groups.

Functions that take a file path:

- `first_line(path)` returns the first line of a file, or None when the file is missing.
- `header(path)` returns the `KEY: value` lines at the top of a file, up to the first blank line, with the keys upper-cased.
- `section(path, heading)` returns the body of a `## ` section in a file, or None.
- `fields(path)` returns the header with its keys sorted, or an empty dict when the file is missing. A file whose first line is blank also gives an empty dict, because `header` stops at the first blank line.
- `has_section(path, heading)` returns True when the file has the `## ` section named by `heading`, even if its body is empty. It returns False when the section is missing or when the file is missing.

Functions that take a string:

- `section_in(text, heading)` returns the body of a `## ` section in the string, or None.
- `unfenced(text)` returns the text with its code-fence lines indented, so they aren't read as Markdown.
- `headings(text)` returns the text of each `## ` heading outside code fences.

The fixtures for earlier smoke runs are:

- `resolver-blocked.txt`
- `resolver-happy.txt`
- `resolver-oversize.txt`
- `small-conflict.txt`

## Shortening a text

`shorten(text, limit)` in `smoke/shorten.py` keeps the first `limit` words of a text. A word is a run of non-whitespace characters. A text with `limit` words or fewer comes back unchanged.

A longer text ends in a count of the words left out, so the reader sees how much is missing:

```
shorten("the quick brown fox", 2)  # returns "the quick [+2 words]"
```

When one word is left out, the count is written `[+1 word]`. A `limit` below 1 raises `ValueError`.

## Running the tests

Run them from the repo root:

```
python3 -m unittest smoke/test_reports.py
```

You can also run one test class on its own, from the repo root:

```
python3 -m unittest smoke.test_reports.HeadingsTest
```

`factory/checks.sh` leaves these tests out on purpose, because `tests/run.py` discovers only `tests/`.
