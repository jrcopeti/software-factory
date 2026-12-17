"""Paths, config.json and constants shared by factory/bin/job and the lib modules.

Reads config.json once and indexes no key, so importing it works with any config.
"""

import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FACTORY = REPO / "factory"
JOBS = FACTORY / "jobs"
BIN = FACTORY / "bin"
CONFIG = json.loads((FACTORY / "config.json").read_text())
MARKER = "<!-- factory -->"

MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._\[\]-]*")  # an Agent-tool alias as one token, so `model=<name>` parses; same as factory/bin/preflight's
