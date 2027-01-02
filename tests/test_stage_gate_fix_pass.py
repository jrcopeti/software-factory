"""Gate fix passes: a failed gate stays in its round, pinned on the files changed since the last recorded PASS."""

import json
import unittest

from tests.harness import SOURCE, Env
from tests.stage_env import ADVERSARIAL_PASS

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


def build_fix(k, since):
    return (f"<header> Build round 1, fix pass {k}. The gate failed: read round-1/checks.md and checks.log, "
            f"fix it, push, and update build.md. It is yours because of the files changed since {since}.")


def prose_fix(k, since):
    return (f"<header> Prose round 1, fix pass {k}. The gate failed: read round-1/checks.md and checks.log, "
            "fix it inside prose.files, run the failing test, push, and update prose.md. "
            f"It is yours because of the files changed since {since}.")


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
        self.write_records()
        (self.d / "round-1").mkdir()

    def write_checks(self, text):
        path = self.repo / "factory" / "checks.sh"
        path.write_text(text)
        path.chmod(0o755)

    def head(self):
        return self.git("rev-parse", "HEAD", cwd=self.wt)

    def since_pass(self, sha):
        return f"{sha[:7]}, the last recorded checks.sh pass"

    def since_base(self):
        return f"the merge base {self.git('rev-parse', 'origin/main')[:7]}"

    def force_push(self):
        self.git("push", "-q", "-f", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)

    def refused(self, *args, says):
        """advance with args is refused, saying says, and job.json is unchanged."""
        before = self.job_bytes()
        res = self.job("advance", JOB, *args)
        self.assertNotEqual(res.returncode, 0, res.stdout)
        self.assertIn(says, res.stderr)
        self.assertEqual(self.job_bytes(), before)
        return res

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

    def write_prose(self):
        (self.d / "prose.md").write_text("STATUS: READY\n\n## Log\n### Round 1\nfixed\n")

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
        passed = self.head()
        self.run_gate("PASS")
        self.push({"README.md": "BROKEN\n"})
        self.run_gate("FAIL")
        state = self.assert_fix("prose", "prose-writer", prose_fix(1, self.since_pass(passed)))
        self.assertEqual((state["prose"]["mode"], state["prose"]["files"]), ("fix", ["README.md"]))

    def test_a_code_commit_after_a_pass_goes_to_the_builder(self):
        self.push({"README.md": "# Hi\n"})
        passed = self.head()
        self.run_gate("PASS")
        self.push({"app.py": "BROKEN\n"})
        self.run_gate("FAIL")
        self.assert_fix("build", "builder", build_fix(1, self.since_pass(passed)))

    def test_no_change_since_the_pass_goes_to_the_builder(self):
        self.push({"README.md": "# Hi\n"})
        passed = self.head()
        self.run_gate("PASS")
        self.git("commit", "-q", "--allow-empty", "-m", "flaky", cwd=self.wt)
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        self.run_gate("FAIL")
        self.assert_fix("build", "builder", build_fix(1, self.since_pass(passed)))

    def test_a_pass_on_the_failed_commit_itself_is_skipped(self):
        # checks.sh passes on the README commit, but the gate fails it on a brain leak in README.md
        brain = self.tmp / "mybrain"  # HOME is self.tmp
        (brain / "notes").mkdir(parents=True)
        (brain / "inbox").mkdir()
        (brain / "inbox" / "one").write_text("inbox\n")
        (brain / "intents").mkdir()
        (brain / "intents" / "a.md").write_text("intent\n")
        block = json.loads((SOURCE / "templates" / "config.json").read_text())["brain"]
        secret = " ".join(f"alpha{i}" for i in range(block["leak_words"]))
        (brain / "notes" / "idea.md").write_text(f"Intro. {secret} end.\n")
        self.set_config(brain={**block, "path": "~/mybrain"})
        self.fixtures["prs"]["5"]["body"] = ""
        self.save_fixtures()
        self.push({"app.py": "x = 1\n"})
        passed = self.head()
        self.run_gate("PASS")
        self.push({"README.md": f"{secret}\n"})
        self.run_gate("FAIL")
        self.assertIn("## Leak check", (self.d / "round-1" / "checks.md").read_text())
        events = [json.loads(l) for l in (self.d / "events.jsonl").read_text().splitlines()]
        self.assertTrue(any(e.get("kind") == "checks" and e["sha"] == self.head() and e["exit"] == 0 for e in events))
        self.assert_fix("prose", "prose-writer", prose_fix(1, self.since_pass(passed)))

    def test_a_pass_under_an_older_key_is_not_used(self):
        self.push({"app.py": "x = 1\n"})
        self.run_gate("PASS")
        self.write_checks(CHECKS + "# a new check\n")
        self.push({"README.md": "BROKEN\n"})
        self.run_gate("FAIL")
        self.assert_fix("build", "builder", build_fix(1, self.since_base()))  # from the base, app.py changed too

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
        self.assert_fix("build", "builder", build_fix(1, self.since_base()))  # no usable PASS, so from the base
        self.assertFalse(out.exists())

    def test_a_pass_on_a_commit_that_is_not_an_ancestor_is_ignored(self):
        self.push({"app.py": "x = 1\n"})
        self.run_gate("PASS")  # a pass on a commit the force-push below drops
        self.git("reset", "-q", "--hard", "origin/main", cwd=self.wt)
        self.commit(self.wt, {"README.md": "BROKEN\n"}, "change")
        self.force_push()
        self.run_gate("FAIL")
        # from the dropped commit app.py changed too, so it would go to the builder
        self.assert_fix("prose", "prose-writer", prose_fix(1, self.since_base()))

    def test_the_pin_uses_the_last_pass_in_file_order(self):
        self.push({"app.py": "x = 1\n"})
        first = self.head()
        self.run_gate("PASS")
        self.push({"app.py": "x = 2\n"})
        self.run_gate("PASS")
        events = self.d / "events.jsonl"
        lines = events.read_text().splitlines()
        events.write_text("\n".join(reversed(lines)) + "\n")  # the pass on the first commit is now last
        self.push({"README.md": "BROKEN\n"})
        self.run_gate("FAIL")
        # from the first commit app.py changed too; from the second only README.md did
        self.assert_fix("build", "builder", build_fix(1, self.since_pass(first)))

    def test_a_deeply_nested_line_is_skipped(self):
        self.push({"app.py": "x = 1\n"})
        passed = self.head()
        events = self.d / "events.jsonl"
        events.write_text("[" * 100000 + "\n")
        self.run_gate("PASS")  # the gate's reuse lookup skips it too
        self.push({"README.md": "BROKEN\n"})
        self.run_gate("FAIL")
        events.write_text(events.read_text() + "[" * 100000 + "]" * 100000 + "\n")
        self.assert_fix("prose", "prose-writer", prose_fix(1, self.since_pass(passed)))

    def round_two_after_a_failing_merge(self, base, feedback):
        """Round 1 passed its gate, a pushed merge of base then failed it, and feedback began round 2.
        checks.sh wants README.md to name other.py once that exists. Returns the commit that passed."""
        self.write_checks("#!/usr/bin/env bash\ntest ! -e other.py || grep -q other.py README.md\n")
        self.push({"README.md": "# Hi\n", "app.py": "x = 1\n\n\n\ny = 1\n"})
        passed = self.head()
        self.run_gate("PASS")
        self.write_build()
        seed = self.make_worktree("seed", "test/seed")
        self.commit(seed, base)
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.git("fetch", "-q", "origin", cwd=self.wt)
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=self.wt)
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        self.run_gate("FAIL")
        (self.d / "decision-1.md").write_text("ESCALATE\n\nThe owner decides.\n")
        self.write_job(**{**self.job_state(), "stage": "needs-human"})
        res = self.job("feedback", JOB, stdin=feedback)
        self.assertEqual(res.returncode, 0, res.stderr)
        return passed

    def assert_round_two_pin(self, stage, prompt):
        """The gate fails on round 2's commit and the fix pass goes to stage with this round-1-worded prompt."""
        self.write_job(**{**self.job_state(), "stage": "gate"})
        self.run_gate("FAIL")
        run = {"prose": "prose-writer", "build": "builder"}[stage]
        self.assertEqual(self.next(), [f"stage: {stage}", f"run: {run}",
                                       f"prompt: {prompt.replace('round 1', 'round 2').replace('round-1', 'round-2')}"])

    def test_a_prose_only_round_after_a_failing_merge_goes_to_the_prose_writer(self):
        passed = self.round_two_after_a_failing_merge({"other.py": "z = 1\n"}, "1. [prose] README.md: name the new file\n")
        self.push({"README.md": "# Hi, there is a new file\n"})
        self.assert_round_two_pin("prose", prose_fix(1, self.since_pass(passed)))

    def test_a_file_changed_on_both_sides_of_a_failing_merge_still_counts(self):
        # the base makes the branch's change to app.py too, and one more, so the merge leaves the base's version
        seed = self.make_worktree("first", "test/first")
        self.commit(seed, {"app.py": "x = 0\n\n\n\ny = 1\n"})
        self.git("push", "-q", "origin", "test/first:main", cwd=seed)
        self.git("fetch", "-q", "origin")
        self.git("reset", "-q", "--hard", "origin/main", cwd=self.wt)
        self.write_job(**{**self.job_state(), "round_head": self.head()})
        passed = self.round_two_after_a_failing_merge({"other.py": "z = 1\n", "app.py": "x = 1\n\n\n\ny = 2\n"},
                                                     "1. [prose] README.md: name the new file\n")
        self.push({"README.md": "# Hi, there is a new file\n"})
        self.assert_round_two_pin("build", build_fix(1, self.since_pass(passed)))

    def test_no_change_but_the_failing_merges_goes_to_the_builder(self):
        passed = self.round_two_after_a_failing_merge({"other.py": "z = 1\n"}, "Go on.\n")
        self.git("commit", "-q", "--allow-empty", "-m", "nothing", cwd=self.wt)
        self.assert_round_two_pin("build", build_fix(1, self.since_pass(passed)))

    # ---- max_fix_passes

    def test_max_fix_passes_must_be_a_positive_whole_number(self):
        self.push({"app.py": "BROKEN\n"})
        self.run_gate("FAIL")
        path = self.repo / "factory" / "config.json"
        good = path.read_text()
        for value in (0, -1, "2", True, 1.5, None, "missing"):
            with self.subTest(value=value):
                config = json.loads(good)
                if value == "missing":
                    del config["max_fix_passes"]
                else:
                    config["max_fix_passes"] = value
                path.write_text(json.dumps(config))
                res = self.job("next", JOB)
                self.assertNotEqual(res.returncode, 0, res.stdout)
                self.assertIn("max_fix_passes", res.stderr)
                self.assertNotIn("Traceback", res.stderr)
                self.refused("build", says="max_fix_passes")

    # ---- advance follows the pin

    def test_advance_to_the_stage_the_pin_did_not_pick_is_refused(self):
        self.push({"app.py": "x = 1\n"})
        self.run_gate("PASS")
        self.push({"README.md": "BROKEN\n"})
        self.run_gate("FAIL")
        self.refused("build", says="next picks prose, not build")
        self.push({"app.py": "BROKEN\n"})
        self.run_gate("FAIL")
        self.refused("prose", says="next picks build, not prose")

    def test_advance_to_build_past_max_fix_passes_is_refused(self):
        self.set_config(max_fix_passes=1)
        self.push({"app.py": "BROKEN\n"})
        self.run_gate("FAIL")
        self.assert_fix("build", "builder", build_fix(1, self.since_base()))
        self.push({"app.py": "BROKEN = 2\n"})
        self.write_build()
        self.ok("advance", JOB, "gate")
        self.run_gate("FAIL")
        self.refused("build", says="next picks needs-human, not build")

    # ---- passes in the round

    def test_a_prose_fix_pass_end_to_end(self):
        self.push({"app.py": "x = 1\n"})
        passed = self.head()
        self.run_gate("PASS")
        self.push({"README.md": "BROKEN\n"})
        self.run_gate("FAIL")
        self.assert_fix("prose", "prose-writer", prose_fix(1, self.since_pass(passed)))
        # a writer commit outside prose.files is refused
        self.push({"README.md": "# Fixed\n", "app.py": "x = 2\n"})
        self.write_prose()
        stage, run, prompt = self.next()
        self.assertEqual([stage, run], ["stage: prose", "run: prose-writer"])
        self.assertIn("outside prose.files: app.py", prompt)
        self.refused("gate", says="outside prose.files: app.py")
        # undone, then a prose-only fix goes back to the gate in the same round
        self.git("reset", "-q", "--hard", "HEAD~1", cwd=self.wt)
        self.force_push()
        self.push({"README.md": "# Fixed\n"})
        self.write_prose()
        self.assertEqual(self.next(), ["stage: gate", f"run: factory/bin/gate {JOB}", "prompt: none"])
        self.ok("advance", JOB, "gate")
        self.run_gate("PASS")
        state = self.job_state()
        self.assertEqual((state["round"], state["fix"]["passes"]), (1, 1))

    def test_one_prose_rerun_then_a_refusal(self):
        self.push({"app.py": "x = 1\n"})
        passed = self.head()
        self.run_gate("PASS")
        self.push({"README.md": "BROKEN\n"})
        self.run_gate("FAIL")
        self.assert_fix("prose", "prose-writer", prose_fix(1, self.since_pass(passed)))
        self.write_prose()
        self.assertEqual(self.next()[:2], ["stage: gate", f"run: factory/bin/gate {JOB}"])
        self.ok("advance", JOB, "gate")
        self.assertEqual(self.job_state()["fix"]["rerun"], ["prose"])
        self.run_gate("FAIL")
        self.assert_fix("prose", "prose-writer", prose_fix(1, self.since_pass(passed)))
        self.write_prose()
        stage, run, prompt = self.next()
        self.assertEqual([stage, run], ["stage: prose", "run: prose-writer"])
        self.assertIn("re-run is used", prompt)
        self.refused("gate", says="re-run is used")

    def test_a_builder_fix_pass_after_the_writers_commits_is_not_refused(self):
        state = self.job_state()
        state.pop("prose")
        self.write_job(**{**state, "stage": "build", "pr": None})
        self.push({"app.py": "BROKEN\n"})
        self.write_build()
        self.assertEqual(self.next()[:2], ["stage: prose", "run: prose-writer"])
        self.ok("advance", JOB)
        self.push({"README.md": "# Dark mode\n"})
        self.write_prose()
        self.ok("advance", JOB, "gate")
        self.run_gate("FAIL")
        self.assert_fix("build", "builder", build_fix(1, self.since_base()))
        self.push({"app.py": "x = 1\n"})
        self.write_build()
        self.assertEqual(self.next(), ["stage: gate", f"run: factory/bin/gate {JOB}", "prompt: none"])
        self.ok("advance", JOB, "gate")
        self.assertEqual(self.job_state()["round"], 1)

    def test_fix_pass_two(self):
        self.push({"app.py": "BROKEN\n"})
        self.run_gate("FAIL")
        self.assert_fix("build", "builder", build_fix(1, self.since_base()))
        self.push({"app.py": "BROKEN = 2\n"})
        self.write_build()
        self.ok("advance", JOB, "gate")
        self.run_gate("FAIL")
        self.assert_fix("build", "builder", build_fix(2, self.since_base()), passes=2)

    def test_past_max_fix_passes_goes_to_needs_human(self):
        self.set_config(max_fix_passes=1)
        self.push({"app.py": "BROKEN\n"})
        self.run_gate("FAIL")
        self.assert_fix("build", "builder", build_fix(1, self.since_base()))
        self.push({"app.py": "BROKEN = 2\n"})
        self.write_build()
        self.ok("advance", JOB, "gate")
        self.run_gate("FAIL")
        self.assertEqual(self.next(), ["stage: needs-human", "run: none", "prompt: none"])
        self.ok("advance", JOB)
        self.assertEqual(self.job_state()["stage"], "needs-human")
        decision = (self.d / "decision-1.md").read_text()
        self.assertTrue(decision.startswith("ESCALATE"))
        self.assertIn("max_fix_passes", decision)
        self.assertIn("round-1/checks.md", decision)

    def test_one_rerun_of_the_same_commit_then_a_refusal(self):
        self.git("commit", "-q", "--allow-empty", "-m", "flaky", cwd=self.wt)
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        self.run_gate("FAIL")
        self.assert_fix("build", "builder", build_fix(1, self.since_base()))
        self.write_build()
        self.assertEqual(self.next()[:2], ["stage: gate", f"run: factory/bin/gate {JOB}"])
        self.ok("advance", JOB, "gate")
        self.assertEqual(self.job_state()["fix"]["rerun"], ["build"])
        # the old FAIL is set aside, so next runs the gate again instead of reading it
        self.assertEqual(self.next()[:2], ["stage: gate", f"run: factory/bin/gate {JOB}"])
        self.assertTrue((self.d / "round-1" / "checks-rerun.md").exists())
        self.run_gate("FAIL")
        state = self.assert_fix("build", "builder", build_fix(1, self.since_base()))
        self.assertEqual(state["fix"]["rerun"], ["build"])
        self.write_build()
        stage, run, prompt = self.next()
        self.assertEqual([stage, run], ["stage: build", "run: builder"])
        self.assertIn("re-run is used", prompt)
        self.refused("gate", says="re-run is used")
        # a new commit after the re-run is used goes to the gate as usual
        self.git("commit", "-q", "--allow-empty", "-m", "fix", cwd=self.wt)
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        self.write_build()
        self.assertEqual(self.next(), ["stage: gate", f"run: factory/bin/gate {JOB}", "prompt: none"])
        self.ok("advance", JOB, "gate")
        self.run_gate("PASS")

    def test_the_writer_may_rerun_after_the_builders_rerun(self):
        self.git("commit", "-q", "--allow-empty", "-m", "flaky", cwd=self.wt)
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        self.run_gate("FAIL")
        self.assert_fix("build", "builder", build_fix(1, self.since_base()))
        self.write_build()
        self.ok("advance", JOB, "gate")
        self.run_gate("FAIL")
        self.assert_fix("build", "builder", build_fix(1, self.since_base()))
        # the builder passes a fact with no commit, and the writer has nothing to change
        self.ok("brief-add", JOB, "README.md", "dark mode is on by default")
        self.write_build()
        self.assertEqual(self.next()[:2], ["stage: prose", "run: prose-writer"])
        self.ok("advance", JOB, "prose")
        self.write_prose()
        self.assertEqual(self.next(), ["stage: gate", f"run: factory/bin/gate {JOB}", "prompt: none"])
        self.ok("advance", JOB, "gate")
        self.assertEqual(self.job_state()["fix"]["rerun"], ["build", "prose"])
        # each agent has used its re-run, so the same loop again is refused, and the passes still count
        self.run_gate("FAIL")
        self.assert_fix("build", "builder", build_fix(1, self.since_base()))
        self.ok("brief-add", JOB, "README.md", "dark mode follows the system setting")
        self.write_build()
        self.ok("advance", JOB, "prose")
        self.write_prose()
        stage, run, prompt = self.next()
        self.assertEqual([stage, run], ["stage: prose", "run: prose-writer"])
        self.assertIn("re-run is used", prompt)
        self.refused("gate", says="re-run is used")

    def test_the_next_round_clears_the_fix(self):
        self.push({"app.py": "BROKEN\n"})
        self.run_gate("FAIL")
        self.assert_fix("build", "builder", build_fix(1, self.since_base()))
        self.push({"app.py": "x = 1\n"})
        self.write_build()
        self.ok("advance", JOB, "gate")
        self.run_gate("PASS")
        self.ok("advance", JOB, "review")
        for r in ROUTED["reviewers"]:
            (self.d / "round-1" / f"review-{r}.md").write_text(
                "VERDICT: CHANGES\n\n## Findings\n1. [build] app.py fix it\n" if r == "code"
                else ADVERSARIAL_PASS)
        self.ok("advance", JOB, "build")
        state = self.job_state()
        self.assertEqual(state["round"], 2)
        self.assertNotIn("fix", state)


if __name__ == "__main__":
    unittest.main()
