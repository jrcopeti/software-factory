import json
import re
import unittest

from tests.harness import SOURCE
from tests.test_spec_writer_brain import CONFIGS, brain_values

READERS = ["builder", "reviewer-code"]
OTHERS = [
    "intake",
    "prose-writer",
    "approver",
    "reviewer-security",
    "reviewer-ui",
    "reviewer-ux",
    "reviewer-adversarial",
    "reviewer-spec",
    "conflict-resolver",
]
PRECEDENCE = (
    "The repo's `AGENTS.md`, these conventions and `factory/project.md` win over the "
    "brain when they disagree."
)


def section(text, heading):
    """The text from `heading` up to the next `## ` heading."""
    match = re.search(rf"(?ms)^{re.escape(heading)}\n(.*?)(?=^## |\Z)", text)
    assert match, heading
    return match.group(1)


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

    def test_reviewer_code_fails_a_broken_guideline(self):
        text = (SOURCE / ".claude/agents/reviewer-code.md").read_text()
        looks = section(text, "## What to look for")
        self.assertIn("Brain context", looks)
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
