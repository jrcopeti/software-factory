"""Shared helpers: a temp repo with copies of factory/bin/* and factory/lib/*.py, a fake `gh` first on PATH, and a local origin."""

import ast
import atexit
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1]
BOOKKEEPING = "## Devlog\n\n- Built.\n\n## Changelog\n\nNone.\n"

FAKE_GH = '''#!{python}
"""Fake gh: answers from $FAKE_GH_DIR/fixtures.json and logs every call."""
import json, os, subprocess, sys, time
d = os.environ["FAKE_GH_DIR"]
args = sys.argv[1:]
with open(os.path.join(d, "calls.jsonl"), "a") as f:
    f.write(json.dumps(args) + "\\n")
fx = json.load(open(os.path.join(d, "fixtures.json")))
if any(args[:len(p)] == p for p in fx.get("fail", [])):  # a call the test makes fail, as gh does on a bad token
    sys.exit("HTTP 401: Bad credentials")
once = next((p for p in fx.get("fail_once", []) if args[:len(p)] == p), None)
if once:  # fails the first matching call only
    fx["fail_once"].remove(once)
    json.dump(fx, open(os.path.join(d, "fixtures.json"), "w"))
    sys.exit("HTTP 502: Bad Gateway")
if args[:2] == ["issue", "view"]:
    print(json.dumps(fx["issues"][args[2]]))
elif args[:2] == ["issue", "list"]:  # honours --state and --label, ignores --search
    state = args[args.index("--state") + 1] if "--state" in args else "open"
    label = args[args.index("--label") + 1] if "--label" in args else None
    print(json.dumps([{{"number": i["number"], "title": i["title"]}} for i in fx["issues"].values()
                      if state in ("all", i["state"].lower()) and label in [None, *[l["name"] for l in i["labels"]]]]))
elif args[:2] == ["pr", "view"]:
    time.sleep(fx.get("pr_view_sleep", 0))  # a slow gh, for a test that must not wait on it
    pr = fx["prs"][args[2]]
    if "headRefName" in pr and "headRefOid" not in pr:  # the branch's commit on origin, unless the test sets another
        pr["headRefOid"] = subprocess.run(["git", "--git-dir", fx["origin"], "rev-parse", pr["headRefName"]],
                                          capture_output=True, text=True).stdout.strip()
    if "--json" in args and isinstance(pr, dict):  # as gh does, only the fields asked for
        asked = args[args.index("--json") + 1].split(",")
        pr = {{k: v for k, v in pr.items() if k in asked}}
    print(json.dumps(pr))
elif args[:2] == ["pr", "merge"]:
    refs = subprocess.run(["git", "--git-dir", fx["origin"], "for-each-ref", "--format=%(refname) %(objectname)"],
                          capture_output=True, text=True).stdout
    open(os.path.join(d, "origin-at-merge.txt"), "w").write(refs)
    fx["prs"][args[2]]["state"] = "MERGED"
    json.dump(fx, open(os.path.join(d, "fixtures.json"), "w"))
elif args[:2] == ["pr", "list"]:
    print(json.dumps(fx["pr_list"]))
elif args[:2] == ["pr", "create"]:  # opens a PR numbered one past every known one
    n = max([p["number"] for p in fx["pr_list"]] + [int(k) for k in fx["prs"]], default=0) + 1
    url = "https://example.invalid/pull/" + str(n)
    fx["pr_list"].append({{"number": n, "url": url, "headRefName": args[args.index("--head") + 1]}})
    json.dump(fx, open(os.path.join(d, "fixtures.json"), "w"))
    print(url)
elif args[:2] == ["api", "user"]:
    print(fx["user"])
elif args[:2] == ["api", "--paginate"] and "/pulls/" in args[2]:  # the files of a PR, one JSON object a line
    for f in fx.get("pr_files", {{}}).get(args[2].split("/pulls/")[1].split("/")[0], []):
        print(json.dumps(f))
elif args[:2] == ["api", "--paginate"]:
    for i in fx.get("api_issues", []):
        print(json.dumps(i))
'''


_SHARED = None
_TEMPLATES = {}


def shared_gh():
    """One fake gh per test process. macOS checks every new executable on its first run, which costs more than the test."""
    global _SHARED
    if _SHARED is None:
        _SHARED = Path(tempfile.mkdtemp(prefix="factory-test-gh-")) / "gh"
        atexit.register(shutil.rmtree, _SHARED.parent, ignore_errors=True)
        _SHARED.write_text(FAKE_GH.format(python=sys.executable))
        _SHARED.chmod(0o555)  # read-only: a test that needs another gh replaces its own link
    return _SHARED


