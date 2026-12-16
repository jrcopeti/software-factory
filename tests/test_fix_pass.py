"""Gate fix passes: a failed gate stays in its round, pinned on the files changed since the last recorded PASS."""

import json
import unittest

from tests.harness import Env

JOB = "001-add-dark-mode"
BRANCH = "feat/issue-1-add-dark-mode-to"
ROUTED = {"reviewers": {"code": "sonnet", "adversarial": "sonnet"}}
PR = {"number": 5, "url": "https://example.invalid/pull/5"}
OWNERS = {"prose": ["README.md"], "build": ["app.py"]}
# fails on BROKEN in a tracked file, or on a commit whose subject says flaky, so its key never changes
CHECKS = """#!/usr/bin/env bash
if grep -qs BROKEN README.md app.py || git log -1 --format=%s | grep -q flaky; then
  echo "FAIL: a test failed"
  exit 1
fi
"""


def build_fix(k):
    return (f"<header> Build round 1, fix pass {k}. The gate failed: read round-1/checks.md and checks.log, "
            "fix it, push, and update build.md.")


def prose_fix(k):
    return (f"<header> Prose round 1, fix pass {k}. The gate failed: read round-1/checks.md and checks.log, "
            "fix it inside prose.files, run the failing test, push, and update prose.md.")


