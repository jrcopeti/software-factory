# smoke

This folder holds fixtures and small modules for the factory's smoke runs. A smoke run is a real job taken end to end to check that the workflow works. Nothing here is part of the factory itself.

`smoke/reports.py` started as a copy of `factory/lib/reports.py`. These are its functions:

- `first_line(path)` returns the first line of a file, or None when the file is missing.
- `header(path)` returns the `KEY: value` lines at the top of a file, up to the first blank line, with the keys upper-cased.
- `section(path, heading)` returns the body of a `## ` section in a file, or None.
- `section_in(text, heading)` does the same for a string.
- `unfenced(text)` returns the text with its code-fence lines indented, so they aren't read as Markdown.
- `headings(text)` returns the text of each `## ` heading outside code fences.
- `fields(path)` returns the header with its keys sorted, or an empty dict when the file is missing. A file whose first line is blank also gives an empty dict, because `header` stops at the first blank line.
- `has_section(path, heading)` returns True when the file has the `## ` section named by `heading`, even if its body is empty. It returns False when the section is missing or when the file is missing.

The `.txt` files are fixtures for earlier smoke runs.

## Running the tests

Run them from the repo root:

```
python3 -m unittest smoke/test_reports.py
```

`factory/checks.sh` leaves these tests out on purpose, because `tests/run.py` discovers only `tests/`.
