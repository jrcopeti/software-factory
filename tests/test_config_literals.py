"""Fail on a config-owned value written bare in the in-scope prose and prompts.

The checked values are read from factory/config.json and templates/config.json (the defaults an
install starts from), never hard-coded: model names, the
label values, the first port, the path-list entries that are globs or dotfiles, the test_paths
globs, and the small numbers only in phrases ("more than N files", "default N",
"concurrency ... is N", "max_rounds N", "max_mutants N", "N mutants"). Scanned: skill bodies, agent prompts, AGENTS.md, INSTALL.md, factory/conventions.md,
factory/project.md, GLOSSARY.md, README.md, docs/dashboard.md, docs/agents.md and templates/*.md, without a
leading YAML frontmatter block.

Kept defaults live in tests/config_literals.allow, one entry per line, "#" starts a comment:

    path: literal                  allow that literal on every line of the file
    path: literal | line-text      allow it only on lines that contain line-text

An entry that no longer matches anything fails the test.
"""

import json
import re
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_preflight():
    """factory/bin/preflight as a module, for its frontmatter_model (the one parser).

    Exec'd from source, so no __pycache__ lands in factory/bin/ (the harness copies that folder).
    """
    path = ROOT / "factory" / "bin" / "preflight"
    module = types.ModuleType("preflight")
    module.__file__ = str(path)
    exec(compile(path.read_text(), str(path), "exec"), module.__dict__)
    return module


frontmatter_model = load_preflight().frontmatter_model
ALLOW = ROOT / "tests" / "config_literals.allow"
GLOBS = [
    ".claude/skills/*/SKILL.md",
    ".claude/skills/*/references/*.md",
    ".claude/agents/*.md",
    "AGENTS.md",
    "INSTALL.md",
    "factory/conventions.md",
    "factory/project.md",
    "GLOSSARY.md",
    "README.md",
    "docs/dashboard.md",
    "docs/agents.md",
    "templates/*.md",
]


def strings(value):
    """Every distinct string under a nested config value."""
    if isinstance(value, str):
        return {value}
    if isinstance(value, dict):
        value = value.values()
    return {s for item in value for s in strings(item)}


def patterns(config):
    """(literal, compiled regex) pairs built from the config."""
    found = []

    def add(literal, regex):
        found.append((literal, re.compile(regex)))

    models = set()
    for key in ("models", "routing", "surface_reviewers"):
        models |= strings(config.get(key, {}))
    models |= strings(config.get("pr_tour", {}).get("model", []))
    for name in sorted(models):
        add(name, rf"\b{re.escape(name)}\b")

    labels = config["labels"]
    for key in ("needs_info", "needs_human", "approved"):
        add(labels[key], re.escape(labels[key]))
    queue = re.escape(labels["queue"])
    add(f"`{labels['queue']}`", rf"`{queue}`")
    add(f"label {labels['queue']}", rf"\blabel {queue}\b")

    add(str(config["ports"]["base"]), rf"\b{config['ports']['base']}\b")

    over = config["pr_tour"]["when_files_over"]
    add(f"more than {over} files", rf"\bmore than {over} files\b")
    add(f"({over})", rf"\({over}\)")
    n = config["concurrency"]
    add(f"default {n}", rf"\bdefaults? {n}\b")
    add(f"concurrency is {n}", rf"\bconcurrency\b[^.\n]{{0,40}}\b(?:is|to|=) {n}\b")
    add(f"max_rounds {config['max_rounds']}", rf"\bmax_rounds\W{{1,8}}{config['max_rounds']}\b")
    cap = config.get("mutant", {}).get("max_mutants")
    if cap is not None:
        add(f"max_mutants {cap}", rf"\bmax_mutants\W{{1,8}}{cap}\b")
        add(f"{cap} mutants", rf"\b{cap} (?:new )?mutants\b")

    for entry in config.get("test_paths", []):
        add(entry, rf"(?<![\w.*/]){re.escape(entry)}(?![\w*])")

    for key in ("protected_paths", "escalate_paths"):
        for entry in config.get(key, []):
            if "*" in entry or entry.rsplit("/", 1)[-1].startswith("."):
                add(entry, rf"(?<![\w.]){re.escape(entry)}(?!\w)")
    return found


def body_lines(text):
    """(line number, line) pairs, skipping a leading YAML frontmatter block."""
    lines = text.splitlines()
    start = 0
    if lines and lines[0] == "---":
        for i in range(1, len(lines)):
            if lines[i] == "---":
                start = i + 1
                break
    return [(i + 1, lines[i]) for i in range(start, len(lines))]


