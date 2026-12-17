#!/usr/bin/env bash
# The repo's checks. Exit 0 only when the branch is fit to review.
#
# The gate runs this script from the main checkout with the job's worktree as
# the working directory. Keep it fast, deterministic and non-interactive: no
# watch modes, no prompts, nothing that rewrites files.
set -euo pipefail

echo "== python syntax"
for f in factory/bin/* factory/lib/*.py factory/lib/*/*.py .claude/skills/*/scripts/*.py; do
  [ -f "$f" ] || continue
  if head -1 "$f" | grep -q python || [ "${f##*.}" = py ]; then
    python3 -c 'import ast, sys; ast.parse(open(sys.argv[1]).read(), sys.argv[1])' "$f"
  fi
done

echo "== json"
python3 -m json.tool factory/config.json > /dev/null

echo "== shell syntax"
for f in factory/checks.sh .githooks/*; do
  bash -n "$f"
done

if [ -d tests ]; then
  echo "== unit tests"
  # A job branch cut before tests/run.py existed is checked from its own worktree, which has no runner.
  if [ -f tests/run.py ]; then
    python3 tests/run.py
  else
    python3 -m unittest discover -s tests -t .
  fi
fi
