"""The checks key shared by gate and job: which checks.sh and config a recorded checks run was judged by.

It hashes the main checkout's checks.sh and the config.json values of the top-level keys it names,
so a change to either makes the runs recorded before it stale.
"""

import hashlib
import json
import re


def checks_key(checks, config):
    """sha256 over the checks.sh at path checks and the config values of the top-level keys it names."""
    script = checks.read_bytes()
    text = script.decode(errors="replace")
    named = {k: v for k, v in config.items() if re.search(rf"(?<!\w){re.escape(k)}(?!\w)", text)}
    return hashlib.sha256(script + b"\0" + json.dumps(named, sort_keys=True).encode()).hexdigest()
