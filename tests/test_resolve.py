import json
import re
import sys
import unittest
from pathlib import Path

from tests.harness import SOURCE, Env

JOB = "001-add-dark-mode"
BRANCH = "feat/issue-1-add-dark-mode-to"
GREEN = {"status": "COMPLETED", "conclusion": "SUCCESS"}
SEED = {"notes.txt": "a\n", "other.txt": "x\n"}


class ResolveTest(Env):
    def setUp(self):
        super().setUp()
        self.push_to_main(SEED)

    def push_to_main(self, files):
        wt = self.make_worktree("seed", "test/seed")
        self.commit(wt, files)
        self.git("push", "-q", "origin", "test/seed:main", cwd=wt)
        self.git("worktree", "remove", "--force", wt)
        self.git("branch", "-q", "-D", "test/seed")
        self.git("fetch", "-q", "origin")

    def at_job(self, files, stage="approved"):
        self.add_issue(1, "Add dark mode to the app")
        wt = self.make_worktree(JOB, BRANCH)
        self.commit(wt, files)
        self.git("push", "-q", "-u", "origin", BRANCH, cwd=wt)
        self.write_job(stage=stage, branch=BRANCH, round=1, pr=5, worktree=str(wt),
                       agents={"reviewers": ["code", "adversarial"]}, owners={"prose": [], "build": list(files)})
        (self.job_dir(JOB) / "round-1").mkdir()
        (self.job_dir(JOB) / "decision.md").write_text("APPROVE\n\nFine.\n")
        self.set_pr(5, checks=[GREEN])
        return wt

    def tip(self):
        return self.git("rev-parse", BRANCH, cwd=self.origin)

    def merge_calls(self):
        return [c for c in self.gh_calls() if c[:2] == ["pr", "merge"]]

    def at_small_conflict(self, mine="a\nmine\n", theirs="a\ntheirs\n"):
        wt = self.at_job({"notes.txt": mine})
        self.push_to_main({"notes.txt": theirs})
        self.head, self.pushed_tip = self.git("rev-parse", "HEAD", cwd=wt), self.tip()
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 3, res.stderr)
        return wt

    def resolve(self, wt, files, commit=True):
        """What the resolver agent does: merge the base, write the files, commit the merge."""
        merge = self.run_cmd(["git", "merge", "--no-edit", "origin/main"], cwd=wt)
        self.assertNotEqual(merge.returncode, 0)
        for name, text in files.items():
            (wt / name).write_text(text)
        self.git("add", "-A", cwd=wt)
        if commit:
            self.git("commit", "-q", "--no-edit", cwd=wt)

    def assert_refused_to_owner(self, wt):
        res = self.job("resolve-check", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.job_state()["stage"], "needs-human")
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=wt), self.head)
        self.assertEqual(self.git("status", "--porcelain", cwd=wt), "")
        self.assertEqual(self.tip(), self.pushed_tip)
        self.assertEqual(self.merge_calls(), [])
        return res

    def at_prose_conflict(self):
        self.set_config(prose_paths=["notes.txt"])
        wt = self.at_small_conflict()
        self.resolve(wt, {"notes.txt": "a\nmine\ntheirs\n"})
        return wt

    def test_conflict_fix_on_a_prose_path_goes_through_prose(self):
        wt = self.at_prose_conflict()
        merge = self.git("rev-parse", "HEAD", cwd=wt)
        res = self.job("resolve-check", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("prose", res.stdout)
        state = self.job_state()
        self.assertEqual(state["stage"], "prose")
        self.assertEqual(state["small_conflict"]["merge"], merge)
        self.assertNotIn("checked", state["small_conflict"])
        self.assertEqual(state["prose"], {"head": merge, "files": ["notes.txt"], "mode": "conflict", "round": 2,
                                          "briefed": 0})
        self.assertEqual(state["round_head"], merge)
        self.assertEqual(state["round"], 2)
        self.assertEqual(self.tip(), self.pushed_tip)
        self.assertFalse((self.job_dir(JOB) / "round-2" / "checks.md").exists())
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=wt)
        (self.job_dir(JOB) / "prose.md").write_text("STATUS: READY\n\n## Summary\n- done\n\n## Log\n### Round 2\n")
        res = self.job("advance", JOB, "gate")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "gate")

    def test_prose_to_gate_takes_ready_and_refuses_done(self):
        wt = self.at_prose_conflict()
        self.assertEqual(self.job("resolve-check", JOB).returncode, 0)
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=wt)
        prose = self.job_dir(JOB) / "prose.md"
        prose.write_text("STATUS: " + "DONE" + "\n\n## Summary\n- done\n")
        res = self.job("advance", JOB, "gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("STATUS: READY", res.stderr)
        self.assertEqual(self.job_state()["stage"], "prose")
        prose.write_text("STATUS: READY\n\n## Summary\n- done\n\n## Log\n### Round 2\n")
        res = self.job("advance", JOB, "gate")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "gate")

    def test_conflict_fix_off_the_prose_paths_still_goes_to_review(self):
        self.set_config(prose_paths=["README.md"])
        wt = self.at_small_conflict()
        self.resolve(wt, {"notes.txt": "a\nmine\ntheirs\n"})
        res = self.job("resolve-check", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "review")

    # ---- the hand-off

    def test_no_second_attempt_for_the_same_base(self):
        self.at_small_conflict()
        res = self.job("sync-base", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.job_state()["stage"], "needs-human")

    def test_hand_off_is_recorded_and_changes_nothing(self):
        wt = self.at_small_conflict()
        state = self.job_state()
        self.assertEqual(state["stage"], "approved")
        sc = state["small_conflict"]
        self.assertEqual(sc["base"], self.git("rev-parse", "origin/main"))
        self.assertEqual(sc["head"], self.head)
        self.assertEqual(sc["files"], ["notes.txt"])
        self.assertEqual((sc["lines"], sc["small_lines"]), (2, 20))
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=wt), self.head)
        self.assertEqual(self.git("status", "--porcelain", cwd=wt), "")
        self.assertEqual(self.tip(), self.pushed_tip)
        self.assertEqual(self.merge_calls(), [])
        out = self.job("sync-base", JOB)  # the marker line comes from the first run
        self.assertNotIn("SMALL-CONFLICT", out.stdout)

    def test_marker_line_names_the_conflict(self):
        self.at_job({"notes.txt": "a\nmine\n"})
        self.push_to_main({"notes.txt": "a\ntheirs\n"})
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 3)
        self.assertIn("SMALL-CONFLICT", res.stdout)
        self.assertIn('["notes.txt"]', res.stdout)

    def test_marker_line_names_the_resolver_model(self):
        """The orchestrator takes the resolver's model from this line, default or configured."""
        self.at_job({"notes.txt": "a\nmine\n"})
        self.push_to_main({"notes.txt": "a\ntheirs\n"})
        self.set_config(conflicts={"small_lines": 20, "model": "resolver-model"})
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 3)
        self.assertIn("model=resolver-model", res.stdout)

    def test_merge_command_stops_at_a_small_conflict(self):
        self.set_config(auto_merge={"enabled": True})
        self.at_job({"notes.txt": "a\nmine\n"})
        self.push_to_main({"notes.txt": "a\ntheirs\n"})
        res = self.job("merge", JOB)
        self.assertEqual(res.returncode, 3)
        self.assertEqual(self.job_state()["stage"], "approved")
        self.assertEqual(self.merge_calls(), [])

    def assert_counts(self, style):
        self.run_cmd(["git", "config", "merge.conflictstyle", style])
        self.push_to_main({"notes.txt": "a\nB1\nB2\nz\n"})
        self.at_job({"notes.txt": "a\nm1\nm2\nm3\nz\n"})
        self.push_to_main({"notes.txt": "a\nt1\nt2\nz\n"})
        self.assertEqual(self.job("sync-base", JOB).returncode, 3)
        self.assertEqual(self.job_state()["small_conflict"]["lines"], 5)

    def test_counts_both_sides(self):
        self.assert_counts("merge")

    def test_counts_both_sides_without_diff3_base_lines(self):
        self.assert_counts("diff3")

    def test_counts_every_conflicted_file(self):
        self.push_to_main({"b.txt": "b\n"})
        self.at_job({"notes.txt": "a\nm\n", "b.txt": "b\nm\n"})
        self.push_to_main({"notes.txt": "a\nt\n", "b.txt": "b\nt\n"})
        self.assertEqual(self.job("sync-base", JOB).returncode, 3)
        sc = self.job_state()["small_conflict"]
        self.assertEqual((sc["files"], sc["lines"]), (["b.txt", "notes.txt"], 4))

    def assert_owner_gets_it(self, wt, stage="needs-human"):
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertEqual(self.job_state()["stage"], "needs-human")
        self.assertNotIn("small_conflict", self.job_state())
        self.assertEqual(self.git("status", "--porcelain", cwd=wt), "")

    def test_escalate_file_goes_to_the_owner(self):
        wt = self.at_job({".claude/x.md": "mine\n"})
        self.push_to_main({".claude/x.md": "theirs\n"})
        self.assert_owner_gets_it(wt)

    def test_protected_file_goes_to_the_owner(self):
        wt = self.at_job({"factory/checks.sh": "mine\n"})
        self.push_to_main({"factory/checks.sh": "theirs\n"})
        self.assert_owner_gets_it(wt)

    def test_a_protected_file_among_the_conflicts_goes_to_the_owner(self):
        wt = self.at_job({"notes.txt": "a\nm\n", "CLAUDE.md": "mine\n"})
        self.push_to_main({"notes.txt": "a\nt\n", "CLAUDE.md": "theirs\n"})
        self.assert_owner_gets_it(wt)

    def test_over_the_limit_goes_to_the_owner(self):
        self.set_config(conflicts={"small_lines": 3, "model": "sonnet"})
        wt = self.at_job({"notes.txt": "a\nm1\nm2\n"})
        self.push_to_main({"notes.txt": "a\nt1\nt2\n"})
        self.assert_owner_gets_it(wt)

    def test_at_the_limit_goes_to_the_resolver(self):
        self.set_config(conflicts={"small_lines": 4, "model": "sonnet"})
        self.at_job({"notes.txt": "a\nm1\nm2\n"})
        self.push_to_main({"notes.txt": "a\nt1\nt2\n"})
        self.assertEqual(self.job("sync-base", JOB).returncode, 3)

    def test_a_job_the_owner_already_holds_is_not_handed_over(self):
        self.at_job({"notes.txt": "a\nmine\n"}, stage="needs-human")
        self.push_to_main({"notes.txt": "a\ntheirs\n"})
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 1)
        self.assertNotIn("small_conflict", self.job_state())

    def test_a_deleted_file_goes_to_the_owner(self):
        wt = self.at_job({"notes.txt": "a\nmine\n"})
        self.push_to_main({"notes.txt": None})
        self.assert_owner_gets_it(wt)

    # ---- resolve-check

    def test_clean_resolution_is_gated_pushed_and_reviewed(self):
        wt = self.at_small_conflict()
        self.resolve(wt, {"notes.txt": "a\nmine\ntheirs\n"})
        merge = self.git("rev-parse", "HEAD", cwd=wt)
        res = self.job("resolve-check", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        state = self.job_state()
        self.assertEqual(state["stage"], "review")
        self.assertEqual(state["round"], 2)
        self.assertEqual(state["reviews"], {"code": "pending", "adversarial": "pending"})
        self.assertEqual(state["small_conflict"]["merge"], merge)
        self.assertNotIn("checked", state["small_conflict"])
        self.assertEqual(self.tip(), merge)
        self.assertIn("GATE: PASS", (self.job_dir(JOB) / "round-2" / "checks.md").read_text())
        self.assertIn(f"COMMIT: {merge}", (self.job_dir(JOB) / "round-2" / "checks.md").read_text())
        self.assertTrue((self.job_dir(JOB) / "decision-1.md").exists())
        self.assertFalse((self.job_dir(JOB) / "decision.md").exists())
        self.assertEqual(self.merge_calls(), [])
        self.assertEqual(self.git("show", f"{BRANCH}:notes.txt", cwd=self.origin), "a\nmine\ntheirs")

    def test_change_to_a_file_that_did_not_conflict_is_refused(self):
        wt = self.at_small_conflict()
        self.resolve(wt, {"notes.txt": "a\nmine\ntheirs\n", "other.txt": "x\nsneaky\n"})
        res = self.assert_refused_to_owner(wt)
        self.assertIn("other.txt", res.stderr)

    def test_new_file_is_refused(self):
        wt = self.at_small_conflict()
        self.resolve(wt, {"notes.txt": "a\nmine\ntheirs\n", "new.txt": "n\n"})
        self.assert_refused_to_owner(wt)

    def test_resolution_over_the_limit_is_refused(self):
        self.set_config(conflicts={"small_lines": 5, "model": "sonnet"})
        wt = self.at_small_conflict()
        self.resolve(wt, {"notes.txt": "a\nmine\ntheirs\n" + "more\n" * 6})
        res = self.assert_refused_to_owner(wt)
        self.assertIn("over 5", res.stderr)

    def long_notes(self, top="l", bottom="l12", edits=4):
        """Twelve lines: the first `edits` start with `top`, the last is `bottom`."""
        lines = [f"{top if i <= edits else 'l'}{i}" for i in range(1, 12)]
        return "\n".join(lines + [bottom]) + "\n"

    def test_faithful_resolution_with_other_branch_edits_in_file(self):
        self.set_config(conflicts={"small_lines": 5, "model": "sonnet"})
        self.run_cmd(["git", "config", "merge.conflictstyle", "diff3"])
        self.push_to_main({"notes.txt": self.long_notes()})
        wt = self.at_small_conflict(self.long_notes("m", "mine"), self.long_notes("l", "theirs"))
        self.resolve(wt, {"notes.txt": self.long_notes("m", "mine") + "theirs\n"})
        res = self.job("resolve-check", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "review")

    def test_rewriting_more_than_the_limit_is_refused(self):
        self.set_config(conflicts={"small_lines": 5, "model": "sonnet"})
        self.push_to_main({"notes.txt": self.long_notes()})
        wt = self.at_small_conflict(self.long_notes("l", "mine"), self.long_notes("l", "theirs"))
        self.resolve(wt, {"notes.txt": self.long_notes("r", "mine", 6) + "theirs\n"})
        res = self.assert_refused_to_owner(wt)
        self.assertIn("over 5", res.stderr)

    def test_leftover_marker_is_refused(self):
        wt = self.at_small_conflict()
        self.resolve(wt, {"notes.txt": "a\n<<<<<<< HEAD\nmine\ntheirs\n"})
        res = self.assert_refused_to_owner(wt)
        self.assertIn("conflict marker", res.stderr)

    def test_equals_line_in_the_content_is_not_a_marker(self):
        self.push_to_main({"notes.txt": "Title\n=======\nbody\nx\n"})
        wt = self.at_small_conflict("Title\n=======\nbody\nmine\n", "Title\n=======\nbody\ntheirs\n")
        self.resolve(wt, {"notes.txt": "Title\n=======\nbody\nmine and theirs\n"})
        res = self.job("resolve-check", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "review")

    def test_symlink_is_refused(self):
        wt = self.at_small_conflict()
        merge = self.run_cmd(["git", "merge", "--no-edit", "origin/main"], cwd=wt)
        self.assertNotEqual(merge.returncode, 0)
        (wt / "notes.txt").unlink()
        (wt / "notes.txt").symlink_to("other.txt")
        self.git("add", "-A", cwd=wt)
        self.git("commit", "-q", "--no-edit", cwd=wt)
        self.assert_refused_to_owner(wt)

    def test_plain_commit_is_refused(self):
        wt = self.at_small_conflict()
        self.commit(wt, {"notes.txt": "a\nmine\ntheirs\n"})
        self.assert_refused_to_owner(wt)

    def test_uncommitted_worktree_is_refused_and_left_alone(self):
        wt = self.at_small_conflict()
        self.resolve(wt, {"notes.txt": "a\nmine\ntheirs\n"}, commit=False)
        before = self.job_bytes()
        res = self.job("resolve-check", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.job_bytes(), before)

    def test_without_a_recorded_conflict_is_refused(self):
        self.at_job({"notes.txt": "a\nmine\n"})
        before = self.job_bytes()
        res = self.job("resolve-check", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.job_bytes(), before)

    def test_gate_failure_goes_back_to_the_builder(self):
        wt = self.at_small_conflict()
        self.resolve(wt, {"notes.txt": "a\nmine\ntheirs\n"})
        self.set_checks(1)
        res = self.job("resolve-check", JOB)
        self.assertNotEqual(res.returncode, 0)
        state = self.job_state()
        self.assertEqual((state["stage"], state["round"]), ("build", 2))
        self.assertEqual(state["fix"], {"head": self.git("rev-parse", "HEAD", cwd=wt), "passes": 1, "rerun": []})
        self.assertEqual(self.tip(), self.pushed_tip)
        self.assertEqual(state["small_conflict"]["merge"], self.git("rev-parse", "HEAD", cwd=wt))

    def test_a_gate_that_writes_no_verdict_keeps_the_conflict_and_resolve_check_runs_it_again(self):
        wt = self.at_small_conflict()
        self.resolve(wt, {"notes.txt": "a\nmine\ntheirs\n"})
        merge = self.git("rev-parse", "HEAD", cwd=wt)
        round_two = self.job_dir(JOB) / "round-2"
        round_two.mkdir()
        round_two.chmod(0o500)  # the gate can't write checks.md, so it exits with no verdict
        try:
            res = self.job("resolve-check", JOB)
        finally:
            round_two.chmod(0o700)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn(f"the gate wrote no verdict for the merge commit {merge[:7]}", res.stderr)
        self.assertIn(f"run `factory/bin/job resolve-check {JOB}`", res.stderr)
        state = self.job_state()
        self.assertEqual(state["stage"], "gate")
        self.assertNotIn("merge", state["small_conflict"])
        self.assertEqual(self.tip(), self.pushed_tip)
        nxt = self.job("next", JOB)
        self.assertEqual(nxt.stdout.splitlines()[:2], ["stage: gate", f"run: factory/bin/job resolve-check {JOB}"])
        res = self.job("resolve-check", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        state = self.job_state()
        self.assertEqual(state["stage"], "review")
        self.assertEqual(state["round"], 2)
        self.assertEqual(state["small_conflict"]["merge"], merge)
        self.assertEqual(self.tip(), merge)

    def test_origin_moved_is_refused(self):
        wt = self.at_small_conflict()
        self.resolve(wt, {"notes.txt": "a\nmine\ntheirs\n"})
        other = self.make_worktree("other", "test/other")
        self.git("push", "-q", "-f", "origin", "test/other:" + BRANCH, cwd=other)
        res = self.job("resolve-check", JOB)
        self.assertNotEqual(res.returncode, 0)
        state = self.job_state()
        self.assertEqual(state["stage"], "approved")
        self.assertIn(state["small_conflict"]["base"], state["resolver_bases"])

    def test_push_failure_after_the_gate_leaves_the_job_in_gate(self):
        """The factory skill's step 2 has a `gate` action for this: report and stop."""
        wt = self.at_small_conflict()
        self.resolve(wt, {"notes.txt": "a\nmine\ntheirs\n"})
        hook = self.origin / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        res = self.job("resolve-check", JOB)
        self.assertNotEqual(res.returncode, 0)
        state = self.job_state()
        self.assertEqual(state["stage"], "gate")
        self.assertIn("small_conflict", state)
        self.assertEqual(self.tip(), self.pushed_tip)

    def test_after_an_uncommitted_resolution_sync_base_goes_to_the_owner(self):
        """No second resolver for the same base: the skill tells the owner, with no reset recipe."""
        wt = self.at_small_conflict()
        self.resolve(wt, {"notes.txt": "a\nmine\ntheirs\n"}, commit=False)
        self.assertNotEqual(self.job("resolve-check", JOB).returncode, 0)
        self.assertEqual(self.job_state()["stage"], "approved")
        res = self.job("sync-base", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertNotEqual(res.returncode, 3)
        self.assertEqual(self.job_state()["stage"], "needs-human")

    def test_advance_to_gate_needs_resolve_check(self):
        self.at_job({"notes.txt": "a\nmine\n"})
        res = self.job("advance", JOB, "gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.job_state()["stage"], "approved")


class ConflictsConfigTest(Env):
    BAD = ({"small_lines": True}, {"small_lines": 0}, {"small_lines": -1}, {"small_lines": 2.5},
           {"small_lines": "20"}, {"model": ""}, {"model": 3}, {"model": "  "}, {"model": "my model"}, {"model": "a=b"}, 5)

    def test_lib_config_holds_the_only_model_name_rule(self):
        config = (SOURCE / "factory" / "lib" / "config.py").read_text()
        self.assertEqual(1, len(re.findall(r'^MODEL_NAME = re\.compile\(r".*?"\)', config, re.M)))
        self.assertNotIn("MODEL_NAME =", (SOURCE / "factory" / "bin" / "preflight").read_text())

    def test_preflight_accepts_model_aliases(self):
        for model in ("sonnet", "claude-opus-5-5[1m]", "opus[1m]"):
            self.set_config(conflicts={"small_lines": 20, "model": model})
            self.assertTrue(self.preflight_line().startswith("ok"), model)

    def test_preflight_refuses_what_the_agent_tool_cannot_take(self):
        for model in ("--x", "-", "[", "a:b", "a@b", "a/b"):
            self.set_config(conflicts={"small_lines": 20, "model": model})
            self.assertTrue(self.preflight_line().startswith("FAIL"), model)

    def test_templates_config_has_the_block(self):
        config = json.loads((SOURCE / "templates" / "config.json").read_text())
        self.assertEqual(config["conflicts"], {"small_lines": 20, "model": "sonnet"})

    def test_job_refuses_a_bad_block(self):
        self.add_issue(2, "Fix the login page")
        for block in self.BAD:
            self.set_config(conflicts=block)
            for args in (("create", "2"), ("queue",)):
                res = self.job(*args)
                self.assertNotEqual(res.returncode, 0, f"{args[0]} accepted {block!r}")
                self.assertIn("conflicts", res.stderr)

    def preflight_line(self):
        res = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight"])
        return next(l for l in res.stdout.splitlines() if "conflicts" in l)

    def test_preflight_refuses_a_bad_block(self):
        for block in self.BAD:
            self.set_config(conflicts=block)
            self.assertTrue(self.preflight_line().startswith("FAIL"), block)

    def test_missing_or_partial_block_passes(self):
        self.add_issue(2, "Fix the login page")
        for block in (None, {}, {"small_lines": 5}, {"model": "opus"}, {"small_lines": 1, "model": "haiku"}):
            config = json.loads((self.repo / "factory" / "config.json").read_text())
            config.pop("conflicts", None)
            if block is not None:
                config["conflicts"] = block
            (self.repo / "factory" / "config.json").write_text(json.dumps(config))
            self.assertTrue(self.preflight_line().startswith("ok"), block)
            res = self.job("queue")
            self.assertEqual(res.returncode, 0, res.stderr)


if __name__ == "__main__":
    unittest.main()
