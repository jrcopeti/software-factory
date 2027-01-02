"""The leak check in preflight, on a fake brain under a temporary HOME."""

import sys

from tests.leak_env import LeakBase


class PushHookWarningTest(LeakBase):
    """The warning when a brain is set and no pre-push hook calls leak-push."""

    def hook_lines(self):
        res = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight", "--offline"])
        self.assertNotIn("Traceback", res.stderr)
        return [l for l in res.stdout.splitlines() if "leak-push" in l], res.returncode

    def add_hook(self, folder, text="#!/bin/sh\nexec factory/bin/leak-push\n", mode=0o755):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "pre-push").write_text(text)
        (folder / "pre-push").chmod(mode)

    def test_no_hook_warns_and_changes_no_exit_code(self):
        lines, code = self.hook_lines()
        self.assertEqual(len(lines), 1, lines)
        self.assertTrue(lines[0].startswith("warn "), lines)
        self.assertIn("Add an executable pre-push file", lines[0])
        self.add_hook(self.repo / ".git" / "hooks")
        self.assertEqual(self.hook_lines(), ([], code))

    def test_a_hook_that_does_not_name_leak_push_warns(self):
        self.add_hook(self.repo / ".git" / "hooks", "#!/bin/sh\nexit 0\n")
        self.assertEqual(len(self.hook_lines()[0]), 1)

    def test_a_hook_git_skips_because_it_is_not_executable_warns(self):
        self.add_hook(self.repo / ".git" / "hooks", mode=0o644)
        self.assertEqual(len(self.hook_lines()[0]), 1)

    def test_core_hooks_path_is_followed(self):
        self.add_hook(self.repo / ".git" / "hooks")
        for value, folder in ((".githooks", self.repo / ".githooks"), ("~/hooks", self.tmp / "hooks")):
            with self.subTest(value=value):
                self.git("config", "core.hooksPath", value)
                self.assertEqual(len(self.hook_lines()[0]), 1)
                self.add_hook(folder)
                self.assertEqual(self.hook_lines()[0], [])

    def test_a_hook_that_cannot_be_read_warns(self):
        (self.repo / ".git" / "hooks" / "pre-push").mkdir(parents=True)
        self.assertEqual(len(self.hook_lines()[0]), 1)

    def test_no_brain_gives_no_warning(self):
        self.set_brain(None)
        self.assertEqual(self.hook_lines()[0], [])
        self.set_config(brain=None)
        self.assertEqual(self.hook_lines()[0], [])


class LeakPreflightTest(LeakBase):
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
        self.assertIn("brain leak: runs 1, tracked files 1; run factory/bin/preflight --leaks", lines[0])
        self.assertEqual(clean.returncode, res.returncode)

    def many(self, files, brain_rel="notes/many.md"):
        """Track `files` base files, file i holding i+1 brain runs on separate lines."""
        runs = [[f"w{i}x{j}y{k}" for k in range(self.n)] for i in range(files) for j in range(i + 1)]
        self.add_brain_file(brain_rel, [w for r in runs for w in (*r, "between")])  # "between" so no run spans two lines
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

    def test_many_files_give_one_line_whose_command_lists_every_run(self):
        self.many(25)
        runs = sum(range(1, 26))
        lines = self.leak_lines(self.preflight())
        self.assertEqual([f"warn brain leak: runs {runs}, tracked files 25; "
                          "run factory/bin/preflight --leaks to list every one"], lines)
        command = lines[0].split("; run ")[1].split(" to list")[0]
        listed = self.leak_lines(self.run_cmd(command.split(), cwd=self.repo))
        self.assertEqual(runs, len(listed))
        self.assertEqual({f"docs/f{i:02d}.md:{j + 1}" for i in range(25) for j in range(i + 1)},
                         {l.split()[3] for l in listed})

    def test_leaks_flag_gives_the_file_line_of_a_punctuated_copy(self):
        self.commit(self.repo, {"docs/old.md": f"# Title\n\n---\n{self.copies()['quote']}\n"}, "add old")
        self.git("push", "-q", "origin", "main")
        self.git("fetch", "-q", "origin")
        res = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight", "--offline", "--leaks"])
        lines = self.leak_lines(res)
        self.assertEqual(1, len(lines), res.stdout)
        self.assertIn(f'docs/old.md:4 copies brain file notes/idea.md: "{self.secret}"', lines[0])

    def test_no_run_gives_no_warning(self):
        self.assertEqual([], self.leak_lines(self.preflight()))

    def test_leaks_flag_lists_every_finding(self):
        self.many(25)
        res = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight", "--offline", "--leaks"])
        lines = self.leak_lines(res)
        self.assertEqual(sum(range(1, 26)), len(lines))
        self.assertIn("docs/f00.md:1 copies brain file notes/many.md", "\n".join(lines))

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
