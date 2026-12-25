"""The root README's shape: its sections in order, short paragraphs, short lines and a full Contents list."""

import re
import unittest
from pathlib import Path

from tests.markdown_text import CODE_OR_COMMENT, anchors, without_fences

SOURCE = Path(__file__).resolve().parents[1]
SECTIONS = ["Why use it", "Contents", "What it is", "Getting started", "How to use it",
            "How a change gets through", "Stages", "Follow one issue", "Commands", "Configuration",
            "The dashboard", "What it costs", "The brain", "Guardrails", "Troubleshooting", "More"]
MAX_PARAGRAPH = 6
MAX_LINE = 100
STARTS_PARAGRAPH = re.compile(r"^ {0,3}#{1,6}[ \t]|^\s*(?:[-*+]|\d+\.)[ \t]")
HOLDS_LINK = ("](", "<img", "<a ")
SECTION = re.compile(r"^ {0,3}##[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$")


def problems(text):
    """One line per shape problem in the README text."""
    found = []
    lines = without_fences(text).splitlines()
    heads = [(n, SECTION.match(line)[1]) for n, line in enumerate(lines) if SECTION.match(line)]
    sections = [section for _, section in heads]
    if sections != SECTIONS:
        found.append(f"sections are {sections}, not {SECTIONS}")
    start, size = 0, 0
    for number, line in enumerate(lines + [""], 1):
        table = line.lstrip().startswith("|")
        if not line.strip() or table or STARTS_PARAGRAPH.match(line):
            if size > MAX_PARAGRAPH:
                found.append(f"line {start}: paragraph of {size} lines, more than {MAX_PARAGRAPH}")
            size = 0
        if line.strip() and not table:
            start, size = (number, 1) if size == 0 else (start, size + 1)
            if len(line) > MAX_LINE and not any(mark in line for mark in HOLDS_LINK):
                found.append(f"line {number}: {len(line)} characters, more than {MAX_LINE}")
    ends = [n for n, _ in heads[1:]] + [len(lines)]
    contents = "\n".join(line for (n, section), end in zip(heads, ends) if section == "Contents"
                         for line in lines[n:end])
    linked = set(re.findall(r"\]\(#([^)\s]+)\)", CODE_OR_COMMENT.sub("", contents)))
    for section in sections:
        anchor = next(iter(anchors(f"## {section}")))
        if section != "Contents" and anchor not in linked:
            found.append(f"Contents has no link to #{anchor}")
    return found


