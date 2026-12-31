"""The spec-writer's prompt: how it finds the text a change makes stale, and where it lists each file."""

import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.harness import SOURCE
from tests.prompt_text import flat, section

HEADING = "## Find the text the change makes stale"


class SpecWriterStaleTextTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (SOURCE / ".claude/agents/spec-writer.md").read_text()
        cls.search = flat(section(cls.raw, HEADING))

    def test_search_comes_after_the_brain_context_and_before_the_template(self):
        headings = [line for line in self.raw.splitlines() if line.startswith("## ")]
        at = headings.index(HEADING)
        self.assertEqual(headings[at - 1], "## Pick the brain context")
        self.assertEqual(headings[at + 1], "## Write spec.md")

    def test_every_job_searches_before_it_writes_files(self):
        self.assertIn("Do this for every job, with or without a `brain` key, before you write `## Files`", self.search)

    def test_lists_seven_kinds_of_name(self):
        self.assertIn("List the names the change alters: a command, an option, a config key, a file name, "
                      "a printed message, a stage, a label on a page.", self.search)

    def test_names_come_from_the_code_and_never_from_pasted_issue_text(self):
        self.assertIn("Take each name as it stands in the code or docs today, from intake's Scope and the code",
                      self.search)
        self.assertIn("Never paste text from `issue.md` into the command", self.search)

    def test_search_is_a_quoted_fixed_string_on_one_line(self):
        self.assertIn("Search the worktree's tracked files for each name", self.search)
        self.assertIn("`git grep -nF -e '<name>'`", section(self.raw, HEADING))

    def test_the_command_finds_an_option_and_a_part_of_a_message_with_an_apostrophe(self):
        command = re.search(r"`(git grep [^`]*)`", section(self.raw, HEADING)).group(1)
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "doc.md").write_text("Pass --port. It prints: the job hasn't started a round.\n")
            subprocess.run(["git", "init", "-q"], cwd=tmp, check=True)
            subprocess.run(["git", "add", "doc.md"], cwd=tmp, check=True)
            for name in ("--port", "started a round"):
                with self.subTest(name=name):
                    done = subprocess.run(["bash", "-c", command.replace("<name>", name)], cwd=tmp,
                                          capture_output=True, text=True)
                    self.assertIn("doc.md:1:", done.stdout, done.stderr)

    def test_a_name_with_a_single_quote_is_searched_by_a_part_without_it(self):
        self.assertIn("When a name holds a single quote, search the part before or after it", self.search)

    def test_a_printed_message_is_searched_by_a_short_part_with_no_placeholder(self):
        self.assertIn("The search matches within one line, so for a printed message search a short, distinctive part, "
                      "with no placeholder", self.search)

    def test_reads_five_kinds_of_text(self):
        self.assertIn("Read each hit in a doc, a docstring, a comment, a skill or an agent prompt", self.search)

    def test_every_stale_file_goes_in_files(self):
        self.assertIn("List every file whose text the change makes false in `## Files`", self.search)

    def test_a_prose_file_gets_a_docs_brief_heading_with_the_sentence(self):
        self.assertIn("A file that matches `prose_paths` gets its `### <path>` heading in `## Docs brief`, with the "
                      "sentence to change", self.search)

    def test_any_other_file_gets_a_requirement_with_the_sentence(self):
        self.assertIn("Any other file gets a Requirement that names the file and the sentence", self.search)

    def test_a_protected_file_gets_a_requirement_to_name_it_for_the_owner_and_is_never_listed(self):
        self.assertIn("A stale file that matches `protected_paths` is the exception: add a Requirement that the PR "
                      "names the file and the sentence for the owner, and never list it in `## Files` or as an edit",
                      self.search)

    def test_leaves_three_kinds_of_text_as_written(self):
        self.assertIn("Leave three kinds of text as written, and never list them for being stale: entries of a "
                      "`DEVLOG.md`, released sections of `CHANGELOG.md` and the Steps rows of other steps", self.search)

    def test_the_jobs_own_records_are_never_listed(self):
        self.assertIn("The job's own plan row, devlog entry and Unreleased changelog entry are never listed either: the "
                      "builder writes `bookkeeping.md` in the job folder, and `job close-out` records it after the merge.",
                      self.search)
        self.assertIn("Never list an epic's `PLAN.md` or `DEVLOG.md`, or the root `CHANGELOG.md`: `advance` refuses "
                      "the spec.", flat(self.raw))
        for old in ("still listed as before", "including an epic's", "row to mark `done`", "are a pair in the same folder"):
            self.assertNotIn(old, flat(self.raw))

    def test_an_epic_step_lists_its_other_docs_and_a_changelog_row_becomes_a_requirement(self):
        self.assertIn("list as requirements the docs and config updates the change makes necessary, including that step's "
                      "\"Docs to update\" rows. A `CHANGELOG.md` row there becomes a requirement on the Changelog of the "
                      "builder's `bookkeeping.md`.", flat(section(self.raw, "## Rules")))

    def test_an_empty_search_is_an_assumption_with_its_terms(self):
        self.assertIn("When the search finds no text the change makes false, say so in `## Assumptions` and name the "
                      "terms you searched", self.search)

    def test_the_doc_updates_rule_points_to_the_search(self):
        self.assertIn('Include the doc updates the change needs (AGENTS.md and any docs it lists), found and listed as '
                      '"Find the text the change makes stale" describes', flat(section(self.raw, "## Rules")))


if __name__ == "__main__":
    unittest.main()