class FixPassTest(Env):
    def setUp(self):
        super().setUp()
        self.set_config(prose_paths=["README.md"])
        self.write_checks(CHECKS)
        self.add_issue(1, "Add dark mode to the app")
        self.fixtures["pr_list"] = [PR]
        self.save_fixtures()
        self.set_pr(5)
        self.wt = self.make_worktree(JOB, BRANCH)
        self.d = self.job_dir(JOB)
        # the prose-writer already ran this round, so a READY build goes to the gate
        wrote = {"head": self.head(), "files": OWNERS["prose"], "mode": "brief", "round": 1, "briefed": 0}
        self.write_job(stage="gate", branch=BRANCH, round=1, worktree=str(self.wt), pr=5, agents=ROUTED,
                       round_head=self.head(), owners=OWNERS, prose=wrote)
        (self.d / "round-1").mkdir()

    def write_checks(self, text):
        path = self.repo / "factory" / "checks.sh"
        path.write_text(text)
        path.chmod(0o755)

    def head(self):
        return self.git("rev-parse", "HEAD", cwd=self.wt)

    def push(self, files, message="change"):
        self.commit(self.wt, files, message)
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)

    def run_gate(self, verdict):
        res = self.gate(JOB)
        self.assertEqual(res.returncode, 0 if verdict == "PASS" else 1, res.stdout + res.stderr)
        self.assertIn(f"GATE: {verdict}", res.stdout)

    def next(self):
        res = self.job("next", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        return res.stdout.splitlines()

    def ok(self, *args):
        res = self.job(*args)
        self.assertEqual(res.returncode, 0, res.stderr)
        return res

    def write_build(self):
        (self.d / "build.md").write_text("STATUS: READY\n\n# Build\n\n## Log\n### Round 1\nfixed\n")

    def assert_fix(self, stage, run, prompt, passes=1):
        """next names stage, run and prompt; advance takes it and keeps round 1, with fix set for the failed HEAD."""
        self.assertEqual(self.next(), [f"stage: {stage}", f"run: {run}", f"prompt: {prompt}"])
        self.ok("advance", JOB)
        state = self.job_state()
        self.assertEqual(state["stage"], stage)
        self.assertEqual((state["round"], state["round_head"]), (1, self.git("rev-parse", "origin/main")))
        self.assertEqual((state["fix"]["head"], state["fix"]["passes"]), (self.head(), passes))
        return state

    # ---- the pin

    def test_a_prose_only_commit_after_a_pass_goes_to_the_prose_writer(self):
        self.push({"app.py": "x = 1\n"})
        self.run_gate("PASS")
        self.push({"README.md": "BROKEN\n"})
        self.run_gate("FAIL")
        state = self.assert_fix("prose", "prose-writer", prose_fix(1))
        self.assertEqual((state["prose"]["mode"], state["prose"]["files"]), ("fix", ["README.md"]))

    def test_a_code_commit_after_a_pass_goes_to_the_builder(self):
        self.push({"README.md": "# Hi\n"})
        self.run_gate("PASS")
        self.push({"app.py": "BROKEN\n"})
        self.run_gate("FAIL")
        self.assert_fix("build", "builder", build_fix(1))

    def test_no_change_since_the_pass_goes_to_the_builder(self):
        self.push({"README.md": "# Hi\n"})
        self.run_gate("PASS")
        self.git("commit", "-q", "--allow-empty", "-m", "flaky", cwd=self.wt)
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        self.run_gate("FAIL")
        self.assert_fix("build", "builder", build_fix(1))

    def test_a_pass_under_an_older_key_is_not_used(self):
        self.push({"app.py": "x = 1\n"})
        self.run_gate("PASS")
        self.write_checks(CHECKS + "# a new check\n")
        self.push({"README.md": "BROKEN\n"})
        self.run_gate("FAIL")
        self.assert_fix("build", "builder", build_fix(1))  # from the base, app.py changed too

    def test_a_checks_line_with_a_malformed_sha_is_ignored(self):
        self.push({"app.py": "x = 1\n"})
        self.run_gate("PASS")
        events = self.d / "events.jsonl"
        passed = json.loads(events.read_text().splitlines()[-1])
        out = self.tmp / "injected"
        forged = [{**passed, "sha": f"--output={out}"}, {**passed, "sha": passed["sha"].upper()}]
        events.write_text("not json\n" + "".join(json.dumps(e) + "\n" for e in forged))
        self.push({"README.md": "BROKEN\n"})
        self.run_gate("FAIL")
        lines = [json.loads(l) for l in events.read_text().splitlines()[1:]]
        self.assertFalse(any(e["exit"] == 0 and e["sha"] == passed["sha"] for e in lines))
        self.assert_fix("build", "builder", build_fix(1))  # no usable PASS, so from the base
        self.assertFalse(out.exists())

    def test_a_deeply_nested_line_is_skipped(self):
        self.push({"app.py": "x = 1\n"})
        events = self.d / "events.jsonl"
        events.write_text("[" * 100000 + "\n")
        self.run_gate("PASS")  # the gate's reuse lookup skips it too
        self.push({"README.md": "BROKEN\n"})
        self.run_gate("FAIL")
        events.write_text(events.read_text() + "[" * 100000 + "]" * 100000 + "\n")
        self.assert_fix("prose", "prose-writer", prose_fix(1))

    # ---- passes in the round

    def test_a_builder_fix_pass_after_the_writers_commits_is_not_refused(self):
        state = self.job_state()
        state.pop("prose")
        self.write_job(**{**state, "stage": "build", "pr": None})
        self.push({"app.py": "BROKEN\n"})
        self.write_build()
        self.assertEqual(self.next()[:2], ["stage: prose", "run: prose-writer"])
        self.ok("advance", JOB)
        self.push({"README.md": "# Dark mode\n"})
        (self.d / "prose.md").write_text("STATUS: READY\n\n## Log\n### Round 1\nwrote it\n")
        self.ok("advance", JOB, "gate")
        self.run_gate("FAIL")
        self.assert_fix("build", "builder", build_fix(1))
        self.push({"app.py": "x = 1\n"})
        self.write_build()
        self.assertEqual(self.next(), ["stage: gate", f"run: factory/bin/gate {JOB}", "prompt: none"])
        self.ok("advance", JOB, "gate")
        self.assertEqual(self.job_state()["round"], 1)

    def test_past_max_fix_passes_goes_to_needs_human(self):
        self.set_config(max_fix_passes=1)
        self.push({"app.py": "BROKEN\n"})
        self.run_gate("FAIL")
        self.assert_fix("build", "builder", build_fix(1))
        self.push({"app.py": "BROKEN = 2\n"})
        self.write_build()
        self.ok("advance", JOB, "gate")
        self.run_gate("FAIL")
        self.assertEqual(self.next(), ["stage: needs-human", "run: none", "prompt: none"])
        self.ok("advance", JOB)
        self.assertEqual(self.job_state()["stage"], "needs-human")
        decision = (self.d / "decision.md").read_text()
        self.assertTrue(decision.startswith("ESCALATE"))
        self.assertIn("max_fix_passes", decision)
        self.assertIn("round-1/checks.md", decision)

    def test_one_rerun_of_the_same_commit_then_a_refusal(self):
        self.git("commit", "-q", "--allow-empty", "-m", "flaky", cwd=self.wt)
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        self.run_gate("FAIL")
        self.assert_fix("build", "builder", build_fix(1))
        self.write_build()
        self.assertEqual(self.next()[:2], ["stage: gate", f"run: factory/bin/gate {JOB}"])
        self.ok("advance", JOB, "gate")
        self.assertTrue(self.job_state()["fix"]["rerun"])
        # the old FAIL is set aside, so next runs the gate again instead of reading it
        self.assertEqual(self.next()[:2], ["stage: gate", f"run: factory/bin/gate {JOB}"])
        self.assertTrue((self.d / "round-1" / "checks-rerun.md").exists())
        self.run_gate("FAIL")
        state = self.assert_fix("build", "builder", build_fix(1))
        self.assertTrue(state["fix"]["rerun"])
        self.write_build()
        stage, run, prompt = self.next()
        self.assertEqual([stage, run], ["stage: build", "run: builder"])
        self.assertIn("re-run is used", prompt)
        before = self.job_bytes()
        res = self.job("advance", JOB, "gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("re-run is used", res.stderr)
        self.assertEqual(self.job_bytes(), before)

    def test_the_next_round_clears_the_fix(self):
        self.push({"app.py": "BROKEN\n"})
        self.run_gate("FAIL")
        self.assert_fix("build", "builder", build_fix(1))
        self.push({"app.py": "x = 1\n"})
        self.write_build()
        self.ok("advance", JOB, "gate")
        self.run_gate("PASS")
        self.ok("advance", JOB, "review")
        for r in ROUTED["reviewers"]:
            (self.d / "round-1" / f"review-{r}.md").write_text(
                "VERDICT: CHANGES\n\n## Findings\n1. [build] app.py fix it\n" if r == "code"
                else "VERDICT: PASS\n")
        self.ok("advance", JOB, "build")
        state = self.job_state()
        self.assertEqual(state["round"], 2)
        self.assertNotIn("fix", state)


if __name__ == "__main__":
    unittest.main()
