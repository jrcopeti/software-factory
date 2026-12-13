import json
import re
import sys
import unittest
from pathlib import Path

from tests.harness import Env

JOB = "001-add-dark-mode"
BRANCH = "feat/issue-1-add-dark-mode-to"

PR = {"number": 5, "url": "https://example.invalid/pull/5"}


class ProseTest(Env):
    def setUp(self):
        super().setUp()
        self.set_config(public_prose_paths=["README.md"])
        self.wt = self.make_worktree(JOB, BRANCH)
        self.fixtures["pr_list"] = [PR]
        self.save_fixtures()
        self.set_pr(5)
        self.write_job(stage="build", branch=BRANCH, round=1, worktree=str(self.wt),
                       round_head=self.head())
        self.round_dir = self.job_dir(JOB) / "round-1"
        self.round_dir.mkdir()

    def head(self):
        return self.git("rev-parse", "HEAD", cwd=self.wt)

    def push(self):
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)

    def build(self, files, status="READY"):
        self.commit(self.wt, files)
        self.push()
        (self.job_dir(JOB) / "build.md").write_text(f"STATUS: {status}\n")

    def advance(self, stage):
        return self.job("advance", JOB, stage)

    def stage(self):
        return self.job_state()["stage"]

    def to_prose(self):
        self.build({"README.md": "# Hi\n", "app.py": "x = 1\n"})
        self.assertEqual(self.advance("prose").returncode, 0)

    def write_prose(self, status="READY"):
        (self.job_dir(JOB) / "prose.md").write_text(f"STATUS: {status}\n\n## Summary\n- done\n")

    def test_round_with_prose_is_refused_at_gate_and_accepted_through_prose(self):
        self.build({"README.md": "# Hi\n"})
        res = self.advance("gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("README.md", res.stderr)
        self.assertIn("prose", res.stderr)
        self.assertEqual(self.stage(), "build")
        res = self.advance("prose")
        self.assertEqual(res.returncode, 0, res.stderr)
        state = self.job_state()
        self.assertEqual(state["prose"], {"head": self.head(), "files": ["README.md"]})
        self.assertEqual(state["pr"], 5)
        self.commit(self.wt, {"README.md": "# Hello\n"})
        self.push()
        self.write_prose()
        res = self.advance("gate")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.stage(), "gate")

    def test_writer_commit_outside_the_prose_paths_is_refused(self):
        self.to_prose()
        self.commit(self.wt, {"README.md": "# Hello\n", "notes.txt": "n\n"})
        self.push()
        self.write_prose()
        res = self.advance("gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("notes.txt", res.stderr)
        self.assertEqual(self.stage(), "prose")

    def test_writer_with_no_commits_may_go_to_gate_once_pushed(self):
        self.to_prose()
        self.write_prose()
        self.assertEqual(self.advance("gate").returncode, 0)

    def test_writer_must_be_done_clean_and_pushed(self):
        self.to_prose()
        self.write_prose("BLOCKED")
        self.assertNotEqual(self.advance("gate").returncode, 0)
        self.write_prose()
        self.commit(self.wt, {"README.md": "# Hello\n"})
        res = self.advance("gate")
        self.assertIn("isn't pushed", res.stderr)
        self.assertEqual(self.stage(), "prose")

    def test_round_two_with_only_code_goes_straight_to_gate(self):
        self.to_prose()
        self.write_prose()
        self.assertEqual(self.advance("gate").returncode, 0)
        (self.round_dir / "checks.md").write_text(f"GATE: FAIL\nCOMMIT: {self.head()}\n")
        self.assertEqual(self.advance("build").returncode, 0)
        self.assertEqual(self.job_state()["round_head"], self.head())
        self.build({"app.py": "x = 2\n"})
        res = self.advance("gate")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.stage(), "gate")

    def test_prose_merged_in_from_the_base_is_not_the_rounds(self):
        wt = self.make_worktree("seed", "test/seed")
        self.commit(wt, {"README.md": "# base change\n"})
        self.git("push", "-q", "origin", "test/seed:main", cwd=wt)
        self.git("fetch", "-q", "origin", cwd=self.wt)
        self.commit(self.wt, {"app.py": "x = 1\n"})
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=self.wt)
        self.push()
        (self.job_dir(JOB) / "build.md").write_text("STATUS: READY\n")
        res = self.advance("gate")
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_base_moving_on_after_the_merge_changes_nothing(self):
        seed = self.make_worktree("seed", "test/seed")
        self.commit(seed, {"README.md": "# base change\n"})
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.git("fetch", "-q", "origin", cwd=self.wt)
        self.commit(self.wt, {"app.py": "x = 1\n"})
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=self.wt)
        self.push()
        self.commit(seed, {"README.md": "# base change 2\n"})
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.git("fetch", "-q", "origin", cwd=self.wt)
        (self.job_dir(JOB) / "build.md").write_text("STATUS: READY\n")
        res = self.advance("gate")
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_builder_edit_after_a_base_merge_still_counts(self):
        seed = self.make_worktree("seed", "test/seed")
        self.commit(seed, {"README.md": "# base change\n"})
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.git("fetch", "-q", "origin", cwd=self.wt)
        self.commit(self.wt, {"app.py": "x = 1\n"})
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=self.wt)
        self.commit(self.wt, {"README.md": "# mine\n"})
        self.push()
        (self.job_dir(JOB) / "build.md").write_text("STATUS: READY\n")
        self.assertNotEqual(self.advance("gate").returncode, 0)

    def test_builders_own_side_branch_merge_still_counts(self):
        self.git("checkout", "-q", "-b", "side", cwd=self.wt)
        self.commit(self.wt, {"README.md": "# mine\n"})
        self.git("checkout", "-q", BRANCH, cwd=self.wt)
        self.commit(self.wt, {"app.py": "x = 1\n"})
        self.git("merge", "-q", "--no-ff", "--no-edit", "side", cwd=self.wt)
        self.push()
        (self.job_dir(JOB) / "build.md").write_text("STATUS: READY\n")
        res = self.advance("gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("README.md", res.stderr)

    def test_prose_without_a_prose_change_is_refused(self):
        self.build({"notes.txt": "n\n"})
        res = self.advance("prose")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("gate", res.stderr)
        self.assertEqual(self.stage(), "build")

    def test_a_rename_out_of_a_prose_path_counts(self):
        seed = self.make_worktree("seed", "test/seed")
        self.commit(seed, {"README.md": "# Hi\n"})
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.git("fetch", "-q", "origin", cwd=self.wt)
        self.git("merge", "-q", "origin/main", cwd=self.wt)
        self.push()
        state = self.job_state()
        state["round_head"] = self.head()
        (self.job_dir(JOB) / "job.json").write_text(json.dumps(state))
        self.git("mv", "README.md", "docs.md", cwd=self.wt)
        self.git("commit", "-q", "-m", "rename", cwd=self.wt)
        self.push()
        (self.job_dir(JOB) / "build.md").write_text("STATUS: READY\n")
        self.assertEqual(self.advance("prose").returncode, 0)
        self.assertEqual(self.job_state()["prose"]["files"], ["README.md"])

    def test_blocked_writer_escalates(self):
        self.to_prose()
        (self.job_dir(JOB) / "prose.md").write_text("STATUS: BLOCKED\n\n## Blocked\nCan't reword the table.\n")
        res = self.advance("needs-human")
        self.assertEqual(res.returncode, 0, res.stderr)
        decision = (self.job_dir(JOB) / "decision.md").read_text()
        self.assertTrue(decision.startswith("ESCALATE"))
        self.assertIn("Can't reword the table.", decision)
        self.assertTrue(any(c[:2] == ["issue", "edit"] and "--add-label" in c for c in self.gh_calls()))

    def test_done_writer_cannot_escalate(self):
        self.to_prose()
        self.write_prose()
        self.assertNotEqual(self.advance("needs-human").returncode, 0)
        self.assertEqual(self.stage(), "prose")

    def test_entering_prose_sets_the_old_prose_md_aside(self):
        self.to_prose()
        self.write_prose()
        self.assertTrue((self.job_dir(JOB) / "prose.md").exists())
        self.assertEqual(self.advance("gate").returncode, 0)
        (self.round_dir / "checks.md").write_text(f"GATE: FAIL\nCOMMIT: {self.head()}\n")
        self.assertEqual(self.advance("build").returncode, 0)
        self.build({"README.md": "# Again\n"})
        self.assertEqual(self.advance("prose").returncode, 0)
        self.assertFalse((self.job_dir(JOB) / "prose.md").exists())
        self.assertTrue((self.job_dir(JOB) / "prose-1.md").exists())

    def test_job_without_round_head_uses_the_merge_base(self):
        state = self.job_state()
        state.pop("round_head")
        (self.job_dir(JOB) / "job.json").write_text(json.dumps(state))
        self.build({"README.md": "# Hi\n"})
        res = self.advance("gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("README.md", res.stderr)

    def test_approved_job_cannot_go_to_prose_without_resolve_check(self):
        self.write_job(stage="approved", branch=BRANCH, round=1, pr=5, worktree=str(self.wt))
        res = self.advance("prose")
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.stage(), "approved")

    def test_config_without_the_key_skips_the_stage(self):
        path = self.repo / "factory" / "config.json"
        config = json.loads(path.read_text())
        config.pop("public_prose_paths")
        path.write_text(json.dumps(config))
        self.build({"README.md": "# Hi\n"})
        res = self.advance("prose")
        self.assertNotEqual(res.returncode, 0)
        res = self.advance("gate")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.stage(), "gate")


