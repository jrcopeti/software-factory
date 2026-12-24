"""Relative links and anchors in the public prose: each names a file that exists and a heading in it."""

import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit

SOURCE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOURCE / "factory"))
from lib.paths import matching

FENCE = re.compile(r"[\s>]*(`{3,}(?!.*`)|~{3,})")
# A code span (the `code` group) or an HTML comment, whichever starts first, so neither is read inside the other.
CODE_OR_COMMENT = re.compile(r"(?P<code>(?<!`)(?P<ticks>`+)(?!`)(?:(?!\n\s*\n).)+?(?<!`)(?P=ticks)(?!`))|<!--.*?-->",
                             re.DOTALL)
HEADING = re.compile(r"^ {0,3}#{1,6}[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$", re.MULTILINE)
LINKS = [
    re.compile(r"\]\(\s*<?((?:[^\s()<>]|\([^\s()]*\))+)"),  # inline links and images
    re.compile(r"^ {0,3}\[[^\]^][^\]]*\]:\s*<?([^\s>]+)", re.MULTILINE),  # reference definitions, not footnotes
    re.compile(r"<[a-zA-Z][^>]*?\s(?:src|href)\s*=\s*[\"']?((?<=[\"'])[^\"']+|[^\s\"'>]+)"),  # quoted or not
]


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


def link_problems(root, names):
    """One line per relative link in the named Markdown files with a dead target or a dead anchor."""
    problems = []
    for name in names:
        path = Path(root) / name
        text = CODE_OR_COMMENT.sub("", without_fences(path.read_text()))
        for link in [link for pattern in LINKS for link in pattern.findall(text)]:
            parts = urlsplit(link)
            if parts.scheme or parts.netloc:
                continue
            target = path.parent / unquote(parts.path) if parts.path else path
            if not target.exists():
                problems.append(f"{name}: {link}: no such file")
            elif parts.fragment:
                headings = anchors(target.read_text()) if target.suffix == ".md" else set()
                if unquote(parts.fragment) not in headings:
                    problems.append(f"{name}: {link}: no such heading")
    return problems


def prose_files():
    """The repo's Markdown files that prose_paths matches."""
    patterns = json.loads((SOURCE / "factory" / "config.json").read_text())["prose_paths"]
    names = sorted(str(p.relative_to(SOURCE)) for p in SOURCE.rglob("*.md"))
    return matching([n for n in names if not n.startswith(".worktrees/")], patterns)


class RepoLinksTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="factory-test-links-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def problems(self, text, **others):
        """The problems in docs/page.md with this text, beside a docs/<name>.md for each other text."""
        docs = self.tmp / "docs"
        docs.mkdir(exist_ok=True)
        (docs / "page.md").write_text(text)
        for name, other in others.items():
            (docs / f"{name}.md").write_text(other)
        return link_problems(self.tmp, ["docs/page.md"])

    def test_a_dead_file_is_reported(self):
        self.assertEqual(self.problems("See [the guide](gone.md).\n"), ["docs/page.md: gone.md: no such file"])

    def test_a_link_resolves_from_the_linking_files_folder(self):
        (self.tmp / "root.md").write_text("")
        self.assertEqual(self.problems("[up](../root.md) [here](root.md)\n"), ["docs/page.md: root.md: no such file"])

    def test_a_dead_anchor_in_the_same_file_is_reported(self):
        self.assertEqual(self.problems("# Page\n\n[x](#nope)\n"), ["docs/page.md: #nope: no such heading"])

    def test_a_dead_anchor_in_another_file_is_reported(self):
        self.assertEqual(self.problems("# Page\n\n[x](other.md#page)\n", other="# Other\n"),
                         ["docs/page.md: other.md#page: no such heading"])

    def test_a_valid_anchor_in_each_file_is_not_reported(self):
        self.assertEqual(self.problems("# My page\n\n[x](#my-page) [y](other.md#the-other)\n", other="## The other\n"), [])

    def test_a_repeated_heading_gets_a_number(self):
        page = "# Use\n\n## Use\n\n## Use\n\n[a](#use) [b](#use-1) [c](#use-2) [d](#use-3)\n"
        self.assertEqual(self.problems(page), ["docs/page.md: #use-3: no such heading"])

    def test_a_heading_with_punctuation_code_and_a_link(self):
        page = ("## What's `job_next`, and why?\n\n## A - b\n\n## See [the docs](https://example.com)\n\n"
                "[a](#whats-job_next-and-why) [b](#a---b) [c](#see-the-docs)\n")
        self.assertEqual(self.problems(page), [])

    def test_a_folder_link_is_valid(self):
        (self.tmp / "docs" / "adr").mkdir(parents=True)
        self.assertEqual(self.problems("[decisions](adr/)\n"), [])

    def test_an_http_link_is_skipped(self):
        self.assertEqual(self.problems("[a](https://example.com/gone.md#x) [b](http://example.com)\n"), [])

    def test_a_link_in_code_is_skipped(self):
        page = "```md\n[a](gone.md)\n```\n\n   ~~~\n   [b](gone.md)\n   ~~~\n\nWrite `[c](gone.md)` or ``[d](gone.md) ` ``.\n"
        self.assertEqual(self.problems(page), [])

    def test_only_a_matching_line_closes_a_fence(self):
        page = "````md\n```\n~~~~\n```` md\n[a](gone.md)\n`````\n[b](lost.md)\n"
        self.assertEqual(self.problems(page), ["docs/page.md: lost.md: no such file"])

    def test_a_link_after_code_is_checked(self):
        page = "```sh\nls\n```\n\n`code` then [a](gone.md) and `more`\n"
        self.assertEqual(self.problems(page), ["docs/page.md: gone.md: no such file"])

    def test_a_hash_line_in_a_fence_is_not_a_heading(self):
        self.assertEqual(self.problems("```sh\n# setup\n```\n\n[x](#setup)\n"), ["docs/page.md: #setup: no such heading"])

    def test_images_reference_definitions_and_html_are_checked(self):
        page = ('<p align="center"><img src="logo.png" width="300"></p>\n\n<a href="gone.md">x</a>\n\n'
                "![shot](shot.png)\n\n[![badge](badge.png)](page.md)\n\n[ref]: missing.md\n")
        self.assertEqual(sorted(self.problems(page)), [
            f"docs/page.md: {link}: no such file"
            for link in ("badge.png", "gone.md", "logo.png", "missing.md", "shot.png")])

    def test_an_unquoted_html_target_is_checked(self):
        page = "<a class=x href=page.md>a</a> <a href=gone.md>b</a> <img src=gone.png>\n"
        self.assertEqual(self.problems(page), [
            "docs/page.md: gone.md: no such file", "docs/page.md: gone.png: no such file"])

    def test_a_link_or_heading_in_an_html_comment_is_skipped(self):
        page = "<!-- [a](gone.md)\n\n# Draft\n-->\n\n[b](#draft) [c](lost.md)\n"
        self.assertEqual(self.problems(page), [
            "docs/page.md: #draft: no such heading", "docs/page.md: lost.md: no such file"])

    def test_comment_marks_in_code_hide_nothing(self):
        page = "## The `<!--` mark\n\n[a](#the----mark) [b](gone.md) and `-->`\n"
        self.assertEqual(self.problems(page), ["docs/page.md: gone.md: no such file"])

    def test_a_valid_html_image_is_not_reported(self):
        (self.tmp / "docs").mkdir()
        (self.tmp / "docs" / "the logo.png").write_bytes(b"\x89PNG")
        self.assertEqual(self.problems('<img src="the logo.png">\n'), [])

    def test_the_real_public_prose_has_no_dead_link(self):
        names = prose_files()
        self.assertIn("README.md", names)
        self.assertIn("templates/README.md", names)
        self.assertEqual(link_problems(SOURCE, names), [])


if __name__ == "__main__":
    unittest.main()
