"""`leak-push`: refuses a push whose added lines or commit messages copy the brain."""

import unittest

from tests.leak_env import BRANCH, JOB, LeakBase

DELETE = "0" * 40
# The hook INSTALL.md tells the owner to add, word for word.
HOOK = '''#!/bin/sh
exec "$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/factory/bin/leak-push" "$@"
'''

# The lines INSTALL.md gives for a hook the project already has. They go right after its `#!` line.
EXISTING_HOOK_LINES = '''refs=$(cat)
leak_push="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/factory/bin/leak-push"
printf '%s\\n' "$refs" | "$leak_push" "$@" || exit 1
exec <<EOF
$refs
EOF
'''


class LeakPushBase(LeakBase):
    def branch(self, files, message="change", name=JOB, branch=BRANCH):
        """A worktree with one commit on origin/main; returns it and the commit."""
        worktree = self.make_worktree(name, branch)
        self.commit(worktree, files, message)
        return worktree, self.git("rev-parse", "HEAD", cwd=worktree)

    def line(self, commit, ref=f"refs/heads/{BRANCH}"):
        return f"{ref} {commit} refs/heads/{BRANCH} {DELETE}\n"

    def leak_push(self, stdin):
        return self.run_cmd([self.repo / "factory" / "bin" / "leak-push", "origin", "url"], stdin=stdin)

    def assert_leak(self, res, text, rel="notes/idea.md"):
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        (line,) = res.stderr.splitlines()
        self.assertTrue(line.startswith("leak-push:"), line)
        self.assertIn(text, line)
        self.assertIn(rel, line)
        self.assertNotIn(self.run_words[0], res.stdout + res.stderr)

    def assert_cannot_check(self, res, reason):
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertTrue(res.stderr.startswith("leak-push:"), res.stderr)
        self.assertIn(reason, res.stderr)
        self.assertNotIn("Traceback", res.stderr)

    def assert_passes(self, res):
        self.assertEqual((res.returncode, res.stdout, res.stderr), (0, "", ""))


