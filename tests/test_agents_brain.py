import json
import re
import unittest

from tests.harness import SOURCE
from tests.test_spec_writer_brain import CONFIGS, brain_values

AGENTS = sorted(
    p for p in (SOURCE / ".claude/agents").glob("*.md") if p.name != "spec-writer.md"
)


def section(text, heading):
    """The text from a `## heading` line to the next `## ` line."""
    match = re.search(rf"(?ms)^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", text)
    return match.group(1) if match else None


def read_list(text):
    return section(text, "Read") or section(text, "Read first")


class AgentsBrainTest(unittest.TestCase):
    def test_every_agent_reads_the_jobs_brain_files(self):
        self.assertTrue(AGENTS)
        for path in AGENTS:
            with self.subTest(agent=path.name):
                reads = read_list(path.read_text())
                self.assertIsNotNone(reads)
                self.assertIn("job.json", reads)
                self.assertIn("`brain` key", reads)

    def test_every_agent_but_intake_reads_the_brain_context(self):
        for path in AGENTS:
            if path.name == "intake.md":
                continue
            with self.subTest(agent=path.name):
                self.assertIn("Brain context", read_list(path.read_text()))

    def test_reviewer_code_fails_a_broken_guideline(self):
        text = (SOURCE / ".claude/agents/reviewer-code.md").read_text()
        look = section(text, "What to look for")
        line = next(ln for ln in look.splitlines() if "Brain context" in ln)
        block = look[look.index(line) :].split("\n- ")[0]
        self.assertIn("CHANGES", block)

    def test_conventions_have_the_precedence_line(self):
        text = (SOURCE / "factory/conventions.md").read_text()
        self.assertTrue(
            any(
                "AGENTS.md" in ln
                and "factory/project.md" in ln
                and "win over the brain" in ln
                for ln in text.splitlines()
            )
        )

    def test_profile_keeps_only_the_public_text_rule(self):
        text = (SOURCE / "factory/project.md").read_text()
        brain = section(text, "Brain")
        if brain is not None:
            for word in ("index", "taste", "guideline", "grep", "~/"):
                self.assertNotIn(word, brain)
        self.assertIn("never quote it", text)
        self.assertIn("Brain content", section(text, "Security"))

    def test_no_snapshot_or_brain_folder(self):
        for path in AGENTS:
            text = path.read_text()
            with self.subTest(agent=path.name):
                self.assertNotIn("snapshot", text)
                self.assertNotIn("<job folder>/brain/", text)

    def test_copies_no_brain_config_value(self):
        for name in CONFIGS:
            path = SOURCE / name
            if not path.exists():
                continue
            brain = json.loads(path.read_text()).get("brain") or {}
            for value in brain_values(brain):
                for agent in AGENTS:
                    with self.subTest(config=name, agent=agent.name, value=value):
                        self.assertNotIn(value, agent.read_text())


if __name__ == "__main__":
    unittest.main()