class Env(unittest.TestCase):
    """Each test gets a fresh temp repo; scripts run from its copies, never the originals."""

    def setUp(self):
        self.tmp = Path(os.path.realpath(tempfile.mkdtemp(prefix="factory-test-")))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo = self.tmp / "repo"
        self.origin = self.tmp / "origin.git"
        self.gh_dir = self.tmp / "gh"
        self.gh_dir.mkdir()
        fakebin = self.tmp / "fakebin"
        fakebin.mkdir()
        (fakebin / "gh").symlink_to(shared_gh())
        (self.tmp / "gitconfig").write_text(
            "[user]\n\tname = Test\n[init]\n\tdefaultBranch = main\n"
            "[commit]\n\tgpgsign = false\n"
            # no background git process, so nothing changes a repo while it is copied as the template
            "[maintenance]\n\tauto = false\n[gc]\n\tauto = 0\n")
        self.env = {
            "PATH": f"{fakebin}{os.pathsep}{os.environ['PATH']}",
            "HOME": str(self.tmp),
            "GIT_CONFIG_GLOBAL": str(self.tmp / "gitconfig"),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_EMAIL": "",
            "GIT_COMMITTER_EMAIL": "",
            "CLAUDE_CONFIG_DIR": str(self.tmp / "claude"),
            "FAKE_GH_DIR": str(self.gh_dir),
        }
        self.fixtures = {"user": "owner", "origin": str(self.origin), "issues": {}, "prs": {}, "pr_list": []}
        self.save_fixtures()
        self.build_repo()

    def run_cmd(self, cmd, cwd=None, stdin=None):
        return subprocess.run([str(c) for c in cmd], cwd=cwd or self.repo, env=self.env,
                              input=stdin, capture_output=True, text=True)

    def git(self, *args, cwd=None):
        res = self.run_cmd(["git", *args], cwd=cwd)
        self.assertEqual(res.returncode, 0, res.stderr)
        return res.stdout.strip()

    def build_repo(self):
        """The base repo and its origin: built once per process and source, then copied for each test."""
        made = _TEMPLATES.get(SOURCE)
        if made is None:
            self.build_repo_from_scratch()
            keep = Path(tempfile.mkdtemp(prefix="factory-test-template-"))
            atexit.register(shutil.rmtree, keep, ignore_errors=True)
            no_locks = shutil.ignore_patterns("*.lock")
            shutil.copytree(self.repo, keep / "repo", symlinks=True, ignore=no_locks)
            shutil.copytree(self.origin, keep / "origin.git", symlinks=True, ignore=no_locks)
            _TEMPLATES[SOURCE] = (keep, str(self.tmp))
            return
        keep, built_in = made
        shutil.copytree(keep / "repo", self.repo, symlinks=True)
        shutil.copytree(keep / "origin.git", self.origin, symlinks=True)
        for name in ("config", "FETCH_HEAD"):  # the only files that name the origin, by its path under the first test's folder
            path = self.repo / ".git" / name
            path.write_text(path.read_text().replace(built_in, str(self.tmp)))
        self.git("update-index", "-q", "--refresh")  # a copied file has a new inode, which the index would read as a change

    def build_repo_from_scratch(self):
        bin_dir = self.repo / "factory" / "bin"
        bin_dir.mkdir(parents=True)
        for src in (SOURCE / "factory" / "bin").iterdir():
            if src.is_dir():  # __pycache__, left by running a script that imports leakcheck
                continue
            shutil.copy2(src, bin_dir / src.name)
        lib_dir = self.repo / "factory" / "lib"
        for src in (SOURCE / "factory" / "lib").rglob("*.py"):
            if "__pycache__" in src.parts:
                continue
            dest = lib_dir / src.relative_to(SOURCE / "factory" / "lib")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
        shutil.copy2(SOURCE / "factory" / "config.json", self.repo / "factory" / "config.json")
        # the tests assume the shipped defaults, whatever the owner set in the real config
        path = self.repo / "factory" / "config.json"
        config = json.loads(path.read_text())
        config["concurrency"] = 1
        config.pop("auto_merge", None)
        config.pop("brain", None)
        config["frontend"] = False
        config.pop("pr_body", None)
        if isinstance(config.get("dashboard"), dict):
            config["dashboard"].pop("eur_per_usd", None)
        config["routing"] = json.loads((SOURCE / "templates" / "config.json").read_text())["routing"]
        path.write_text(json.dumps(config, indent=2) + "\n")
        self.set_checks(0)
        (self.repo / ".githooks").mkdir()
        (self.repo / ".githooks" / "pre-commit").write_text("#!/bin/sh\n")
        (self.repo / ".gitignore").write_text("factory/jobs/\n.worktrees/\n")
        self.run_cmd(["git", "init", "-q", "--bare", self.origin], cwd=self.tmp)
        self.git("init", "-q")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "base")
        self.git("remote", "add", "origin", self.origin)
        self.git("push", "-q", "origin", "main")
        self.git("fetch", "-q", "origin")

    # ---- fixtures and the fake gh

    def save_fixtures(self):
        (self.gh_dir / "fixtures.json").write_text(json.dumps(self.fixtures))

    def add_issue(self, number, title, labels=("factory",), state="OPEN"):
        self.fixtures["issues"][str(number)] = {
            "number": number, "title": title, "body": "Do it.", "author": {"login": "someone"},
            "labels": [{"name": n} for n in labels], "state": state,
            "url": f"https://example.invalid/issues/{number}", "comments": [],
        }
        self.save_fixtures()

    def set_pr(self, number, state="OPEN", is_draft=False, checks=(), **fields):
        """checks are statusCheckRollup entries, as `gh pr view --json statusCheckRollup` prints them. With headRefName in
        fields, headRefOid is that branch's commit on origin."""
        self.fixtures["prs"][str(number)] = {"state": state, "isDraft": is_draft, "statusCheckRollup": list(checks),
                                             **fields}
        self.save_fixtures()

    def gh_calls(self):
        log = self.gh_dir / "calls.jsonl"
        return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []

    def assert_no_merge_call(self):
        for call in self.gh_calls():
            self.assertNotEqual(call[:2], ["pr", "merge"], f"gh was asked to merge: {call}")

    # ---- the temp repo's files

    def set_config(self, **changes):
        path = self.repo / "factory" / "config.json"
        config = json.loads(path.read_text())
        config.update(changes)
        path.write_text(json.dumps(config, indent=2) + "\n")

    def set_checks(self, code):
        path = self.repo / "factory" / "checks.sh"
        path.write_text(f"#!/usr/bin/env bash\nexit {code}\n")
        path.chmod(0o755)

    def set_scanners(self, gitleaks=0):
        """A fake gitleaks that prints its arguments and exits with this code, and the real private-values script."""
        path = self.tmp / "fakebin" / "gitleaks"
        path.write_text(f"#!/bin/sh\necho \"gitleaks output $*\" >&2\nexit {gitleaks}\n")
        path.chmod(0o755)
        shutil.copy2(SOURCE / ".githooks" / "private-values", self.repo / ".githooks" / "private-values")

    def set_private_value(self, value):
        info = self.repo / ".git" / "info"
        info.mkdir(exist_ok=True)
        (info / "private-values").write_text(f"{value}\n")

    def patch_job(self, old, new):
        factory = self.repo / "factory"
        paths = [factory / "bin" / "job", *(factory / "lib").rglob("*.py")]
        found = [path for path in paths if old in path.read_text()]
        self.assertEqual(len(found), 1, f"files with {old!r}: {found}")
        found[0].write_text(found[0].read_text().replace(old, new))

    def job_dir(self, job_id):
        return self.repo / "factory" / "jobs" / job_id

    def write_job(self, job_id="001-add-dark-mode", **fields):
        job = {
            "id": job_id, "issue": 1, "title": "Add dark mode to the app", "issue_url": "https://example.invalid/issues/1",
            "pr": None, "pr_url": None, "branch": None,
            "worktree": str(self.repo / ".worktrees" / job_id),
            "stage": "intake", "round": 0, "round_limit": 3,
            "intake": None, "agents": None, "gate": None, "reviews": {},
            "cost_usd": 0.0, "started": "2026-01-01T00:00:00Z", "ended": None,
        }
        job.update(fields)
        self.job_dir(job_id).mkdir(parents=True, exist_ok=True)
        (self.job_dir(job_id) / "job.json").write_text(json.dumps(job, indent=2) + "\n")
        return job

    def write_intake(self, job_id="001-add-dark-mode", decision="ACCEPT", type="feat", risk="low", surfaces="none"):
        (self.job_dir(job_id) / "intake.md").write_text(
            f"DECISION: {decision}\nTYPE: {type}\nRISK: {risk}\nSURFACES: {surfaces}\n\nReasons.\n")

    def write_records(self, job_id="001-add-dark-mode", body="Do it.", book=BOOKKEEPING):
        """The files a job needs to leave build besides build.md: issue.md with this body and bookkeeping.md."""
        (self.job_dir(job_id) / "issue.md").write_text(f"# Issue #1: T\n\n## Body\n\n> {body}\n")
        (self.job_dir(job_id) / "bookkeeping.md").write_text(book)

    def job_bytes(self, job_id="001-add-dark-mode"):
        return (self.job_dir(job_id) / "job.json").read_bytes()

    def job_state(self, job_id="001-add-dark-mode"):
        return json.loads(self.job_bytes(job_id))

    # ---- running the copied scripts

    def job(self, *args, stdin=None):
        return self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "job", *args], stdin=stdin)

    def route(self, *args):
        return self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "job", "route", *args])

    def gate(self, *args):
        return self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "gate", *args])

    # ---- branches for the gate

    def make_worktree(self, job_id, branch="test/issue-1-x"):
        path = self.repo / ".worktrees" / job_id
        self.git("worktree", "add", "-q", "-b", branch, path, "origin/main")
        return path

    def commit(self, worktree, files, message="change"):
        """files maps a path to its new content, or to None to delete it."""
        for name, content in files.items():
            path = worktree / name
            if content is None:
                path.unlink()
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content)
        self.git("add", "-A", cwd=worktree)
        self.git("commit", "-q", "-m", message, cwd=worktree)


def transitions():
    """`TRANSITIONS` from whichever of factory/bin/job and factory/lib/**/*.py assigns it, read from source rather than imported."""
    sources = [SOURCE / "factory" / "bin" / "job", *sorted((SOURCE / "factory" / "lib").rglob("*.py"))]
    return next(ast.literal_eval(node.value) for path in sources for node in ast.parse(path.read_text()).body
                if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == "TRANSITIONS")


TRANSITIONS = transitions()

