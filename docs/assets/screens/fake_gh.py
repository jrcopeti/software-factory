#!/usr/bin/env python3
"""A stand-in `gh` for capture.py: answers `gh pr view <n> --json ...` from the JSON file named by
SCREENS_PR_STATES, which maps a PR number to its answer. Any other call exits 1. It never runs the real gh."""

import json
import os
import sys

args = sys.argv[1:]
if len(args) >= 4 and args[:2] == ["pr", "view"] and args[3] == "--json":
    with open(os.environ["SCREENS_PR_STATES"]) as f:
        states = json.load(f)
    if args[2] in states:
        print(json.dumps(states[args[2]]))
        sys.exit(0)
sys.exit(f"fake gh: no answer for: gh {' '.join(args)}")
