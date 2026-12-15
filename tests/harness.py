"""Shared helpers: a temp repo with copies of factory/bin/*, a fake `gh` first on PATH, and a local origin."""

import ast
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1]

FAKE_GH = '''#!{python}
"""Fake gh: answers from $FAKE_GH_DIR/fixtures.json and logs every call."""
import json, os, subprocess, sys
d = os.environ["FAKE_GH_DIR"]
args = sys.argv[1:]
with open(os.path.join(d, "calls.jsonl"), "a") as f:
    f.write(json.dumps(args) + "\\n")
fx = json.load(open(os.path.join(d, "fixtures.json")))
if any(args[:len(p)] == p for p in fx.get("fail", [])):  # a call the test makes fail, as gh does on a bad token
    sys.exit("HTTP 401: Bad credentials")
if args[:2] == ["issue", "view"]:
    print(json.dumps(fx["issues"][args[2]]))
elif args[:2] == ["issue", "list"]:
    print(json.dumps([{{"number": i["number"], "title": i["title"]}} for i in fx["issues"].values()
                      if i["state"] == "OPEN" and "factory" in [l["name"] for l in i["labels"]]]))
elif args[:2] == ["pr", "view"]:
    print(json.dumps(fx["prs"][args[2]]))
elif args[:2] == ["pr", "merge"]:
    refs = subprocess.run(["git", "--git-dir", fx["origin"], "for-each-ref", "--format=%(refname) %(objectname)"],
                          capture_output=True, text=True).stdout
    open(os.path.join(d, "origin-at-merge.txt"), "w").write(refs)
    fx["prs"][args[2]]["state"] = "MERGED"
    json.dump(fx, open(os.path.join(d, "fixtures.json"), "w"))
elif args[:2] == ["pr", "list"]:
    print(json.dumps(fx["pr_list"]))
elif args[:2] == ["api", "user"]:
    print(fx["user"])
elif args[:2] == ["api", "--paginate"]:
    for i in fx.get("api_issues", []):
        print(json.dumps(i))
'''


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
        (fakebin / "gh").write_text(FAKE_GH.format(python=sys.executable))
        (fakebin / "gh").chmod(0o755)
        (self.tmp / "gitconfig").write_text(
            "[user]\n\tname = Test\n[init]\n\tdefaultBranch = main\n"
            "[commit]\n\tgpgsign = false\n")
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
        bin_dir = self.repo / "factory" / "bin"
        bin_dir.mkdir(parents=True)
        for src in (SOURCE / "factory" / "bin").iterdir():
            if src.is_dir():  # __pycache__, left by running a script that imports leakcheck
                continue
            shutil.copy2(src, bin_dir / src.name)
        shutil.copy2(SOURCE / "factory" / "config.json", self.repo / "factory" / "config.json")
        # the tests assume the shipped defaults, whatever the owner set in the real config
        path = self.repo / "factory" / "config.json"
        config = json.loads(path.read_text())
        config["concurrency"] = 1
        config.pop("auto_merge", None)
        config.pop("brain", None)
        config["frontend"] = False
        config.pop("pr_body", None)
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

    def set_pr(self, number, state="OPEN", is_draft=False, checks=()):
        """checks are statusCheckRollup entries, as `gh pr view --json statusCheckRollup` prints them."""
        self.fixtures["prs"][str(number)] = {"state": state, "isDraft": is_draft, "statusCheckRollup": list(checks)}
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

    def patch_job(self, old, new):
        path = self.repo / "factory" / "bin" / "job"
        text = path.read_text()
        self.assertIn(old, text)
        path.write_text(text.replace(old, new))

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

    def job_bytes(self, job_id="001-add-dark-mode"):
        return (self.job_dir(job_id) / "job.json").read_bytes()

    def job_state(self, job_id="001-add-dark-mode"):
        return json.loads(self.job_bytes(job_id))

    # ---- running the copied scripts

    def job(self, *args, stdin=None):
        return self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "job", *args], stdin=stdin)

    def route(self, *args):
        return self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "route", *args])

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
    """`TRANSITIONS` from factory/bin/job, read from its source rather than imported."""
    tree = ast.parse((SOURCE / "factory" / "bin" / "job").read_text())
    return next(ast.literal_eval(node.value) for node in tree.body
                if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == "TRANSITIONS")


TRANSITIONS = transitions()


class ParityMixin:
    """Before each `job advance`, checks that `advance` refuses every non-exempt target but the one `job next`
    names, with job.json unchanged. After it, when the test advanced to the named stage, checks that it was
    accepted. An unknown job skips the checks, so the CLI's own refusal comes back."""

    def script(self):
        """The test repo's factory/bin/job, exec'd as a module so its rules are used, not a second copy that can drift."""
        script = self.repo / "factory" / "bin" / "job"
        module = types.ModuleType("job")
        module.__file__ = str(script)
        sys.path.insert(0, str(script.parent))  # for its `import leakcheck`
        try:
            exec(compile(script.read_text(), str(script), "exec"), module.__dict__)
        finally:
            sys.path.remove(str(script.parent))
        return module

    def review_open(self, job):
        """Whether a routed review this round is missing or malformed, by factory/bin/job's own missing_reviews and
        malformed_reviews."""
        module = self.script()
        return bool(module.missing_reviews(job) or module.malformed_reviews(job))

    def exempt(self, old, new, job):
        """Moves the orchestrator or the owner makes for reasons `job next` doesn't route."""
        sc = job.get("small_conflict") or {}
        return any((
            new == "merged",  # the owner merged the PR on GitHub
            new == "rejected" and old in {"needs-info", "needs-human", "approved"},  # `job reject`, the owner's call
            new == "build" and old in {"needs-human", "approved"},  # `job feedback`, the owner's call
            (old, new) == ("approved", "needs-human"),  # a PR closed without merging, or an escalation
            (old, new) == ("review", "needs-human") and self.review_open(job),  # a review still missing or malformed
            (old, new) == ("needs-info", "intake"),  # `job queue`, on the author's reply
            old == "gate" and sc and "merge" not in sc,  # an unpushed gated merge: the skill reports and stops
        ))

    def job(self, *args, stdin=None):
        if len(args) != 3 or args[0] != "advance":
            return super().job(*args, stdin=stdin)
        _, arg, target = args
        module, err = self.script(), io.StringIO()
        try:
            with contextlib.redirect_stderr(err):  # its `die` message; the CLI prints its own
                job_id = module.resolve(arg, lock=False)["id"]  # a job id or an issue number, by job's own rule
        except SystemExit:
            if not err.getvalue().startswith("job: no job"):
                raise
            return super().job(*args, stdin=stdin)  # no such job: nothing to check
        state = json.loads(self.job_bytes(job_id))
        old = state["stage"]
        res = super().job("next", job_id)
        self.assertEqual(res.returncode, 0, res.stderr)
        lines = res.stdout.splitlines()
        self.assertEqual([l.split(": ", 1)[0] for l in lines], ["stage", "run", "prompt"], res.stdout)
        named = lines[0].split(": ", 1)[1]
        for other in sorted(TRANSITIONS.get(old, set()) - {named}):
            if self.exempt(old, other, state):
                continue
            before = self.job_bytes(job_id)
            probe = super().job("advance", job_id, other)
            self.assertNotEqual(probe.returncode, 0, f"next names {named}, but advance accepted {old} → {other}")
            self.assertEqual(self.job_bytes(job_id), before, f"a refused advance {old} → {other} changed job.json")
        res = super().job(*args, stdin=stdin)
        if target == named != old:
            self.assertEqual(res.returncode, 0, f"next names {named}, but advance refused it: {res.stderr}")
        return res