def scan(text, *configs):
    """(line number, literal, line) for each bare literal in text, from any of the configs."""
    found = {}
    for config in configs:
        found.update(patterns(config))
    hits = []
    for number, line in body_lines(text):
        for literal, regex in found.items():
            if regex.search(line):
                hits.append((number, literal, line))
    return hits


def files():
    return sorted(p for pattern in GLOBS for p in ROOT.glob(pattern))


def allowlist():
    entries = []
    for raw in ALLOW.read_text().splitlines():
        raw = raw.split("#", 1)[0].strip()
        if not raw:
            continue
        path, rest = raw.split(":", 1)
        literal, _, line_text = rest.partition("|")
        entries.append((path.strip(), literal.strip(), line_text.strip()))
    return entries


class ConfigLiteralsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = json.loads((ROOT / "factory" / "config.json").read_text())
        cls.template = json.loads((ROOT / "templates" / "config.json").read_text())

    def test_no_bare_literals(self):
        allowed = allowlist()
        used = set()
        bare = []
        for path in files():
            rel = str(path.relative_to(ROOT))
            for number, literal, line in scan(path.read_text(), self.config, self.template):
                ok = [
                    e for e in allowed
                    if e[0] == rel and e[1] == literal and e[2] in line
                ]
                used.update(ok)
                if not ok:
                    bare.append(f"{rel}:{number}: {literal}")
        self.assertEqual([], bare, "bare config-owned literal; use the key or allowlist it")
        self.assertEqual([], [e for e in allowed if e not in used], "stale allowlist entry")

    def test_agent_frontmatter_model_matches_the_config(self):
        """Claude Code reads a frontmatter model at load time, never config.json; they must agree."""
        allowed = {name: {model} for name, model in self.config["models"].items()}
        for table in ("routing", "surface_reviewers"):
            for reviewers in self.config[table].values():
                for name, model in reviewers.items():
                    allowed.setdefault(f"reviewer-{name}", set()).add(model)
        wrong = []
        for path in sorted((ROOT / ".claude/agents").glob("*.md")):
            model = frontmatter_model(path)
            if model is not None and model not in allowed.get(path.stem, set()):
                wrong.append(f"{path.name}: model {model}, config has {sorted(allowed.get(path.stem, []))}")
        self.assertEqual([], wrong, "an agent's frontmatter model differs from factory/config.json")

    def test_skill_frontmatter_model_matches_both_configs(self):
        """The planning skills run on models.<name>; Claude Code reads only their frontmatter."""
        wrong = []
        for name in ("plan-epic", "add-step"):
            model = frontmatter_model(ROOT / ".claude/skills" / name / "SKILL.md")
            for label, config in (("factory", self.config), ("templates", self.template)):
                if model != config["models"].get(name):
                    wrong.append(f"{name}: frontmatter {model!r}, {label}/config.json {config['models'].get(name)!r}")
        self.assertEqual([], wrong)

    def test_scanner_flags_a_model_name_in_a_skill(self):
        skill = (ROOT / ".claude/skills/factory/SKILL.md").read_text()
        hits = scan(skill + "\nintake (opus)\n", self.config)
        self.assertIn("opus", [h[1] for h in hits if h[2] == "intake (opus)"])

    def test_the_dashboard_guide_is_scanned(self):
        self.assertIn(ROOT / "docs" / "dashboard.md", files())

    def test_the_agents_guide_is_scanned(self):
        self.assertIn(ROOT / "docs/agents.md", files())

    def test_frontmatter_is_skipped(self):
        text = "---\nmodel: opus\n---\nbody\n"
        self.assertEqual([], scan(text, self.config))

    def test_scanner_flags_the_mutant_cap_and_a_test_paths_glob(self):
        config = json.loads(json.dumps(self.config))
        config["mutant"] = {"max_mutants": 7}
        config["test_paths"] = ["*_spec.*"]
        text = "Plant at most 7 mutants.\nmax_mutants: 7\nmatches `*_spec.*`\nPlant 70 mutants.\n"
        found = [(h[0], h[1]) for h in scan(text, config)]
        self.assertEqual([(1, "7 mutants"), (2, "max_mutants 7"), (3, "*_spec.*")], found)

    def test_literals_come_from_the_config(self):
        config = json.loads(json.dumps(self.config))
        config["labels"]["approved"] = "ready-to-ship"
        config["models"]["intake"] = "haiku"
        text = "label ready-to-ship and haiku and factory:approved\n"
        found = {h[1] for h in scan(text, config)}
        self.assertEqual({"ready-to-ship", "haiku"}, found)


if __name__ == "__main__":
    unittest.main()
