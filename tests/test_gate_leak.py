"""The leak check in gate, on a fake brain under a temporary HOME."""

import json

from tests.leak_env import BRANCH, JOB, LeakBase


class GateLeakTest(LeakBase):
    def test_added_line_fails(self):
        res, checks = self.run_gate({"a.txt": f"x {self.secret} y\n"})
        self.assert_leak(res, checks, "notes/idea.md", self.secret)
        self.assertIn("added lines", checks)
        self.assertIn("notes/idea.md", res.stdout)

    def test_pr_body_fails(self):
        res, checks = self.run_gate({"a.txt": "clean\n"}, pr_body=f"See {self.secret}")
        self.assert_leak(res, checks, "notes/idea.md", self.secret)
        self.assertIn("PR body", checks)

    def test_unreadable_pr_body_gives_no_verdict(self):
        counter = self.tmp / "runs"
        (self.repo / "factory" / "checks.sh").write_text(f"#!/usr/bin/env bash\necho run >> '{counter}'\n")
        self.fixtures["fail"] = [["pr", "view"]]
        self.save_fixtures()
        worktree = self.make_worktree(JOB, BRANCH)
        self.write_job(JOB, stage="gate", round=1, branch=BRANCH, worktree=str(worktree), pr=7,
                       owners={"prose": [], "build": ["a.txt"]})
        (self.job_dir(JOB) / "round-1").mkdir(exist_ok=True)
        res = self.gate(JOB)
        self.assertEqual(res.returncode, 2, res.stdout + res.stderr)
        self.assertRegex(res.stderr, r"^gate: PR body .*Bad credentials")
        self.assertNotIn("GATE:", res.stdout)
        self.assertFalse((self.job_dir(JOB) / "round-1" / "checks.md").exists())
        self.assertFalse((self.job_dir(JOB) / "round-1" / "checks.log").exists())
        self.assertFalse(counter.exists())
        self.assertIn(f"run: factory/bin/gate {JOB}", self.job("next", JOB).stdout)

    def test_commit_message_fails(self):
        res, checks = self.run_gate({"a.txt": "clean\n"}, message=f"feat: {self.secret}")
        self.assert_leak(res, checks, "notes/idea.md", self.secret)
        self.assertIn("commit messages", checks)

    def test_bookkeeping_fails_also_beside_a_byte_that_is_not_utf8(self):
        self.job_dir(JOB).mkdir(parents=True)
        for name, before in (("text", b""), ("other bytes", b"\xff\n")):
            with self.subTest(name):
                (self.job_dir(JOB) / "bookkeeping.md").write_bytes(before + f"- {self.secret}\n".encode())
                res, checks = self.run_gate({"a.txt": "clean\n"})
                self.assert_leak(res, checks, "notes/idea.md", self.secret)
                self.assertIn("- bookkeeping.md: brain file", checks.split("## Leak check")[1])
                self.git("worktree", "remove", "--force", self.repo / ".worktrees" / JOB)
                self.git("branch", "-D", BRANCH)

    def test_a_clean_bookkeeping_passes(self):
        self.job_dir(JOB).mkdir(parents=True)
        (self.job_dir(JOB) / "bookkeeping.md").write_text("- Built.\n")
        res, checks = self.run_gate({"a.txt": "clean\n"})
        self.assertEqual(res.returncode, 0, checks)

    def test_unreadable_bookkeeping_gives_no_verdict_and_is_not_read_without_a_brain(self):
        (self.job_dir(JOB) / "bookkeeping.md").mkdir(parents=True)  # a folder can't be read as a file
        worktree = self.make_worktree(JOB, BRANCH)
        self.write_job(JOB, stage="gate", round=1, branch=BRANCH, worktree=str(worktree))
        (self.job_dir(JOB) / "round-1").mkdir()
        res = self.gate(JOB)
        self.assertEqual((res.returncode, res.stdout), (2, ""), res.stderr)
        self.assertTrue(res.stderr.startswith("gate: bookkeeping.md can't be read for the leak check: "), res.stderr)
        self.assertFalse((self.job_dir(JOB) / "round-1" / "checks.md").exists())
        self.set_brain(None)
        self.assertEqual(self.gate(JOB).returncode, 0)

    def test_shorter_run_passes(self):
        res, checks = self.run_gate({"a.txt": " ".join(self.run_words[:-1]) + "\n"}, pr_body="clean")
        self.assertEqual(res.returncode, 0, checks)
        self.assertTrue(checks.startswith("GATE: PASS"))

    def test_case_and_whitespace_fail(self):
        res, checks = self.run_gate({"a.txt": "  ".join(self.run_words).upper() + "\n"})
        self.assert_leak(res, checks, "notes/idea.md", self.secret)

    def drop_worktree(self):
        self.git("worktree", "remove", "--force", self.repo / ".worktrees" / JOB)
        self.git("branch", "-D", BRANCH)

    def test_a_copy_with_punctuation_or_markdown_fails(self):
        for name, text in self.copies().items():
            with self.subTest(name):
                res, checks = self.run_gate({"a.txt": f"{text}\n"})
                self.drop_worktree()
                self.assert_leak(res, checks, "notes/idea.md", self.secret)

    def test_known_limits_pass(self):
        short = ", ".join(self.run_words[:-1]) + "."
        for name, text in {"one word short": short, **self.missed_copies()}.items():
            with self.subTest(name):
                res, checks = self.run_gate({"a.txt": f"{text}\n"})
                self.drop_worktree()
                self.assertEqual(res.returncode, 0, checks)

    def test_text_of_punctuation_only_passes(self):
        res, checks = self.run_gate({"a.txt": "--- ** | > `` ...\n" * self.n}, pr_body="***")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertTrue(checks.startswith("GATE: PASS"), checks)

    def test_run_across_added_lines_fails(self):
        half = self.n // 2
        text = " ".join(self.run_words[:half]) + "\n\n" + " ".join(self.run_words[half:]) + "\n"
        res, checks = self.run_gate({"a.txt": text})
        self.assert_leak(res, checks, "notes/idea.md", self.secret)

    def test_removed_line_passes(self):
        self.commit(self.repo, {"old.txt": f"{self.secret}\n"}, "add old")
        self.git("push", "-q", "origin", "main")
        self.git("fetch", "-q", "origin")
        # the same text leaves the base, so it is no longer "already in the base" either
        worktree = self.make_worktree(JOB, BRANCH)
        self.commit(worktree, {"old.txt": None})
        self.write_job(JOB, stage="gate", round=1, branch=BRANCH, worktree=str(worktree))
        (self.job_dir(JOB) / "round-1").mkdir(exist_ok=True)
        res = self.gate(JOB)
        self.assertEqual(res.returncode, 0, res.stdout)

    def test_run_already_in_base_passes(self):
        self.commit(self.repo, {"old.txt": f"{self.secret}\n"}, "add old")
        self.git("push", "-q", "origin", "main")
        self.git("fetch", "-q", "origin")
        res, checks = self.run_gate({"a.txt": f"{self.secret}\n"})
        self.assertEqual(res.returncode, 0, checks)

    def test_run_in_base_with_other_punctuation_passes(self):
        copies = self.copies()
        self.commit(self.repo, {"old.txt": f"{copies['quote']}\n"}, "add old")
        self.git("push", "-q", "origin", "main")
        self.git("fetch", "-q", "origin")
        res, checks = self.run_gate({"a.txt": f"{copies['bold']}\n"})
        self.assertEqual(res.returncode, 0, checks)

    def test_punctuation_in_an_allow_phrase_does_not_matter(self):
        self.set_brain("~/mybrain", leak_allow=[f"**{self.run_words[2].upper()}**, `{self.run_words[3]}`."])
        res, checks = self.run_gate({"a.txt": f"{self.secret}\n"})
        self.assertEqual(res.returncode, 0, checks)

    def test_allow_phrase_of_punctuation_only_excuses_nothing(self):
        self.set_brain("~/mybrain", leak_allow=["** -- |"])
        res, checks = self.run_gate({"a.txt": f"{self.secret}\n"})
        self.assert_leak(res, checks, "notes/idea.md", self.secret)

    def test_source_fails_until_allowed(self):
        res, checks = self.run_gate({"a.txt": f"{self.source_words}\n"})
        self.assert_leak(res, checks, "sources/paper.md", self.source_words)
        self.set_brain("~/mybrain", leak_allow=["beta3 beta4"])
        self.git("worktree", "remove", "--force", self.repo / ".worktrees" / JOB)
        self.git("branch", "-D", BRANCH)
        res, checks = self.run_gate({"a.txt": f"{self.source_words}\n"})
        self.assertEqual(res.returncode, 0, checks)

    def test_unmatched_brain_files_are_not_scanned(self):
        for rel in ("skills/x/SKILL.md", "README.md"):
            with self.subTest(rel):
                words = [f"delta{i}" for i in range(self.n)]
                self.add_brain_file(rel, words)
                res, checks = self.run_gate({"a.txt": " ".join(words) + "\n"})
                self.assertEqual(res.returncode, 0, checks)
                self.assertTrue(checks.startswith("GATE: PASS"), checks)
                self.git("worktree", "remove", "--force", self.repo / ".worktrees" / JOB)
                self.git("branch", "-D", BRANCH)

    def test_rules_and_index_files_fail(self):
        for rel in ("guidelines/x.md", "index.md"):
            with self.subTest(rel):
                words = [f"eps{len(rel)}w{i}" for i in range(self.n)]
                self.add_brain_file(rel, words)
                res, checks = self.run_gate({"a.txt": " ".join(words) + "\n"})
                self.assert_leak(res, checks, rel, " ".join(words))
                self.git("worktree", "remove", "--force", self.repo / ".worktrees" / JOB)
                self.git("branch", "-D", BRANCH)

    def test_leak_extra_file_fails_until_the_key_is_removed(self):
        words = [f"zeta{i}" for i in range(self.n)]
        self.add_brain_file("intents/plan.md", words)
        res, checks = self.run_gate({"a.txt": " ".join(words) + "\n"})
        self.assert_leak(res, checks, "intents/plan.md", " ".join(words))
        block = {k: v for k, v in self.block.items() if k != "leak_extra"}
        self.set_config(brain={**block, "path": "~/mybrain"})
        self.git("worktree", "remove", "--force", self.repo / ".worktrees" / JOB)
        self.git("branch", "-D", BRANCH)
        res, checks = self.run_gate({"a.txt": " ".join(words) + "\n"})
        self.assertEqual(res.returncode, 0, checks)

    def test_symlink_out_of_the_brain_is_not_scanned(self):
        words = [f"eta{i}" for i in range(self.n)]
        (self.tmp / "outside.md").write_text(" ".join(words))
        (self.brain / "notes" / "link.md").symlink_to(self.tmp / "outside.md")
        res, checks = self.run_gate({"a.txt": " ".join(words) + "\n"})
        self.assertEqual(res.returncode, 0, checks)

    def test_malformed_layout_fails_closed(self):
        for key, value in (("rules", "taste.md"), ("context", [1]), ("leak_extra", "inbox/*"), ("index", ["index.md"])):
            with self.subTest(key):
                self.set_brain("~/mybrain", **{key: value})
                res, checks = self.run_gate({"a.txt": "clean\n"})
                self.assertEqual(res.returncode, 1, checks)
                self.assertIn(f"brain.{key}", checks)
                self.git("worktree", "remove", "--force", self.repo / ".worktrees" / JOB)
                self.git("branch", "-D", BRANCH)

    def test_git_folder_of_brain_is_skipped(self):
        res, checks = self.run_gate({"a.txt": " ".join(f"gamma{i}" for i in range(self.n)) + "\n"})
        self.assertEqual(res.returncode, 0, checks)

    def test_no_brain_passes(self):
        for change in ("drop", "null"):
            with self.subTest(change):
                if change == "drop":
                    path = self.repo / "factory" / "config.json"
                    config = json.loads(path.read_text())
                    del config["brain"]
                    path.write_text(json.dumps(config))
                else:
                    self.set_brain(None)
                res, checks = self.run_gate({"a.txt": f"{self.secret}\n"})
                self.assertEqual(res.returncode, 0, checks)
                self.assertNotIn("Leak check", checks)
                self.git("worktree", "remove", "--force", self.repo / ".worktrees" / JOB)
                self.git("branch", "-D", BRANCH)


class MissingBrainTest(LeakBase):
    def test_missing_directory_fails_gate_and_refuses_comment(self):
        self.set_brain("~/nowhere")
        res, checks = self.run_gate({"a.txt": "clean\n"})
        self.assertEqual(res.returncode, 1, checks)
        self.assertIn("is not a directory", checks)
        self.add_issue(1, "Add dark mode to the app")
        self.write_job(JOB + "x", issue=1)
        self.write_intake(JOB + "x", decision="NEEDS-INFO")
        res = self.job("advance", JOB + "x", "needs-info")
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual([], [c for c in self.gh_calls() if c[:2] == ["issue", "comment"]])
