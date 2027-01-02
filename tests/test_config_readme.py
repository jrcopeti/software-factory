"""Fail when the Configuration table in templates/README.md drifts from templates/config.json.

Every top-level key of the template needs a row, and every value under it (strings, numbers,
booleans, null and the names of nested keys) must appear in those rows. A new key, a changed default
or a removed one fails here. The price table only needs a row, since it lists no model names.
"""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_VALUES = {"prices_usd_per_mtok"}


def table_rows(readme):
    section = readme.split("\n## Configuration\n", 1)[1].split("\n## ", 1)[0]
    rows = []
    for line in section.splitlines():
        if line.startswith("|") and not re.match(r"\|[-| ]+\|$", line):
            cells = [c.strip() for c in line.strip("|").split("|")]
            rows.append((re.findall(r"`([\w.]+)`", cells[0]), line))
    return rows[1:]  # drop the header


def leaves(value):
    """Every string, number and boolean under a value, and the keys of nested dicts."""
    if isinstance(value, dict):
        for key, item in value.items():
            yield str(key)
            yield from leaves(item)
    elif isinstance(value, list):
        for item in value:
            yield from leaves(item)
    else:
        yield value


class ReadmeConfigTest(unittest.TestCase):
    def test_table_matches_template(self):
        template = json.loads((ROOT / "templates" / "config.json").read_text())
        rows = table_rows((ROOT / "templates/README.md").read_text())
        problems = []
        for key, value in template.items():
            mine = [line for keys, line in rows if any(k.split(".")[0] == key for k in keys)]
            if not mine:
                problems.append(f"no row for {key}")
                continue
            if key in SKIP_VALUES:
                continue
            text = "\n".join(mine)
            for leaf in leaves(value):
                if leaf is None:
                    found = "`null`" in text
                elif isinstance(leaf, bool):
                    found = str(leaf).lower() in text
                elif isinstance(leaf, (int, float)):
                    found = f"`{leaf}`" in text
                else:
                    found = leaf in text
                if not found:
                    problems.append(f"{key}: {leaf!r} is not in the templates/README.md table")
        self.assertEqual([], problems, "templates/README.md Configuration table drifted from templates/config.json")

    def test_rows_name_real_keys(self):
        template = json.loads((ROOT / "templates" / "config.json").read_text())
        rows = table_rows((ROOT / "templates/README.md").read_text())
        unknown = [k for keys, _ in rows for k in keys if k.split(".")[0] not in template]
        self.assertEqual([], unknown, "templates/README.md table row for a key the template doesn't have")

    def test_order_matches_factory_config(self):
        # the repo's protected config may still hold this removed block, which the scripts ignore
        factory = [k for k in json.loads((ROOT / "factory" / "config.json").read_text()) if k != "conflicts"]
        template = list(json.loads((ROOT / "templates" / "config.json").read_text()))
        self.assertEqual(factory, template, "factory/config.json and templates/config.json keys differ")
        order = []
        for keys, _ in table_rows((ROOT / "templates/README.md").read_text()):
            top = keys[0].split(".")[0]
            if top not in order:
                order.append(top)
        self.assertEqual(template, order, "templates/README.md Configuration table is not in config key order")


if __name__ == "__main__":
    unittest.main()