class LeakPushTest(LeakPushBase):
    def test_an_added_line_refuses_the_push(self):
        commit = self.branch({"a.txt": f"x {self.secret} y\n"})[1]
        self.assert_leak(self.leak_push(self.line(commit)), "added lines")

    def test_a_commit_message_refuses_the_push(self):
        commit = self.branch({"a.txt": "clean\n"}, message=f"feat: {self.secret}")[1]
        self.assert_leak(self.leak_push(self.line(commit)), "commit messages")

    def test_the_pushed_commit_is_judged_and_not_head(self):
        worktree, leaking = self.branch({"a.txt": f"{self.secret}\n"})
        self.git("reset", "-q", "--hard", "origin/main", cwd=worktree)
        self.commit(worktree, {"b.txt": "clean\n"})
        clean = self.git("rev-parse", "HEAD", cwd=worktree)
        self.assert_leak(self.leak_push(self.line(leaking)), "added lines")
        self.assert_passes(self.leak_push(self.line(clean)))

    def test_the_second_of_two_refs_refuses_the_push(self):
        clean = self.branch({"a.txt": "clean\n"})[1]
        leaking = self.branch({"a.txt": f"{self.secret}\n"}, name="other", branch="test/other")[1]
        self.assert_leak(self.leak_push(self.line(clean) + self.line(leaking)), f"added lines of {leaking}")

    def test_an_added_line_of_the_first_of_two_refs_refuses_the_push(self):
        leaking = self.branch({"a.txt": f"{self.secret}\n"})[1]
        clean = self.branch({"b.txt": "clean\n"}, name="other", branch="test/other")[1]
        self.assert_leak(self.leak_push(self.line(leaking) + self.line(clean)), f"added lines of {leaking}")

    def test_a_message_of_the_first_of_two_refs_refuses_the_push(self):
        leaking = self.branch({"a.txt": "clean\n"}, message=self.secret)[1]
        clean = self.branch({"b.txt": "clean\n"}, name="other", branch="test/other")[1]
        self.assert_leak(self.leak_push(self.line(leaking) + self.line(clean)), f"commit messages of {leaking}")

    def test_an_added_line_refuses_the_push_when_git_always_colours(self):
        commit = self.branch({"a.txt": f"{self.secret}\n"})[1]
        self.git("config", "color.ui", "always")
        self.assert_leak(self.leak_push(self.line(commit)), "added lines")

    def test_every_leak_gets_a_line(self):
        commit = self.branch({"a.txt": f"{self.secret}\n{self.source_words}\n"}, message=self.secret)[1]
        res = self.leak_push(self.line(commit))
        self.assertEqual(res.returncode, 1)
        lines = res.stderr.splitlines()
        self.assertEqual(len(lines), 3, lines)
        for line, text, rel in zip(lines, ("added lines", "added lines", "commit messages"),
                                   ("notes/idea.md", "sources/paper.md", "notes/idea.md")):
            self.assertIn(f"{text} of {commit}", line)
            self.assertIn(rel, line)

    def test_a_local_ref_with_spaces_is_read(self):
        commit = self.branch({"a.txt": f"{self.secret}\n"})[1]
        self.assert_leak(self.leak_push(self.line(commit, ref="HEAD^{/some more words}")), "added lines")

    def test_a_copy_split_across_hunks_and_files_refuses_the_push(self):
        half = self.n // 2
        first, second = " ".join(self.run_words[:half]), " ".join(self.run_words[half:])
        self.commit(self.repo, {"a.txt": "old one\nkeep\nold two\n"}, "add a.txt")
        self.git("push", "-q", "origin", "main")
        self.git("fetch", "-q", "origin")
        for name, files in (("hunks", {"a.txt": f"{first}\nkeep\n{second}\n"}),
                            ("files", {"b.txt": f"{first}\n", "c.txt": f"{second}\n"})):
            with self.subTest(split=name):
                commit = self.branch(files, name=name, branch=f"test/{name}")[1]
                self.assert_leak(self.leak_push(self.line(commit)), "added lines")

    def test_a_clean_push_passes(self):
        self.assert_passes(self.leak_push(self.line(self.branch({"a.txt": "clean\n"})[1])))

    def test_a_run_the_base_holds_passes(self):
        self.commit(self.repo, {"old.txt": f"{self.secret}\n"}, "add old")
        self.git("push", "-q", "origin", "main")
        self.git("fetch", "-q", "origin")
        self.assert_passes(self.leak_push(self.line(self.branch({"a.txt": f"{self.secret}\n"})[1])))

    def on_base(self, files, message="base change"):
        self.commit(self.repo, files, message)
        self.git("push", "-q", "origin", "main")
        self.git("fetch", "-q", "origin")

    def test_a_clean_branch_passes_after_the_base_removes_a_file_it_started_with(self):
        self.on_base({"old.txt": f"{self.secret}\n"})
        commit = self.branch({"a.txt": "clean\n"})[1]
        self.on_base({"old.txt": None})
        self.assert_passes(self.leak_push(self.line(commit)))

    def test_a_clean_branch_passes_when_a_newer_base_commit_message_leaks(self):
        commit = self.branch({"a.txt": "clean\n"})[1]
        self.on_base({"b.txt": "clean\n"}, message=self.secret)
        self.assert_passes(self.leak_push(self.line(commit)))

    def test_a_ref_with_a_unicode_line_separator_passes(self):
        commit = self.branch({"a.txt": "clean\n"})[1]
        self.assert_passes(self.leak_push(self.line(commit, ref="refs/heads/a\u2028b")))

    def test_a_delete_and_an_empty_push_pass_even_with_a_missing_brain(self):
        self.set_brain("~/nowhere")
        for stdin in (f"(delete) {DELETE} refs/heads/{BRANCH} {'1' * 40}\n", ""):
            with self.subTest(stdin=stdin):
                self.assert_passes(self.leak_push(stdin))

    def test_a_delete_does_not_hide_the_next_ref(self):
        commit = self.branch({"a.txt": f"{self.secret}\n"})[1]
        delete = f"(delete) {DELETE} refs/heads/old {'1' * 40}\n"
        self.assert_leak(self.leak_push(delete + self.line(commit)), "added lines")

    def test_no_brain_passes_even_without_the_base_ref(self):
        self.set_brain(None)
        commit = self.branch({"a.txt": f"{self.secret}\n"})[1]
        self.git("update-ref", "-d", "refs/remotes/origin/main")
        self.assert_passes(self.leak_push(self.line(commit)))

    def test_a_brain_that_is_not_a_folder_refuses_with_the_reason(self):
        self.set_brain("~/nowhere")
        self.assert_cannot_check(self.leak_push(self.line(self.branch({"a.txt": "clean\n"})[1])),
                                 "the leak check could not run: brain.path is set but")

    def test_a_missing_base_ref_refuses_with_the_reason(self):
        commit = self.branch({"a.txt": "clean\n"})[1]
        self.git("update-ref", "-d", "refs/remotes/origin/main")
        self.assert_cannot_check(self.leak_push(self.line(commit)), "origin/main")

    def test_a_commit_git_does_not_know_refuses_with_the_reason(self):
        self.assert_cannot_check(self.leak_push(self.line("1" * 40)), "`git diff` failed")

    def test_a_line_without_four_fields_refuses_with_the_reason(self):
        self.assert_cannot_check(self.leak_push("refs/heads/x abc refs/heads/x\n"), "four pre-push fields")

    def test_a_malformed_brain_block_refuses_without_a_traceback(self):
        commit = self.branch({"a.txt": "clean\n"})[1]
        whole = {**self.block, "path": "~/mybrain"}
        for name, block in (("no leak_words", {k: v for k, v in whole.items() if k != "leak_words"}),
                            ("leak_words null", {**whole, "leak_words": None}),
                            ("leak_words text", {**whole, "leak_words": "12"}),
                            ("leak_allow null", {**whole, "leak_allow": None})):
            with self.subTest(name):
                self.set_config(brain=block)
                self.assert_cannot_check(self.leak_push(self.line(commit)), "the leak check could not run: ")