class ProseStatusWordsTest(unittest.TestCase):
    ROOT = Path(__file__).resolve().parents[1]

    def test_writer_and_skill_name_ready_and_blocked_not_done(self):
        skill = (self.ROOT / ".claude" / "skills" / "factory" / "SKILL.md").read_text()
        [listing] = [l for l in skill.splitlines() if "/prose.md" in l]
        branch = re.search(r"\*\*prose\.\*\*.*?\n\*\*gate\.\*\*", skill, re.S).group(0)
        writer = (self.ROOT / ".claude" / "agents" / "prose-writer.md").read_text()
        for text in (writer, listing, branch):
            self.assertIn("STATUS: READY", text)
            self.assertIn("STATUS: BLOCKED" if text is not listing else "BLOCKED", text)
            self.assertNotIn("STATUS: " + "DONE", text)


class ProsePreflightTest(Env):
    def preflight(self):
        res = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight"])
        return res, res.stdout.splitlines()

    def test_a_missing_model_key_fails_and_names_the_writer(self):
        config = json.loads((self.repo / "factory" / "config.json").read_text())
        config["models"].pop("prose-writer")
        self.set_config(models=config["models"])
        _, lines = self.preflight()
        [line] = [l for l in lines if "a model in config.json for each agent" in l]
        self.assertTrue(line.startswith("FAIL"), line)
        self.assertIn("prose-writer", line)

    def test_humanizer_is_checked_only_with_prose_paths(self):
        self.set_config(public_prose_paths=["README.md"])
        res, lines = self.preflight()
        [line] = [l for l in lines if "skill humanizer" in l]
        self.assertTrue(line.startswith("FAIL"), line)
        self.assertEqual(res.returncode, 1)
        skill = self.tmp / ".agents" / "skills" / "humanizer" / "SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("---\nname: humanizer\n---\n")
        [line] = [l for l in self.preflight()[1] if "skill humanizer" in l]
        self.assertTrue(line.startswith("ok"), line)
        for paths in ([], None):
            skill.unlink()
            if paths is None:
                config = json.loads((self.repo / "factory" / "config.json").read_text())
                config.pop("public_prose_paths")
                (self.repo / "factory" / "config.json").write_text(json.dumps(config))
            else:
                self.set_config(public_prose_paths=paths)
            self.assertEqual([l for l in self.preflight()[1] if "skill humanizer" in l], [])
            skill.write_text("---\nname: humanizer\n---\n")
