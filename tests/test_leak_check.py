"""The leak check in gate, job and preflight, on a fake brain under a temporary HOME."""

import json
import sys

from tests.harness import SOURCE, Env

JOB = "001-add-dark-mode"
BRANCH = "test/issue-1-x"


class LeakBase(Env):
    def setUp(self):
        super().setUp()
        self.brain = self.tmp / "mybrain"  # HOME is self.tmp, so this is ~/mybrain
        (self.brain / "sources").mkdir(parents=True)
        (self.brain / "notes").mkdir()
        (self.brain / ".git").mkdir()
        (self.brain / "inbox").mkdir()
        (self.brain / "inbox" / "one").write_text("inbox\n")  # so the template's leak_extra globs both match
        (self.brain / "intents").mkdir()
        (self.brain / "intents" / "a.md").write_text("intent\n")
        self.block = json.loads((SOURCE / "templates" / "config.json").read_text())["brain"]
        self.n = self.block["leak_words"]
        self.run_words = [f"alpha{i}" for i in range(self.n)]
        self.secret = " ".join(self.run_words)
        (self.brain / "notes" / "idea.md").write_text(f"Intro words. {self.secret} and an end.\n")
        self.source_words = " ".join(f"beta{i}" for i in range(self.n))
        (self.brain / "sources" / "paper.md").write_text(f"{self.source_words}\n")
        (self.brain / ".git" / "config").write_text("hidden " + " ".join(f"gamma{i}" for i in range(self.n)))
        self.set_brain("~/mybrain")

    def add_brain_file(self, rel, words):
        path = self.brain / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(" ".join(words) + "\n")

    def set_brain(self, path, **changes):
        self.set_config(brain={**self.block, "path": path, **changes})

    def run_gate(self, files=None, message="change", pr_body=None):
        worktree = self.make_worktree(JOB, BRANCH)
        if files:
            self.commit(worktree, files, message)
        fields = {"pr": 7} if pr_body is not None else {}
        if pr_body is not None:
            self.fixtures["prs"]["7"] = {"body": pr_body}
            self.save_fixtures()
        self.write_job(JOB, stage="gate", round=1, branch=BRANCH, worktree=str(worktree), **fields)
        (self.job_dir(JOB) / "round-1").mkdir(exist_ok=True)
        res = self.gate(JOB)
        return res, (self.job_dir(JOB) / "round-1" / "checks.md").read_text()

    def assert_leak(self, res, checks, rel, phrase):
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertTrue(checks.startswith("GATE: FAIL"), checks)
        self.assertIn("## Leak check", checks)
        self.assertIn(rel, checks)
        self.assertIn(phrase, checks)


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

    def test_unreadable_pr_body_fails(self):
        self.fixtures["prs"] = {}  # the fake gh fails on an unknown PR
        self.save_fixtures()
        worktree = self.make_worktree(JOB, BRANCH)
        self.write_job(JOB, stage="gate", round=1, branch=BRANCH, worktree=str(worktree), pr=7)
        (self.job_dir(JOB) / "round-1").mkdir(exist_ok=True)
        res = self.gate(JOB)
        checks = (self.job_dir(JOB) / "round-1" / "checks.md").read_text()
        self.assertEqual(res.returncode, 1)
        self.assertIn("could not be read", checks)

    def test_commit_message_fails(self):
        res, checks = self.run_gate({"a.txt": "clean\n"}, message=f"feat: {self.secret}")
        self.assert_leak(res, checks, "notes/idea.md", self.secret)
        self.assertIn("commit messages", checks)

    def test_shorter_run_passes(self):
        res, checks = self.run_gate({"a.txt": " ".join(self.run_words[:-1]) + "\n"}, pr_body="clean")
        self.assertEqual(res.returncode, 0, checks)
        self.assertTrue(checks.startswith("GATE: PASS"))

    def test_case_and_whitespace_fail(self):
        res, checks = self.run_gate({"a.txt": "  ".join(self.run_words).upper() + "\n"})
        self.assert_leak(res, checks, "notes/idea.md", self.secret)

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


class CommentTest(LeakBase):
    def intake(self, text):
        self.add_issue(1, "Add dark mode to the app")
        self.write_job()
        self.write_intake(decision="NEEDS-INFO")
        path = self.job_dir(JOB) / "intake.md"
        path.write_text(path.read_text() + f"\n{text}\n")
        return self.job("advance", JOB, "needs-info")

    def posts(self):
        return [c for c in self.gh_calls() if c[:2] == ["issue", "comment"]]

    def test_unmatched_brain_file_posts(self):
        words = [f"delta{i}" for i in range(self.n)]
        self.add_brain_file("README.md", words)
        res = self.intake("Copied: " + " ".join(words))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(1, len(self.posts()))

    def test_leak_posts_nothing(self):
        res = self.intake(f"Copied: {self.secret}")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("notes/idea.md", res.stderr)
        self.assertEqual([], self.posts())

    def test_clean_comment_posts(self):
        res = self.intake("Nothing private here.")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(1, len(self.posts()))

    def test_no_brain_posts(self):
        self.set_brain(None)
        res = self.intake(f"Copied: {self.secret}")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(1, len(self.posts()))