class PrePushHookTest(LeakPushBase):
    """A real `git push` from a linked worktree, through the hook the docs give."""
    TEXT = HOOK

    def setUp(self):
        super().setUp()
        hook = self.repo / ".githooks" / "pre-push"
        hook.write_text(self.TEXT)
        hook.chmod(0o755)
        self.git("add", ".githooks")
        self.git("commit", "-q", "-m", "add the hook")
        self.git("push", "-q", "origin", "main")
        self.git("fetch", "-q", "origin")
        self.git("config", "core.hooksPath", ".githooks")

    def push(self, worktree):
        return self.run_cmd(["git", "push", "-u", "origin", BRANCH], cwd=worktree)

    def on_origin(self):
        return self.git("for-each-ref", "--format=%(objectname)", f"refs/heads/{BRANCH}", cwd=self.origin)

    def test_a_leaking_push_leaves_origin_without_the_branch(self):
        worktree = self.branch({"a.txt": f"{self.secret}\n"})[0]
        res = self.push(worktree)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("leak-push:", res.stderr)
        self.assertIn("notes/idea.md", res.stderr)
        self.assertEqual(self.on_origin(), "")

    def test_a_clean_push_lands(self):
        worktree, commit = self.branch({"a.txt": "clean\n"})
        res = self.push(worktree)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.on_origin(), commit)


class ExistingHookTest(PrePushHookTest):
    """The same pushes when the project's own hook reads git's lines from stdin, as Git LFS does."""
    TEXT = f"#!/bin/sh\n{EXISTING_HOOK_LINES}cat > \"$HOME/project-hook\"\n"

    def test_the_projects_own_commands_still_get_gits_lines(self):
        worktree, commit = self.branch({"a.txt": "clean\n"})
        self.assertEqual(self.push(worktree).returncode, 0)
        self.assertEqual((self.tmp / "project-hook").read_text(), self.line(commit))

    def test_a_push_with_nothing_new_passes(self):
        worktree = self.branch({"a.txt": "clean\n"})[0]
        for _ in range(2):
            res = self.push(worktree)
            self.assertEqual(res.returncode, 0, res.stderr)


if __name__ == "__main__":
    unittest.main()