class RepoReadmeTest(unittest.TestCase):
    def setUp(self):
        self.readme = (SOURCE / "README.md").read_text()

    def added(self, text):
        """The problems in text that the real README doesn't have."""
        return [p for p in problems(text) if p not in problems(self.readme)]

    def test_the_real_readme_has_no_problems(self):
        self.assertEqual(problems(self.readme), [])

    def test_two_paragraphs_joined_into_seven_lines_are_reported(self):
        before = self.readme + "\none\ntwo\nthree\n\nfour\nfive\nsix\nseven\n"
        joined = self.readme + "\none\ntwo\nthree\nfour\nfive\nsix\nseven\n"
        start = len(self.readme.splitlines()) + 2
        self.assertEqual(self.added(before), [])
        self.assertEqual(self.added(joined), [f"line {start}: paragraph of 7 lines, more than 6"])

    def test_a_paragraph_of_six_lines_is_not_reported(self):
        self.assertEqual(self.added(self.readme + "\none\ntwo\nthree\nfour\nfive\nsix\n"), [])

    def test_a_table_ends_the_paragraph_above_it(self):
        text = self.readme + "\none\ntwo\nthree\nfour\n| x | y |\n| - | - |\nfive\nsix\nseven\n"
        self.assertEqual(self.added(text), [])

    def test_a_prose_line_of_101_characters_is_reported(self):
        text = self.readme + "\n" + "x" * 101 + "\n"
        line = len(self.readme.splitlines()) + 2
        self.assertEqual(self.added(text), [f"line {line}: 101 characters, more than 100"])

    def test_a_deleted_contents_entry_is_reported(self):
        contents = self.readme.split("\n## Contents\n", 1)[1].split("\n## ", 1)[0]
        entry = next(line for line in contents.splitlines() if "](#" in line)
        anchor = re.search(r"\]\(#([^)\s]+)\)", entry)[1]
        text = self.readme.replace(entry + "\n", "", 1)
        self.assertEqual(self.added(text), [f"Contents has no link to #{anchor}"])

    def test_a_contents_entry_in_a_comment_or_code_is_reported(self):
        contents = self.readme.split("\n## Contents\n", 1)[1].split("\n## ", 1)[0]
        entry = next(line for line in contents.splitlines() if "](#more)" in line)
        for hidden in ("<!-- " + entry + " -->", "- `[More](#more)`"):
            text = self.readme.replace(entry + "\n", hidden + "\n", 1)
            self.assertEqual(self.added(text), ["Contents has no link to #more"], hidden)

    def test_a_link_outside_contents_does_not_count(self):
        contents = self.readme.split("\n## Contents\n", 1)[1].split("\n## ", 1)[0]
        entry = next(line for line in contents.splitlines() if "](#commands)" in line)
        for section in ("Why use it", "What it is", "More"):
            text = self.readme.replace(entry + "\n", "", 1).replace(
                f"\n## {section}\n", f"\n## {section}\n\nSee [Commands](#commands).\n", 1)
            self.assertEqual(self.added(text), ["Contents has no link to #commands"], section)

    def test_a_heading_with_closing_hashes_is_the_same_section(self):
        self.assertEqual(self.added(self.readme.replace("\n## Commands\n", "\n## Commands ##\n", 1)), [])

    def test_a_line_indented_four_spaces_is_not_a_heading(self):
        self.assertEqual(self.added(self.readme + "\nExample:\n\n    ## Not a heading\n"), [])

    def test_a_renamed_heading_is_reported(self):
        text = self.readme.replace("\n## Commands\n", "\n## Commandz\n", 1)
        renamed = ["Commandz" if s == "Commands" else s for s in SECTIONS]
        self.assertEqual(self.added(text), [f"sections are {renamed}, not {SECTIONS}",
                                            "Contents has no link to #commandz"])

    def test_a_moved_heading_is_reported(self):
        text = (self.readme.replace("\n## Guardrails\n", "\n## @@\n", 1)
                .replace("\n## The brain\n", "\n## Guardrails\n", 1).replace("\n## @@\n", "\n## The brain\n", 1))
        moved = SECTIONS[:12] + ["Guardrails", "The brain"] + SECTIONS[14:]
        self.assertEqual(self.added(text), [f"sections are {moved}, not {SECTIONS}"])

    def test_an_extra_indented_heading_is_reported(self):
        for heading in (" ## Extra", "   ## Extra", "##\tExtra"):
            text = self.readme.replace("\n## More\n", f"\n{heading}\n\nText.\n\n## More\n", 1)
            self.assertIn("Contents has no link to #extra", self.added(text), heading)
            self.assertTrue(any(p.startswith("sections are ") for p in self.added(text)), heading)

    def test_an_indented_real_heading_is_not_reported(self):
        self.assertEqual(self.added(self.readme.replace("\n## Guardrails\n", "\n ## Guardrails\n", 1)), [])

    def test_a_long_table_row_is_not_reported(self):
        text = self.readme + "\n| Command | What it does |\n| --- | --- |\n| `x` | " + "y" * 120 + " |\n"
        self.assertEqual(self.added(text), [])

    def test_a_long_line_in_a_code_block_is_not_reported(self):
        text = self.readme + "\n```sh\n" + "echo " + "y" * 120 + "\n```\n"
        self.assertEqual(self.added(text), [])

    def test_a_long_line_with_a_link_is_not_reported(self):
        text = self.readme + "\nSee [the guide](https://example.com/" + "y" * 120 + ").\n"
        self.assertEqual(self.added(text), [])

    def test_a_long_line_with_an_html_image_or_link_is_not_reported(self):
        for line in ('<img src="docs/assets/x.png" alt="' + "y" * 120 + '">',
                     '<a href="docs/agents.md">' + "y" * 120 + "</a>"):
            self.assertEqual(self.added(self.readme + "\n" + line + "\n"), [], line)


if __name__ == "__main__":
    unittest.main()
