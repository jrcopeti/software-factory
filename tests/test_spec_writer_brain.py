import json
import re
import unittest

from tests.harness import SOURCE

PROMPT = ".claude/agents/spec-writer.md"
CONFIGS = ["templates/config.json", "factory/config.json"]


def brain_values(value):
    if isinstance(value, dict):
        for v in value.values():
            yield from brain_values(v)
    elif isinstance(value, list):
        for v in value:
            yield from brain_values(v)
    elif isinstance(value, str) and len(value) > 4:
        yield value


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

    def test_template_has_the_section_heading(self):
        self.assertRegex(self.text, r"(?m)^## Brain context$")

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
