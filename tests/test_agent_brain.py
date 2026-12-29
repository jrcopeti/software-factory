"""The agents' prompts read the brain only where they should, and copy none of its config."""

import json
import re
import sys
import unittest

from tests.harness import SOURCE
from tests.prompt_text import CONFIGS, brain_values, flat, section

sys.path.insert(0, str(SOURCE / "factory"))
from lib.brain import ROLES

READERS = ["builder", "reviewer-code"]
OTHERS = [
    "intake",
    "prose-writer",
    "approver",
    "recheck",
    "reviewer-security",
    "reviewer-ui",
    "reviewer-ux",
    "reviewer-adversarial",
    "reviewer-mutant",
    "reviewer-spec",
    "conflict-resolver",
]
PRECEDENCE = (
    "The repo's `AGENTS.md`, these conventions and `factory/project.md` win over the "
    "brain when they disagree."
)


def read_list(name):
    text = (SOURCE / f".claude/agents/{name}.md").read_text()
    heading = "## Read first" if "## Read first" in text else "## Read"
    return section(text, heading)


class AgentsBrainTest(unittest.TestCase):
    def test_readers_gate_on_the_brain_key(self):
        for name in READERS:
            with self.subTest(agent=name):
                items = read_list(name)
                for phrase in (
                    "job.json",
                    "`brain`",
                    "brain.path",
                    "read no brain",
                    "Brain context",
                ):
                    self.assertIn(phrase, items)

    def test_other_agents_read_no_brain(self):
        for name in OTHERS:
            with self.subTest(agent=name):
                items = read_list(name)
                for phrase in ("`brain`", "brain.path", "Brain context"):
                    self.assertNotIn(phrase, items)

    def test_readers_never_quote_and_copy_no_config(self):
        values = []
        for config in CONFIGS:
            path = SOURCE / config
            if path.exists():
                values += brain_values(json.loads(path.read_text()).get("brain") or {})
        for name in READERS:
            with self.subTest(agent=name):
                text = (SOURCE / f".claude/agents/{name}.md").read_text()
                self.assertIn("never quote, link or cite", text)
                self.assertNotIn("<job folder>/brain/", text)
                for value in values:
                    self.assertNotIn(value, text)

    def test_readers_name_the_lists_they_read(self):
        for name in READERS:
            with self.subTest(agent=name):
                items = read_list(name)
                for heading in ("`### Rules that apply`", "`### Notes`"):
                    self.assertIn(heading, items)

    def test_reviewer_code_fails_a_broken_guideline(self):
        text = (SOURCE / ".claude/agents/reviewer-code.md").read_text()
        looks = section(text, "## What to look for")
        self.assertIn("Brain context", looks)
        self.assertIn("`### Rules that apply`", looks)
        self.assertIn("CHANGES", looks)

    def test_conventions_have_the_precedence_line(self):
        self.assertIn(PRECEDENCE, (SOURCE / "factory/conventions.md").read_text())

    def test_profile_has_no_brain_reading_list(self):
        text = (SOURCE / "factory/project.md").read_text()
        for line in section(text, "## Brain").splitlines():
            self.assertFalse(line.startswith("- "), line)
        for phrase in ("~/brain", "index.md", "taste.md"):
            self.assertNotIn(phrase, text)
        self.assertIn(
            "Brain content in an issue, PR, commit, review or doc",
            section(text, "## Security"),
        )


PROMPT = ".claude/agents/spec-writer.md"


class SpecWriterBrainTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = (SOURCE / PROMPT).read_text()

    def test_required_phrases(self):
        for phrase in (
            "brain.context",
            "job brain-add",
            "brain.max_context",
            "## Brain context",
            "It never chooses, adds or skips a note.",
            "a pair in the same folder, `docs/<topic>/`",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.text)

    def test_reads_the_live_brain_through_job_json(self):
        for phrase in ("job.json", "brain.path"):
            self.assertIn(phrase, self.text)
        self.assertNotIn("<job folder>/brain/", self.text)
        self.assertNotIn("snapshot", self.text)

    def test_reads_a_note_before_adding_it_and_adds_only_one_with_a_passage(self):
        steps = section(self.text, "## Pick the brain context")
        step = flat(re.search(r"(?ms)^3\. (.*?)(?=^4\. )", steps).group(1))
        read, add = step.find("Read each candidate note"), step.find("`job brain-add <job-id> <path>`")
        self.assertNotEqual(read, -1)
        self.assertLess(read, add)
        self.assertIn("only for a note that gets a passage under `### Notes`", step)
        self.assertIn("Don't add a note with nothing for the job", step)

    def test_template_has_the_section_heading(self):
        self.assertRegex(self.text, r"(?m)^## Brain context$")

    def test_template_has_the_three_headings_in_order(self):
        template = section(self.text, "## Brain context")
        self.assertEqual(re.findall(r"(?m)^### .*$", template),
                         ["### Rules that apply", "### Not for this job", "### Notes"])

    def test_template_block_is_a_roles_line_then_a_quoted_passage(self):
        notes = section(self.text, "## Brain context").split("### Notes\n")[1]
        self.assertRegex(notes, r"\A#### <path>\nRoles: <role>, <role>\n(> .+\n)+\s*\Z")

    def test_roles_are_the_ones_the_check_knows(self):
        sentence = re.search(r"The roles are ([^.]*)\.", self.text).group(1)
        self.assertEqual(tuple(re.split(r",\s+|\s+and\s+", sentence)), ROLES)
        self.assertEqual(ROLES, ("builder", "prose-writer", "reviewer-code", "reviewer-spec", "reviewer-adversarial",
                                 "reviewer-mutant", "approver"))

    def test_no_number_next_to_a_key(self):
        self.assertIsNone(re.search(r"brain\.max_context\W{0,4}\d", self.text))
        self.assertIsNone(re.search(r"\d\W{0,4}brain\.max_context", self.text))

    def test_copies_no_brain_config_value(self):
        for name in CONFIGS:
            path = SOURCE / name
            if not path.exists():
                continue
            brain = json.loads(path.read_text()).get("brain") or {}
            for value in brain_values(brain):
                with self.subTest(config=name, value=value):
                    self.assertNotIn(value, self.text)


if __name__ == "__main__":
    unittest.main()
