"""Tests of the prose stage when the branch conflicts with the base."""

import unittest

from tests.conflict_env import BRANCH, JOB, SEED, ConflictEnv


class ProseConflictTest(ConflictEnv):
    """The small-conflict path, on the setup ResolveTest shares."""

    def setUp(self):
        super().setUp()
        self.push_to_main(SEED)

    def test_small_conflict_fix_on_a_prose_path_still_enters_prose(self):
        self.at_prose_conflict()
        res = self.job("resolve-check", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        state = self.job_state()
        self.assertEqual(state["stage"], "prose")
        self.assertEqual(state["prose"]["files"], ["notes.txt"])

    def writer_round(self, wt, files, ticks=""):
        """The conflict round's writer: commit files (none for no commit), push, write prose.md with these ticks."""
        if files:
            self.commit(wt, files)
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=wt)
        (self.job_dir(JOB) / "prose.md").write_text(
            f"STATUS: READY\n\n## Summary\n- done\n\n## Acceptance criteria\n{ticks}\n\n"
            f"## Log\n### Round {self.job_state()['round']}\nchecked\n")

    def test_writer_commit_on_the_conflicted_prose_file_passes(self):
        wt = self.at_prose_conflict()
        self.assertEqual(self.job("resolve-check", JOB).returncode, 0)
        self.writer_round(wt, {"notes.txt": "a\nmine\ntheirs\nreworded\n"})
        res = self.job("advance", JOB, "gate")
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_writer_commit_on_another_prose_file_is_refused(self):
        self.set_config(prose_paths=["notes.txt", "other.txt"])
        wt = self.at_small_conflict()
        self.resolve(wt, {"notes.txt": "a\nmine\ntheirs\n"})
        self.assertEqual(self.job("resolve-check", JOB).returncode, 0)
        self.writer_round(wt, {"other.txt": "y\n"})
        res = self.job("advance", JOB, "gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("outside prose.files", res.stderr)
        self.assertIn("other.txt", res.stderr)

    def test_a_mixed_conflict_records_only_the_prose_file(self):
        self.set_config(prose_paths=["notes.txt"])
        wt = self.at_job({"notes.txt": "a\nmine\n", "other.txt": "x\nmine\n"})
        self.push_to_main({"notes.txt": "a\ntheirs\n", "other.txt": "x\ntheirs\n"})
        self.assertEqual(self.job("sync-base", JOB).returncode, 3)
        self.resolve(wt, {"notes.txt": "a\nmine\ntheirs\n", "other.txt": "x\nmine\ntheirs\n"})
        res = self.job("resolve-check", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["prose"]["files"], ["notes.txt"])

    def test_prose_to_gate_in_conflict_mode_needs_every_prose_criterion_ticked(self):
        wt = self.at_prose_conflict()
        (self.job_dir(JOB) / "spec.md").write_text(
            "# Spec\n\n## Acceptance criteria\n1. [build] it works\n2. [prose] notes.txt reads well\n")
        self.assertEqual(self.job("resolve-check", JOB).returncode, 0)
        self.assertEqual(self.job_state()["prose"]["mode"], "conflict")
        self.writer_round(wt, None, "2. [ ] [prose] notes.txt reads well")
        res = self.job("advance", JOB, "gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("criteria 2 unticked", res.stderr)
        self.assertEqual(self.job_state()["stage"], "prose")
        self.writer_round(wt, None, "2. [x] [prose] notes.txt reads well: reread it")
        res = self.job("advance", JOB, "gate")
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_conflict_mode_does_not_carry_over_to_a_later_brief_round(self):
        wt = self.at_prose_conflict()
        self.assertEqual(self.job("resolve-check", JOB).returncode, 0)
        self.assertEqual(self.job_state()["prose"]["mode"], "conflict")
        self.writer_round(wt, None)
        self.assertEqual(self.job("advance", JOB, "gate").returncode, 0)
        round_dir = self.job_dir(JOB) / f"round-{self.job_state()['round']}"
        round_dir.mkdir(exist_ok=True)
        head = self.git("rev-parse", "HEAD", cwd=wt)
        (round_dir / "checks.md").write_text(f"GATE: FAIL\nCOMMIT: {head}\n")
        (round_dir / "checks.log").write_text("app.py: test failed\n")
        self.assertEqual(self.job("advance", JOB, "build").returncode, 0)
        self.commit(wt, {"app.py": "x = 1\n"})
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=wt)
        (self.job_dir(JOB) / "build.md").write_text("STATUS: READY\n\n# Build\n\n## Log\nx\n")
        self.write_records()
        self.assertEqual(self.job("brief-add", JOB, "notes.txt", "state the facts").returncode, 0)
        res = self.job("advance", JOB, "prose")
        self.assertEqual(res.returncode, 0, res.stderr)
        prose = self.job_state()["prose"]
        self.assertEqual(prose["mode"], "brief")
        self.assertNotEqual(prose["head"], self.job_state()["small_conflict"]["merge"])


if __name__ == "__main__":
    unittest.main()
