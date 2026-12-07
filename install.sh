#!/usr/bin/env bash
# One-line installer: clones a release tag, runs bin/software-factory from it, deletes the clone.
# Usage: curl -fsSL <raw url> | bash -s -- install <target> [--yes]
set -euo pipefail

# Each release PR sets this together with the version in the README's install URLs (a piped script cannot read its own URL).
DEFAULT_REF="v0.1.3"
REPO_URL="https://github.com/jrcopeti/software-factory"
ref="${SF_REF:-$DEFAULT_REF}"

if ! command -v git >/dev/null 2>&1; then
  echo "install.sh: git is required but was not found on PATH" >&2
  exit 1
fi
if ! command -v python3 >/dev/null 2>&1 \
  || ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' >/dev/null 2>&1; then
  echo "install.sh: python3 3.10 or newer is required but was not found on PATH" >&2
  exit 1
fi

# Make the target (the argument after the command word) absolute before changing directory.
args=()
want_target=0
for arg in "$@"; do
  if [ "$want_target" = 1 ] && [ "${arg#-}" = "$arg" ]; then
    case "$arg" in
      /*) ;;
      *) arg="$PWD/$arg" ;;
    esac
    want_target=0
  elif [ "$want_target" = 0 ]; then
    case "$arg" in
      install|update|doctor) want_target=1 ;;
    esac
  fi
  args+=("$arg")
done

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

status=0
git clone --depth 1 --branch "$ref" "$REPO_URL" "$tmp/software-factory" || status=$?
if [ "$status" = 0 ]; then
  python3 "$tmp/software-factory/bin/software-factory" "${args[@]+"${args[@]}"}" || status=$?
fi
exit "$status"