class PreflightTest(LeakBase):
    def preflight(self):
        return self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight", "--offline"])

    def leak_lines(self, res):
        return [l for l in res.stdout.splitlines() if "brain leak:" in l]

    def track(self):
        self.commit(self.repo, {"docs/old.md": f"first line\n{self.secret}\n"}, "add old")
        self.git("push", "-q", "origin", "main")
        self.git("fetch", "-q", "origin")

    def test_warns_about_base_leak_and_still_exits_the_same(self):
        self.set_brain("~/mybrain", leak_allow=[self.run_words[3]])
        clean = self.preflight()
        self.track()
        self.assertEqual([], self.leak_lines(clean))
        self.set_brain("~/mybrain")
        res = self.preflight()
        lines = self.leak_lines(res)
        self.assertEqual(1, len(lines), res.stdout)
        self.assertIn("docs/old.md", lines[0])
        self.assertIn("first at line 2", lines[0])
        self.assertIn("notes/idea.md", lines[0])
        self.assertEqual(clean.returncode, res.returncode)

    def many(self, files, brain_rel="notes/many.md"):
        """Track `files` base files, file i holding i+1 brain runs on separate lines."""
        runs = [[f"w{i}x{j}y{k}" for k in range(self.n)] for i in range(files) for j in range(i + 1)]
        self.add_brain_file(brain_rel, [w for r in runs for w in (*r, "|")])  # "|" so no run spans two lines
        tracked = {f"docs/f{i:02d}.md": "".join(" ".join(runs[sum(range(i + 1)) + j]) + "\n" for j in range(i + 1))
                   for i in range(files)}
        self.commit(self.repo, tracked, "add many")
        self.git("push", "-q", "origin", "main")
        self.git("fetch", "-q", "origin")

    def test_unmatched_brain_file_gives_no_warning(self):
        self.add_brain_file("skills/x/SKILL.md", ["skl" + str(i) for i in range(self.n)])
        self.commit(self.repo, {"docs/s.md": " ".join("skl" + str(i) for i in range(self.n)) + "\n"}, "add s")
        self.git("push", "-q", "origin", "main")
        self.git("fetch", "-q", "origin")
        self.assertEqual([], [l for l in self.preflight().stdout.splitlines() if "brain leak:" in l])

    def test_prints_the_scan_count(self):
        self.add_brain_file("guidelines/x.md", ["a"])
        self.add_brain_file("index.md", ["b"])
        self.add_brain_file("intents/plan.md", ["c"])
        self.add_brain_file("skills/x/SKILL.md", ["e"])
        # notes/idea.md, sources/paper.md, inbox/one, intents/a.md and the three files above
        lines = [l for l in self.preflight().stdout.splitlines() if "brain leak scan" in l]
        self.assertEqual(1, len(lines))
        self.assertTrue(lines[0].startswith("ok"), lines)
        self.assertIn("brain leak scan: 7 files", lines[0])

    def test_groups_warnings_to_ten_files(self):
        self.many(25)
        res = self.preflight()
        lines = self.leak_lines(res)
        files = [l for l in lines if "more files" not in l]
        self.assertEqual(10, len(files), res.stdout)
        self.assertEqual([f"docs/f{i:02d}.md" for i in range(24, 14, -1)], [l.split()[3] for l in files])
        self.assertIn("runs 25", files[0])
        self.assertIn("line 1", files[0])
        self.assertIn("notes/many.md", files[0])
        more = [l for l in lines if "more files" in l]
        self.assertEqual(1, len(more))
        self.assertIn("15 more files", more[0])
        self.assertIn("preflight --leaks", more[0])

    def test_ten_files_or_fewer_print_no_more_line(self):
        self.many(10)
        lines = self.leak_lines(self.preflight())
        self.assertEqual(10, len(lines))
        self.assertEqual([], [l for l in lines if "more files" in l])

    def test_leaks_flag_lists_every_finding(self):
        self.many(25)
        res = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight", "--offline", "--leaks"])
        lines = self.leak_lines(res)
        self.assertEqual(sum(range(1, 26)), len(lines))
        self.assertIn("docs/f00.md:1 copies brain file notes/many.md", "\n".join(lines))
        self.assertEqual([], [l for l in res.stdout.splitlines() if "more files" in l])

    def test_allow_silences_the_warning(self):
        self.track()
        self.set_brain("~/mybrain", leak_allow=[f"{self.run_words[2]} {self.run_words[3]}"])
        self.assertEqual([], self.leak_lines(self.preflight()))

    def test_missing_base_ref_warns(self):
        self.git("update-ref", "-d", "refs/remotes/origin/main")
        res = self.preflight()
        self.assertIn("skipped", "\n".join(self.leak_lines(res) + [l for l in res.stdout.splitlines() if "leak" in l]))

    def test_no_brain_prints_no_leak_line(self):
        self.track()
        self.set_brain(None)
        self.assertEqual([], [l for l in self.preflight().stdout.splitlines() if "brain" in l])
        res, checks = self.run_gate({"a.txt": f"{self.secret}\n"})
        self.assertEqual(res.returncode, 0, checks)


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
