"""`job close-out`: lists the merged jobs no record shows yet, and writes their records with --yes or --here."""

import importlib.util
import json
import os
import re
import shlex
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from tests.harness import SOURCE, shared_gh
from tests.leak_env import LeakBase

sys.path.insert(0, str(SOURCE / "factory"))
from lib.closeout import is_done
from lib.paths import is_regular
from lib.reports import read_bookkeeping

BOOK = "## Devlog\n\n- **Built.** It works.\n  More of it.\n- Checked.\n\n## Changelog\n\n### Added\n- A thing\n  on two lines.\n"
NO_DEVLOG = "## Devlog\n\nNone.\n\n## Changelog\n\n### Fixed\n- A fix.\n"
NO_CHANGELOG = "## Devlog\n\n- Built.\n\n## Changelog\n\nNone.\n"
PLAN = """# Plan

| Prefix | # | Status |
|---|---|---|
| NOT | 1 | the steps table |

## Steps

| Prefix | # | Step | Tasks | Status |
|---|---|---|---|---|
| ABC | 1 | The `a \\| b` step | run `x \\| y` | todo |
| ABC | 2 | Second | more | todo |
| ABC | 3 | Third | more | done 2026-01-01 (#3) |

## Open

| ABC | 1 | after the table | x | todo |
"""
DEVLOG = "# Devlog\n\n## 2026-01-01: ABC-3 Third (#3)\n\n- Old.\n"
CHANGELOG = """# Changelog

## Unreleased

### Added
- Old thing ([#3](https://example.invalid/pull/3)).

### Fixed
- Old fix ([#4](https://example.invalid/pull/4)).

## 0.1.0

### Added
- First.
"""
P, D = "docs/abc/PLAN.md", "docs/abc/DEVLOG.md"
LINK = "([#7](https://example.invalid/pull/7))"
NOTHING = "close-out: nothing to record\n"


def marker(step, plan=P):
    return f"<!-- epic:{plan} step:{step} -->"


def today():
    return datetime.now(timezone.utc).date().isoformat()


class CloseOutEnv(LeakBase):
    """A repo whose base has a plan, a devlog and a changelog, and no brain unless a test sets one."""

    def setUp(self):
        super().setUp()
        path = self.repo / "factory" / "config.json"
        config = json.loads(path.read_text())
        config.pop("brain")
        path.write_text(json.dumps(config, indent=2) + "\n")
        self.set_scanners()
        self.publish({P: PLAN, D: DEVLOG, "CHANGELOG.md": CHANGELOG,
                      ".gitignore": "factory/jobs/\n.worktrees/\n__pycache__/\n"})

    def publish(self, files, message="records"):
        """Commit files in the main checkout and push them to the base. None deletes one."""
        for name, content in files.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if content is None:
                path.unlink()
            else:
                path.write_bytes(content if isinstance(content, bytes) else content.encode())
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        self.git("push", "-q", "origin", "HEAD:main")

    def merged(self, job_id="001-a", pr=7, step=1, book=BOOK, at="2026-02-03T10:00:00Z", first=None, **fields):
        """A merged job, with the epic marker of step on the first line of its issue's body, or `first` there."""
        self.write_job(job_id, **{"stage": "merged", "round": 1, "pr": pr, "branch": f"feat/issue-{pr}-x",
                                  "pr_url": f"https://example.invalid/pull/{pr}", **fields})
        first = first or (marker(step) if step else "Do it.")
        (self.job_dir(job_id) / "issue.md").write_text(f"# Issue #1: T\n\n## Body\n\n> {first}\n> \n> More.\n")
        if book is not None:
            (self.job_dir(job_id) / "bookkeeping.md").write_text(book)
        self.fixtures["prs"][str(pr)] = {"state": "MERGED", "mergedAt": at}
        self.save_fixtures()

    def open_pr(self, number, branch, files=()):
        self.fixtures["pr_list"].append({"number": number, "headRefName": branch})
        self.fixtures.setdefault("pr_files", {})[str(number)] = list(files)
        self.save_fixtures()

    def close_out(self, *args, cwd=None):
        return self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "job", "close-out", *args], cwd=cwd)

    def done(self, *args, cwd=None):
        """The stdout of a run that must exit 0."""
        res = self.close_out(*args, cwd=cwd)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        return res.stdout

    def creates(self):
        return [c for c in self.gh_calls() if c[:2] == ["pr", "create"]]

    def state(self, cwd=None):
        """What a refusal must leave alone."""
        return (self.git("status", "--porcelain", "--untracked-files=all", cwd=cwd), self.git("diff", "HEAD", cwd=cwd),
                self.git("worktree", "list"), self.git("for-each-ref", "refs/heads"),
                self.git("ls-remote", "origin"), self.creates())

    def assert_refused(self, args, *words, cwd=None):
        """The command refuses with these words and changes nothing. Returns the result."""
        before = self.state(cwd)
        res = self.close_out(*args, cwd=cwd)
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertNotIn("Traceback", res.stderr)
        self.assertNotIn("record\t", res.stdout)
        for word in words:
            self.assertIn(word, res.stderr)
        self.assertEqual(self.state(cwd), before)
        return res

    def pushed(self, name, branch=None):
        """A file's bytes on origin's close-out branch."""
        res = self.run_cmd(["git", "--git-dir", self.origin, "show", f"{branch or self.branch()}:{name}"])
        self.assertEqual(res.returncode, 0, res.stderr)
        return res.stdout

    def branch(self):
        return f"chore/close-out-{today()}"

    def on_branch(self, name="plans"):
        self.git("switch", "-q", "-c", name)

    def read(self, name, top=None):
        return ((top or self.repo) / name).read_bytes().decode()


class ListTest(CloseOutEnv):
    def test_a_merged_epic_job_is_listed_and_nothing_changes(self):
        self.merged()
        before = self.state()
        self.assertEqual(self.done(), "record\t001-a\tABC-1\t#7\n")
        self.assertEqual(self.state(), before)
        self.assertFalse((self.repo / ".worktrees" / "close-out").exists())

    def test_no_jobs(self):
        self.assertEqual(self.done(), NOTHING)

    def test_an_archived_job_is_listed(self):
        self.merged(archived="2026-03-01T00:00:00Z")
        self.assertIn("record\t001-a", self.done())

    def test_a_done_row_is_recorded_and_its_file_is_not_read(self):
        self.merged(step=3, pr=3, book="broken")
        self.assertEqual(self.done(), NOTHING)

    def test_only_merged_jobs_are_looked_at(self):
        for stage, state in (("rejected", "CLOSED"), ("approved", "OPEN"), ("needs-human", "CLOSED")):
            with self.subTest(stage=stage):
                self.merged(stage=stage)
                self.set_pr(7, state)
                self.assertEqual(self.done(), NOTHING)
                self.assertEqual(self.job_state("001-a")["stage"], stage)

    def test_the_base_is_fetched(self):
        self.merged()
        other = self.tmp / "other"
        self.git("clone", "-q", str(self.origin), str(other))
        path = other / P
        path.write_text(path.read_text().replace("| todo |", "| done |", 1))
        self.git("commit", "-qam", "done", cwd=other)
        self.git("push", "-q", "origin", "main", cwd=other)
        self.assertEqual(self.done(), NOTHING)

    def test_the_time_is_asked_only_for_a_job_that_waits(self):
        self.merged()
        self.merged("002-b", pr=3, step=3)
        self.done()
        self.assertEqual([c[2] for c in self.gh_calls() if c[:2] == ["pr", "view"]], ["7"])

    def test_the_marker_counts_only_on_the_first_body_line(self):
        self.merged(first="No marker here.")
        issue = self.job_dir("001-a") / "issue.md"
        issue.write_text(issue.read_text() + f"> {marker(1)}\n\n## Comments\n\n> {marker(2)}\n")
        self.assertEqual(self.done(), "record\t001-a\tno step\t#7\n")

    def test_other_arguments_are_refused(self):
        for args in (["--nope"], ["--yes", "--here"], ["001-a"], ["--yes", "--yes"]):
            with self.subTest(args=args):
                self.assertIn("bad arguments", self.assert_refused(args).stderr)

    def test_the_usage_has_the_three_forms(self):
        usage = [line.strip() for line in self.job().stdout.splitlines()]
        for form in ("job close-out  ", "job close-out --yes  ", "job close-out --here  "):
            self.assertTrue(any(line.startswith(form) for line in usage), form)

    def test_a_second_table_under_steps_is_not_read(self):
        self.publish({P: PLAN.replace("\n## Open", "\nNotes:\n\n| ABC | 1 | x | x | todo |\n\n## Open")})
        self.merged()
        self.assertEqual(self.done(), "record\t001-a\tABC-1\t#7\n")

    def test_a_table_in_another_section_is_not_the_steps_table(self):
        self.publish({P: PLAN.replace("## Steps\n", "## Steps\n\n## Notes\n")})
        self.merged()
        self.assertIn("warn\t001-a\tdocs/abc/PLAN.md has no Steps table", self.done())


class MoveTest(CloseOutEnv):
    def test_a_job_merged_on_github_is_moved_and_recorded(self):
        for n, args in enumerate(([], ["--yes"], ["--here"]), 1):
            with self.subTest(args=args):
                self.merged(stage="needs-human")
                if args == ["--here"]:
                    self.fixtures["pr_list"] = []  # the --yes run's PR
                    self.save_fixtures()
                    self.on_branch()
                self.assertIn("record\t001-a\tABC-1\t#7\n", self.done(*args))
                job = self.job_state("001-a")
                self.assertEqual((job["stage"], job["merged_by"]), ("merged", "owner"))

    def test_a_merge_the_factory_began_keeps_its_name(self):
        self.merged(stage="approved", merged_by="factory")
        self.done()
        self.assertEqual(self.job_state("001-a")["merged_by"], "factory")

    def test_a_model_with_no_price_is_a_failed_move_of_its_job_only(self):
        self.merged(stage="needs-human")
        self.merged("002-b", pr=8, step=2, issue=2)
        project = re.sub(r"[^A-Za-z0-9]", "-", str(self.repo))
        agent = self.tmp / "claude" / "projects" / project / "s" / "subagents" / "agent-1.jsonl"
        agent.parent.mkdir(parents=True)
        agent.write_text("".join(json.dumps(line) + "\n" for line in (
            {"type": "user", "message": {"content": f"Job folder: {self.job_dir('001-a')}/"}},
            {"type": "assistant", "message": {"id": "m1", "model": "brand-new-model",
                                              "usage": {"input_tokens": 10, "output_tokens": 5}}})))
        out = self.done().splitlines()
        self.assertEqual(len(out), 2, out)
        self.assertTrue(out[0].startswith("warn\t001-a\t"), out)
        self.assertIn("no price for model brand-new-model", out[0])
        self.assertEqual(out[1], "record\t002-b\tABC-2\t#8")
        res = self.job("queue")
        self.assertEqual((res.returncode, res.stderr), (1, "job: no price for model brand-new-model in "
                                                           "factory/config.json prices_usd_per_mtok\n"))

    def test_a_job_with_no_pull_request_is_not_asked_about(self):
        self.write_job(stage="build", round=1)
        self.assertEqual(self.done(), NOTHING)
        self.assertEqual([c for c in self.gh_calls() if c[:2] == ["pr", "view"]], [])

    def test_a_closed_pull_request_moves_nothing(self):
        self.merged(stage="approved")
        self.set_pr(7, "CLOSED")
        self.done()
        self.assertEqual(self.job_state("001-a")["stage"], "approved")

    def test_job_queue_still_hands_only_an_approved_job_with_a_closed_pull_request_to_the_owner(self):
        for stage, state, ends in (("approved", "CLOSED", "needs-human"), ("approved", "OPEN", "approved"),
                                   ("review", "CLOSED", "review")):
            with self.subTest(stage=stage, state=state):
                self.merged(stage=stage)
                self.set_pr(7, state)
                res = self.job("queue")
                self.assertEqual(res.returncode, 0, res.stderr)
                self.assertEqual(self.job_state("001-a")["stage"], ends)

    def test_a_job_whose_state_is_unknown_is_left_out_and_the_next_goes_on(self):
        self.merged("002-b", pr=8, step=2)
        for name, answer in (("no state", {}), ("a list", []), ("null", None), ("a number", {"state": 5}), ("a null state", {"state": None}),
                             ("a nested list", {"state": ["MERGED"]}), ("another word", {"state": "merged"})):
            with self.subTest(name):
                self.merged(stage="approved")
                self.fixtures["prs"]["7"] = answer
                self.save_fixtures()
                out = self.done().splitlines()
                self.assertEqual(len(out), 2, out)
                self.assertTrue(out[0].startswith("warn\t001-a\t"), out)
                self.assertEqual(out[1], "record\t002-b\tABC-2\t#8")
                self.assertEqual(self.job_state("001-a")["stage"], "approved")

    def test_a_failed_move_is_left_out_and_the_next_goes_on(self):
        self.merged("002-b", pr=8, step=2)
        for name, setup in (("gh fails", lambda: self.fixtures.update(fail=[["pr", "view", "7", "--json", "state"]])),
                            ("the label fails", lambda: self.fixtures.update(fail=[["issue", "edit"]])),
                            ("no branch", lambda: self.write_job("001-a", stage="needs-human", pr=7, round=1))):
            with self.subTest(name):
                self.merged(stage="needs-human")
                setup()
                self.save_fixtures()
                out = self.done().splitlines()
                self.assertEqual(len(out), 2, out)
                self.assertTrue(out[0].startswith("warn\t001-a\t"), out)
                self.assertEqual(out[1], "record\t002-b\tABC-2\t#8")
                self.assertEqual(self.job_state("001-a")["stage"], "needs-human")


class YesTest(CloseOutEnv):
    def test_yes_writes_the_records_and_opens_one_pull_request(self):
        self.merged()
        main = self.git("rev-parse", "origin/main")
        out = self.done("--yes")
        self.assertEqual(out, "record\t001-a\tABC-1\t#7\nhttps://example.invalid/pull/8\n")
        self.assertEqual(self.pushed(P), PLAN.replace("| todo |", "| done 2026-02-03 (#7) |", 1))
        self.assertEqual(self.pushed(D), DEVLOG + "\n## 2026-02-03: ABC-1 The `a | b` step (#7)\n\n"
                                                  "- **Built.** It works.\n  More of it.\n- Checked.\n")
        self.assertEqual(self.pushed("CHANGELOG.md"), CHANGELOG.replace(
            "- Old thing", f"- A thing\n  on two lines {LINK}.\n- Old thing"))
        self.assertEqual(self.creates(), [["pr", "create", "--base", "main", "--head", self.branch(),
                                           "--title=chore: close out 1 job", "--body=- 001-a: ABC-1, #7\n"]])
        worktree = self.repo / ".worktrees" / "close-out"
        self.assertEqual(self.git("status", "--porcelain", cwd=worktree), "")
        self.assertEqual(self.git("branch", "--show-current", cwd=worktree), self.branch())
        self.assertEqual(self.git("log", "--format=%s", f"{main}..HEAD", cwd=worktree), "chore: close out 1 job")
        self.assertEqual(self.git("diff", "--name-only", main, "HEAD", cwd=worktree).split(), ["CHANGELOG.md", D, P])
        self.assertEqual(self.git("ls-remote", "origin", "refs/heads/main").split()[0], main)
        self.assertEqual(self.read(P), PLAN)
        self.assert_no_merge_call()

    def test_the_oldest_merge_is_written_first(self):
        self.merged("001-a", pr=7, step=1, at="2026-02-04T00:30:00+02:00")  # 3 February in UTC
        self.merged("002-b", pr=8, step=2, at="2026-02-03T10:00:00Z")
        self.merged("003-c", pr=10, step=None, book=NO_DEVLOG, at="2026-02-05T10:00:00Z")
        self.merged("004-d", pr=9, step=None, book=NO_DEVLOG, at="2026-02-05T10:00:00Z")
        out = self.done("--yes").splitlines()
        self.assertEqual([line.split("\t")[1:] for line in out[:4]],
                         [["002-b", "ABC-2", "#8"], ["001-a", "ABC-1", "#7"],
                          ["004-d", "no step", "#9"], ["003-c", "no step", "#10"]])
        self.assertEqual([line for line in self.pushed(D).splitlines() if line.startswith("## ")][1:],
                         ["## 2026-02-03: ABC-2 Second (#8)", "## 2026-02-03: ABC-1 The `a | b` step (#7)"])
        added = self.pushed("CHANGELOG.md")
        self.assertLess(added.index("[#7]"), added.index("[#8]"))
        self.assertLess(added.index("[#10]"), added.index("[#9]"))
        self.assertEqual(self.creates()[0][-2:], [
            "--title=chore: close out 4 jobs",
            "--body=- 002-b: ABC-2, #8\n- 001-a: ABC-1, #7\n- 004-d: no step, #9\n- 003-c: no step, #10\n"])

    def test_a_second_run_records_nothing(self):
        self.merged()
        self.merged("002-b", pr=9, step=None, book=NO_DEVLOG)
        self.done("--yes")
        self.git("push", "-q", "origin", f"{self.branch()}:main")
        self.fixtures["pr_list"] = []
        self.save_fixtures()
        before = self.state()
        self.assertEqual(self.done(), NOTHING)
        self.assertEqual(self.done("--yes"), NOTHING)
        self.assertEqual(self.state(), before)

    def test_a_second_run_finds_a_link_on_its_own_line(self):
        self.merged(step=None, book=NO_DEVLOG.replace("A fix.", f"{'x' * 120}."))
        self.done("--yes")
        self.assertIn(f"x\n  {LINK}.\n", self.pushed("CHANGELOG.md"))
        self.git("push", "-q", "origin", f"{self.branch()}:main")
        self.fixtures["pr_list"] = []
        self.save_fixtures()
        before = self.state()
        self.assertEqual(self.done(), NOTHING)
        self.assertEqual(self.done("--yes"), NOTHING)
        self.assertEqual(self.state(), before)

    def test_two_jobs_of_one_row_or_one_pull_request_write_it_once(self):
        self.merged("001-a", pr=7, at="2026-02-04T10:00:00Z")
        self.merged("002-b", pr=8, at="2026-02-03T10:00:00Z")
        self.merged("003-c", pr=9, step=None, book=NO_DEVLOG)
        self.merged("004-d", pr=9, step=None, book=NO_DEVLOG)
        out = self.done("--yes")
        self.assertEqual([line.split("\t")[1] for line in out.splitlines()[:-1]], ["002-b", "003-c"])
        self.assertIn("done 2026-02-03 (#8)", self.pushed(P))
        self.assertEqual(self.pushed("CHANGELOG.md").count("[#9]"), 1)

    def test_a_taken_name_gives_the_next_number(self):
        self.merged()
        self.git("push", "-q", "origin", f"main:refs/heads/{self.branch()}")
        self.git("branch", f"{self.branch()}-2")
        self.done("--yes")
        self.assertEqual(self.creates()[0][5], f"{self.branch()}-3")
        self.assertIn("(#7)", self.pushed(P, f"{self.branch()}-3"))

    def test_a_clean_leftover_worktree_is_replaced_and_its_branch_kept(self):
        self.merged()
        self.make_worktree("close-out", "chore/close-out-2026-01-01")
        self.done("--yes")
        self.assertEqual(self.git("branch", "--show-current", cwd=self.repo / ".worktrees" / "close-out"), self.branch())
        self.git("rev-parse", "--verify", "refs/heads/chore/close-out-2026-01-01")

    def test_a_leftover_worktree_whose_folder_is_gone_is_pruned(self):
        self.merged()
        shutil.rmtree(self.make_worktree("close-out", "chore/close-out-2026-01-01"))
        self.done("--yes")

    def test_a_leftover_that_is_not_clean_is_a_refusal(self):
        self.merged()
        path = self.make_worktree("close-out", "chore/close-out-2026-01-01")
        (path / "note.txt").write_text("mine\n")
        self.assert_refused(["--yes"], ".worktrees/close-out has uncommitted changes")
        self.assertEqual((path / "note.txt").read_text(), "mine\n")
        (path / "note.txt").unlink()
        (path / P).write_text("changed\n")
        self.assert_refused(["--yes"], ".worktrees/close-out has uncommitted changes")
        self.assertEqual((path / P).read_text(), "changed\n")

    def test_a_leftover_that_is_no_worktree_is_a_refusal(self):
        self.merged()
        path = self.repo / ".worktrees" / "close-out"
        path.mkdir(parents=True)
        self.assert_refused(["--yes"], "isn't a worktree of this repo")
        path.rmdir()
        path.symlink_to(self.make_worktree("another", "feat/another"))
        self.assert_refused(["--yes"], "isn't a worktree of this repo")
        self.assertTrue(path.is_symlink())

    def test_an_open_close_out_is_a_refusal(self):
        self.merged()
        self.open_pr(20, "chore/close-out-2026-01-01")
        self.assert_refused(["--yes"], "#20", "still open")
        self.assertIn("record\t001-a", self.done())  # the list doesn't care

    def test_an_open_pull_request_on_the_same_file_is_a_refusal(self):
        self.merged()
        for name, file in (("changed", {"filename": D, "previous_filename": None}),
                           ("renamed", {"filename": "docs/abc/OLD.md", "previous_filename": P})):
            with self.subTest(name):
                self.fixtures["pr_list"] = []
                self.open_pr(20, "docs/plan-abc", [{"filename": "a.md", "previous_filename": None}, file])
                self.assert_refused(["--yes"], "#20", D if name == "changed" else P)

    def test_a_job_branch_and_other_files_are_no_refusal(self):
        self.merged()
        self.open_pr(20, "feat/issue-3-x", [{"filename": P}])
        self.open_pr(21, "docs/plan-abc", [{"filename": "a.md"}])
        self.done("--yes")

    def test_a_pull_request_after_a_jobs_own_is_checked(self):
        self.merged()
        self.open_pr(20, "feat/issue-3-x")
        self.open_pr(21, "docs/plan-abc", [{"filename": P}])
        self.assert_refused(["--yes"], "#21", P)

    def test_a_branch_that_only_looks_like_a_jobs_is_checked(self):
        self.merged()
        for branch in ("other/issue-3-x", "feat/issue-x", "my/feat/issue-3-x"):
            with self.subTest(branch=branch):
                self.fixtures["pr_list"] = []
                self.open_pr(20, branch, [{"filename": P}])
                self.assert_refused(["--yes"], "#20", P)

    def test_an_answer_that_cannot_be_read_is_a_refusal(self):
        self.merged()
        for prs in ({"a": 1}, None, [5], [{"number": 20}], [{"headRefName": "a"}], [{"number": "20", "headRefName": "a"}],
                    [{"number": True, "headRefName": "a"}], [{"number": 20, "headRefName": None}], [{"number": 20, "headRefName": ""}]):
            with self.subTest(prs=prs):
                self.fixtures["pr_list"] = prs
                self.save_fixtures()
                self.assert_refused(["--yes"], "can't read the open pull requests")
        for files in ([5], [{}], [{"filename": None}], [{"filename": ["a"]}], [{"filename": 5}],
                      [{"filename": "a", "previous_filename": 5}]):
            with self.subTest(files=files):
                self.fixtures["pr_list"] = []
                self.open_pr(20, "docs/x", files)
                self.assert_refused(["--yes"], "can't read the files of the open pull request #20")

    def test_a_failed_answer_is_a_refusal(self):
        self.merged()
        self.open_pr(20, "docs/x")
        for call in (["pr", "list"], ["api", "--paginate"]):
            with self.subTest(call=call):
                self.fixtures["fail"] = [call]
                self.save_fixtures()
                self.assert_refused(["--yes"], "can't read", "HTTP 401")

    def test_more_than_the_default_page_of_pull_requests_is_asked_for(self):
        self.merged()
        self.done("--yes")
        call = next(c for c in self.gh_calls() if c[:2] == ["pr", "list"])
        self.assertGreater(int(call[call.index("--limit") + 1]), 200)

    def test_a_failed_fetch_is_a_refusal(self):
        self.merged()
        self.git("remote", "set-url", "origin", str(self.tmp / "gone.git"))
        res = self.close_out("--yes")
        self.assertEqual(res.returncode, 1)
        self.assertIn("fetch", res.stderr)
        self.assertEqual(self.creates(), [])


class FailureTest(CloseOutEnv):
    def setUp(self):
        super().setUp()
        self.merged()

    def in_python(self, code=""):
        """Run code at the start of the command's own Python process, which takes an interrupt even when the tests run
        in the background, where a shell makes every child ignore it."""
        folder = self.tmp / "site"
        folder.mkdir()
        (folder / "sitecustomize.py").write_text(
            f"import signal\nsignal.signal(signal.SIGINT, signal.default_int_handler)\n{code}")
        self.env["PYTHONPATH"] = str(folder)

    def commit_hook(self, text):
        path = self.repo / ".git" / "hooks" / "pre-commit"
        path.parent.mkdir(exist_ok=True)
        path.write_text(f"#!/bin/sh\n{text}\n")
        path.chmod(0o755)

    def hook(self, name, text):
        path = self.origin / "hooks" / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(f"#!/bin/sh\n{text}\n")
        path.chmod(0o755)

    def assert_undone(self, res, before):
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertNotIn("Traceback", res.stderr)
        self.assertIn("the close-out was undone", res.stderr)
        self.assertNotIn("record\t", res.stdout)
        self.assertEqual(self.state()[:4], before[:4])
        self.assertFalse(os.path.lexists(self.repo / ".worktrees" / "close-out"))

    def test_a_failed_push_is_undone(self):
        self.hook("pre-receive", "echo no thanks >&2; exit 1")
        before = self.state()
        res = self.close_out("--yes")
        self.assert_undone(res, before)
        self.assertIn("no thanks", res.stderr)
        self.assertNotIn("on origin", res.stderr)
        self.assertEqual(self.state(), before)

    def test_a_failed_pr_create_is_undone_and_names_the_branch_on_origin(self):
        self.fixtures["fail"] = [["pr", "create"]]
        self.save_fixtures()
        before = self.state()
        res = self.close_out("--yes")
        self.assert_undone(res, before)
        self.assertIn("HTTP 401", res.stderr)
        self.assertIn(f"The branch {self.branch()} is on origin", res.stderr)
        self.assertIn(self.branch(), self.git("ls-remote", "origin"))

    def test_an_origin_that_cannot_be_asked_may_have_the_branch(self):
        self.hook("pre-receive", 'mv "$PWD" "$PWD.gone"; exit 1')
        before = self.state()
        res = self.close_out("--yes")
        (self.tmp / "origin.git.gone").rename(self.origin)
        self.assert_undone(res, before)
        self.assertIn(f"The branch {self.branch()} may be on origin", res.stderr)

    def test_a_failed_commit_is_undone(self):
        self.commit_hook("echo hook says no >&2\nexit 1")
        before = self.state()
        res = self.close_out("--yes")
        self.assert_undone(res, before)
        self.assertIn("hook says no", res.stderr)
        self.assertEqual(self.state(), before)

    def test_a_failure_before_the_push_says_nothing_about_origin(self):
        self.commit_hook(f"mv {shlex.quote(str(self.origin))} {shlex.quote(str(self.origin))}.gone\nexit 1")
        before = self.state()
        res = self.close_out("--yes")
        (self.tmp / "origin.git.gone").rename(self.origin)
        self.assert_undone(res, before)
        self.assertNotIn("on origin", res.stderr)

    def test_an_interrupt_while_the_worktree_is_made_is_undone(self):
        pid = self.tmp / "pid"
        # the fake gh is a Python process too, and only the first one is the command
        self.in_python(f"import os\nif not os.path.exists({str(pid)!r}):\n    open({str(pid)!r}, 'w').write(str(os.getpid()))\n")
        self.git("config", "filter.stop.smudge", f"kill -INT $(cat {shlex.quote(str(pid))}); sleep 1; exit 1")
        self.git("config", "filter.stop.required", "true")
        (self.repo / ".git" / "info").mkdir(exist_ok=True)
        (self.repo / ".git" / "info" / "attributes").write_text("CHANGELOG.md filter=stop\n")
        before = self.git("worktree", "list"), self.git("for-each-ref", "refs/heads")
        res = self.close_out("--yes")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("the close-out was undone: KeyboardInterrupt", res.stderr)
        self.assertEqual((self.git("worktree", "list"), self.git("for-each-ref", "refs/heads")), before)
        self.assertEqual(self.creates(), [])

    def test_an_interrupt_between_two_writes_of_here_puts_the_files_back(self):
        self.on_branch()
        self.in_python(f"""import sys
fired = []
def hook(event, args):
    if event == "open" and str(args[0]).endswith({D!r}) and "w" in (args[1] or "") and not fired:
        fired.append(1)
        raise KeyboardInterrupt
sys.addaudithook(hook)
""")
        res = self.assert_refused(["--here"], "the close-out was undone: KeyboardInterrupt")
        self.assertEqual((self.read(P), self.read(D), self.read("CHANGELOG.md")), (PLAN, DEVLOG, CHANGELOG))
        self.assertEqual(res.stdout, "")

    def test_an_interrupted_run_is_undone(self):
        self.in_python()
        gh = self.tmp / "fakebin" / "gh"
        gh.unlink()
        gh.write_text('#!/bin/sh\nif [ "$1 $2" = "pr create" ]; then kill -INT $PPID; sleep 5; fi\n'
                      f'exec {shlex.quote(str(shared_gh()))} "$@"\n')
        gh.chmod(0o755)
        before = self.state()
        res = self.close_out("--yes")
        self.assert_undone(res, before)
        self.assertIn(f"The branch {self.branch()} is on origin", res.stderr)


class ScanTest(CloseOutEnv):
    """A match refuses both writing forms, names the check and the job, and leaves nothing written."""

    def assert_both_refuse(self, *words):
        self.assert_refused(["--yes"], *words)
        self.on_branch()
        self.assert_refused(["--here"], *words)

    def leaking(self, text):
        self.merged("002-b", pr=8, step=2)
        self.merged(book=BOOK.replace("Checked.", text))

    def test_a_copy_of_the_brain(self):
        self.set_brain("~/mybrain")
        self.leaking(self.secret)
        self.assert_both_refuse("001-a", "copies the brain", "notes/idea.md")

    def test_a_gitleaks_match(self):
        self.set_scanners(gitleaks=1)
        self.merged()
        self.assert_both_refuse("001-a", "gitleaks refused")

    def test_a_private_value(self):
        self.set_private_value("secret-repo")
        self.leaking("See secret-repo.")
        self.assert_both_refuse("001-a", "the private-values check refused")

    def test_a_private_value_in_a_changelog_item(self):
        self.set_private_value("secret-repo")
        self.merged(book=BOOK.replace("on two lines", "on secret-repo"))
        self.assert_both_refuse("001-a", "the private-values check refused")

    def test_a_private_value_in_the_link_of_a_changelog_item(self):
        self.set_private_value("secret-host")
        self.merged(pr_url="https://secret-host.invalid/pull/7")
        self.assert_both_refuse("001-a", "the private-values check refused")

    def test_a_private_value_in_the_step_cell(self):
        self.set_private_value("second")
        self.merged("002-b", pr=8, step=2)
        self.assert_both_refuse("002-b", "the private-values check refused")

    def test_a_private_value_in_the_title_or_the_body_of_the_pull_request(self):
        self.merged()
        for value, where in (("chore", "PR title"), ("001-a", "PR body")):
            with self.subTest(where):
                self.set_private_value(value)
                self.assert_refused(["--yes"], f"refused the close-out's {where}")


class HereTest(CloseOutEnv):
    def test_here_writes_into_the_checkout_and_commits_nothing(self):
        self.merged()
        self.on_branch()
        head, refs = self.git("rev-parse", "HEAD"), self.git("ls-remote", "origin")
        self.assertEqual(self.done("--here"), "record\t001-a\tABC-1\t#7\n")
        self.assertIn("done 2026-02-03 (#7)", self.read(P))
        self.assertIn("## 2026-02-03: ABC-1", self.read(D))
        self.assertIn(LINK, self.read("CHANGELOG.md"))
        self.assertEqual((self.git("rev-parse", "HEAD"), self.git("ls-remote", "origin")), (head, refs))
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "")
        self.assertEqual(self.git("diff", "--name-only").split(), ["CHANGELOG.md", D, P])
        self.assertEqual(self.creates(), [])
        self.assertEqual(len(self.git("worktree", "list").splitlines()), 1)

    def test_here_writes_into_a_linked_worktree_from_a_subfolder_and_reads_it_there(self):
        self.merged()
        self.merged("002-b", pr=8, step=2)
        worktree = self.make_worktree("plans", "docs/plans")
        self.commit(worktree, {P: PLAN.replace("| todo |", "| done |", 1)})
        self.assertEqual(self.done("--here", cwd=worktree / "docs"), "record\t002-b\tABC-2\t#8\n")
        self.assertIn("done 2026-02-03 (#8)", self.read(P, worktree))
        self.assertEqual(self.read(P), PLAN)

    def test_the_planning_skills_linked_worktree_command_records_the_job_in_that_worktree(self):
        self.merged()
        before = self.state()
        for skill in ("plan-epic", "add-step"):
            with self.subTest(skill):
                text = (SOURCE / ".claude" / "skills" / skill / "SKILL.md").read_text()
                [command] = re.findall(r"(?m)^ *```bash\n *(.*--git-common-dir.*)\n *```$", text)
                worktree = self.make_worktree(skill, f"docs/{skill}")
                head = self.git("rev-parse", "HEAD", cwd=worktree)
                own = self.run_cmd(["factory/bin/job", "close-out", "--here"], cwd=worktree)
                self.assertEqual((own.returncode, own.stdout), (0, NOTHING), own.stderr)
                self.assertEqual(self.git("status", "--porcelain", cwd=worktree), "")

                res = self.run_cmd(["sh", "-c", command], cwd=worktree)
                self.assertEqual((res.returncode, res.stdout), (0, "record\t001-a\tABC-1\t#7\n"), res.stderr)
                self.assertIn("done 2026-02-03 (#7)", self.read(P, worktree))
                self.assertIn("## 2026-02-03: ABC-1", self.read(D, worktree))
                self.assertIn(LINK, self.read("CHANGELOG.md", worktree))
                self.assertEqual(self.git("rev-parse", "HEAD", cwd=worktree), head)
                self.assertEqual(self.git("diff", "--cached", "--name-only", cwd=worktree), "")
                self.assertEqual(self.state()[:2], before[:2])
                self.assertEqual((self.read(P), self.read(D), self.read("CHANGELOG.md")), (PLAN, DEVLOG, CHANGELOG))

    def test_uncommitted_changes_in_the_linked_worktree_are_a_refusal(self):
        self.merged()
        worktree = self.make_worktree("plans", "docs/plans")
        mine = CHANGELOG + "\n- Mine.\n"
        (worktree / "CHANGELOG.md").write_text(mine)
        self.assert_refused(["--here"], "uncommitted changes", "CHANGELOG.md", cwd=worktree)
        self.assertEqual((self.read("CHANGELOG.md", worktree), self.read(P, worktree)), (mine, PLAN))

    def test_uncommitted_changes_in_the_main_checkout_do_not_stop_a_linked_worktree(self):
        self.merged()
        worktree = self.make_worktree("plans", "docs/plans")
        mine = CHANGELOG + "\n- Mine.\n"
        (self.repo / "CHANGELOG.md").write_text(mine)
        self.assertEqual(self.done("--here", cwd=worktree), "record\t001-a\tABC-1\t#7\n")
        self.assertIn("done 2026-02-03 (#7)", self.read(P, worktree))
        self.assertIn(LINK, self.read("CHANGELOG.md", worktree))
        self.assertEqual((self.read("CHANGELOG.md"), self.read(P)), (mine, PLAN))

    def test_here_writes_on_a_detached_head(self):
        self.merged()
        self.git("switch", "-q", "--detach")
        self.assertIn("record\t001-a", self.done("--here"))

    def test_here_with_nothing_to_record(self):
        self.on_branch()
        self.assertEqual(self.done("--here"), NOTHING)

    def test_the_base_branch_is_a_refusal(self):
        self.merged()
        self.assert_refused(["--here"], "main")

    def test_an_open_close_out_is_a_refusal(self):
        self.merged()
        self.on_branch()
        self.open_pr(20, "chore/close-out-2026-01-01")
        self.assert_refused(["--here"], "#20", "still open")

    def test_another_open_pull_request_on_the_same_file_is_not(self):
        self.merged()
        self.on_branch()
        self.open_pr(20, "docs/x", [{"filename": P}])
        self.done("--here")

    def test_uncommitted_changes_in_a_file_it_would_write_are_a_refusal(self):
        self.merged()
        self.on_branch()
        for name, stage in ((D, False), ("CHANGELOG.md", True)):
            with self.subTest(name):
                (self.repo / name).write_text(self.read(name) + "\n- Mine.\n")
                if stage:
                    self.git("add", name)
                self.assert_refused(["--here"], "uncommitted changes", name)
                self.git("reset", "-q", "--hard")

    def test_a_file_git_ignores_is_a_refusal(self):
        self.merged()
        self.on_branch()
        self.git("rm", "-q", "--cached", D)
        self.git("commit", "-q", "-m", "untrack")
        (self.repo / ".git" / "info" / "exclude").write_text(f"{D}\n")
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assert_refused(["--here"], "uncommitted changes", D)
        self.assertEqual(self.read(D), DEVLOG)

    def test_uncommitted_changes_elsewhere_are_not(self):
        self.merged()
        self.on_branch()
        (self.repo / "other.txt").write_text("mine\n")
        self.done("--here")

    def test_a_folder_of_no_checkout_or_of_another_repo_is_a_refusal(self):
        self.merged()
        other = self.tmp / "other"
        self.git("clone", "-q", str(self.origin), str(other))
        self.git("switch", "-q", "-c", "plans", cwd=other)
        for cwd in (self.tmp, other):
            with self.subTest(cwd=cwd.name):
                before = self.state()
                res = self.close_out("--here", cwd=cwd)
                self.assertEqual(res.returncode, 1, res.stdout)
                self.assertIn("isn't in a checkout of this repo", res.stderr)
                self.assertEqual(self.state(), before)
        self.assertEqual(self.git("status", "--porcelain", cwd=other), "")

    def test_the_worktree_of_a_job_moved_to_merged_is_gone(self):
        worktree = self.make_worktree("001-a", "feat/issue-7-x")
        self.merged(stage="needs-human", worktree=str(worktree))
        res = self.close_out("--here", cwd=worktree)
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("is gone", res.stderr)
        self.assertNotIn("Traceback", res.stderr)

    def test_a_current_folder_that_is_gone_is_a_refusal(self):
        self.merged()
        gone = self.tmp / "gone"
        gone.mkdir()
        before = self.state()
        job = shlex.join([sys.executable, str(self.repo / "factory" / "bin" / "job"), "close-out", "--here"])
        res = self.run_cmd(["sh", "-c", f"rmdir ../gone && {job}"], cwd=gone)
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertEqual(res.stderr, "job: the current folder is gone: change to a checkout of this repo, then try again\n")
        self.assertEqual(self.state(), before)

    def test_a_write_that_fails_part_way_puts_the_files_back(self):
        self.merged()
        self.on_branch()
        (self.repo / D).chmod(0o444)
        self.assert_refused(["--here"], "the close-out was undone")
        self.assertEqual(self.read(P), PLAN)


class WarnTest(CloseOutEnv):
    """Job 001-a has a problem in its own plan's folder, and 002-b is recorded all the same."""

    ONE, ONE_LOG = "docs/one/PLAN.md", "docs/one/DEVLOG.md"

    def setUp(self):
        super().setUp()
        self.publish({self.ONE: PLAN, self.ONE_LOG: DEVLOG})
        self.on_branch()
        self.merged("002-b", pr=8, step=2)

    def one(self, first=None, **fields):
        self.merged(first=first or marker(1, self.ONE), **fields)

    def assert_warns(self, reason):
        out = self.done("--here").splitlines()
        self.assertEqual(len(out), 2, out)
        self.assertTrue(out[0].startswith("warn\t001-a\t"), out)
        self.assertIn(reason, out[0])
        self.assertNotIn(str(self.tmp), out[0])
        self.assertEqual(out[1], "record\t002-b\tABC-2\t#8")
        changed = self.git("diff", "--name-only").split()
        self.assertEqual(changed, ["CHANGELOG.md", D, P])
        self.assertNotIn("#7", self.git("diff"))
        self.git("reset", "-q", "--hard")

    def test_job_files(self):
        issue, book = self.job_dir("001-a") / "issue.md", self.job_dir("001-a") / "bookkeeping.md"

        def link_book():
            book.rename(self.tmp / "book.md")
            book.symlink_to(self.tmp / "book.md")

        for name, reason, change in (
            ("a refused file", "bookkeeping.md needs exactly two", lambda: book.write_text("## Devlog\n")),
            ("Devlog None.", "Devlog of bookkeeping.md is None.", lambda: book.write_text(NO_DEVLOG)),
            ("no file", "has no bookkeeping.md", book.unlink),
            ("a linked file", "has no bookkeeping.md", link_book),
            ("no issue.md", "issue.md is missing", issue.unlink),
            ("issue.md in other bytes", "issue.md is missing or can't be read", lambda: issue.write_bytes(b"## Body\n\n> \xff\n")),
            ("issue.md with no body", "issue.md is missing or can't be read", lambda: issue.write_text("# Issue\n")),
        ):
            with self.subTest(name):
                shutil.rmtree(self.job_dir("001-a"), ignore_errors=True)
                self.one()
                change()
                self.assert_warns(reason)

    def test_a_file_that_cannot_be_opened(self):
        for path, reason in ((self.job_dir("001-a") / "issue.md", "issue.md is missing or can't be read"),
                             (self.repo / self.ONE, f"{self.ONE} is missing")):
            with self.subTest(reason):
                self.one()
                path.chmod(0)
                out = self.done("--here").splitlines()
                path.chmod(0o644)
                self.assertEqual(len(out), 2, out)
                self.assertTrue(out[0].startswith("warn\t001-a\t"), out)
                self.assertIn(reason, out[0])
                self.assertEqual(out[1], "record\t002-b\tABC-2\t#8")
                self.assertEqual(self.git("diff", "--name-only").split(), ["CHANGELOG.md", D, P])
                self.git("reset", "-q", "--hard")

    def test_a_marker_of_another_form(self):
        for first in (marker(1, "docs/../PLAN.md"), marker(1, "docs/./PLAN.md"), marker(1, "docs/a/b/PLAN.md"),
                      marker(1, "PLAN.md"), marker(1, "docs/one/OTHER.md"), marker(1, "docs/o ne/PLAN.md"),
                      marker("1A", self.ONE), marker("a", self.ONE), marker("", self.ONE), marker(1, self.ONE) + " x",
                      "<!-- epic:"):
            with self.subTest(first):
                self.one(first=first)
                self.assert_warns("the epic marker")

    def test_the_plan_and_the_devlog(self):
        row = next(line for line in PLAN.splitlines() if line.startswith("| ABC | 1 |"))
        for name, reason, files in (
            ("no plan", f"{self.ONE} is missing", {self.ONE: None}),
            ("no row", "has no row for step 1", {self.ONE: PLAN.replace(row + "\n", "")}),
            ("two rows", "has 2 rows for step 1", {self.ONE: PLAN.replace(row, f"{row}\n{row}")}),
            ("a cell too many", "has 6 cells, the header 5", {self.ONE: PLAN.replace(row, row + " x |")}),
            ("a cell too few", "has 4 cells, the header 5", {self.ONE: PLAN.replace(row, "| ABC | 1 | Step | todo |")}),
            ("no Status column", "no Steps table", {self.ONE: PLAN.replace("Tasks | Status", "Tasks | State")}),
            ("a plan in other bytes", f"{self.ONE} isn't UTF-8", {self.ONE: PLAN.encode() + b"\xff\n"}),
            ("a plan with a NUL", f"{self.ONE} isn't UTF-8", {self.ONE: PLAN + "\0\n"}),
            ("no devlog", f"{self.ONE_LOG} is missing", {self.ONE_LOG: None}),
            ("a devlog in other bytes", f"{self.ONE_LOG} isn't UTF-8", {self.ONE_LOG: b"\xff\n"}),
        ):
            with self.subTest(name):
                self.one()
                start = self.git("rev-parse", "HEAD")
                self.publish(files)
                self.assert_warns(reason)
                self.assertIn("record\t002-b", self.done())  # the same from the base commit
                self.assertIn(reason, self.done())
                self.git("reset", "-q", "--hard", start)
                self.git("push", "-q", "--force", "origin", "HEAD:main")

    def test_a_linked_file_or_folder_counts_as_missing_and_is_not_written(self):
        outside = self.tmp / "outside"
        outside.mkdir()
        (outside / "PLAN.md").write_text(PLAN)
        (outside / "DEVLOG.md").write_text(DEVLOG)
        folder = self.repo / "docs" / "one"
        for name, reason in (("PLAN.md", f"{self.ONE} is missing"), ("DEVLOG.md", f"{self.ONE_LOG} is missing"),
                             (None, f"{self.ONE} is missing")):
            with self.subTest(name):
                self.one()
                start = self.git("rev-parse", "HEAD")
                if name:
                    (folder / name).unlink()
                    (folder / name).symlink_to(outside / name)
                else:
                    shutil.rmtree(folder)
                    folder.symlink_to(outside)
                self.git("add", "-A")
                self.git("commit", "-q", "-m", "link")
                self.git("push", "-q", "origin", "HEAD:main")
                self.assert_warns(reason)
                self.assertIn(reason, self.done())
                self.assertEqual(((outside / "PLAN.md").read_text(), (outside / "DEVLOG.md").read_text()), (PLAN, DEVLOG))
                self.git("reset", "-q", "--hard", start)
                self.git("push", "-q", "--force", "origin", "HEAD:main")

    def test_the_pull_request(self):
        good = "https://example.invalid/pull/7"
        for name, fields in (("no pr", {"pr": None}), ("pr 0", {"pr": 0}), ("a negative pr", {"pr": -7})):
            with self.subTest(name):
                self.one()
                self.write_job("001-a", **{"stage": "merged", "pr_url": good, **fields})
                self.assert_warns("has no pull request")
        for url in (None, 7, "http://example.invalid/pull/7", "https://example.invalid/pull/77",
                    "https://example.invalid/pull/7/files", "https://exa mple.invalid/pull/7",
                    "https://example.invalid/(x/pull/7", good + "\n", "https://exa\ud800mple.invalid/pull/7"):
            with self.subTest(url=url):
                self.one(pr_url=url)
                self.assert_warns("pr_url in job.json")

    def test_the_merge_time(self):
        for at in (None, 5, "soon", "2026-02-03", "2026-02-03T10:00:00", ["2026-02-03T10:00:00Z"],
                   "0001-01-01T00:00:00+02:00"):
            with self.subTest(at=at):
                self.one(at=at)
                self.assert_warns("gh gave no merge time for #7")
        self.fixtures["prs"]["7"] = {"state": "MERGED"}
        self.save_fixtures()
        self.assert_warns("gh gave no merge time for #7")
        self.fixtures["fail"] = [["pr", "view", "7"]]
        self.save_fixtures()
        self.assert_warns("HTTP 401")

    def test_an_old_job_with_no_file_whose_plan_is_gone_is_silent(self):
        for first in (marker(1, "docs/gone/PLAN.md"), marker(9, self.ONE), "<!-- epic:other -->"):
            with self.subTest(first):
                self.one(first=first, book=None)
                self.assertEqual(self.done(), "record\t002-b\tABC-2\t#8\n")


class WriteTest(CloseOutEnv):
    """What the files hold after a run, written with --here."""

    def setUp(self):
        super().setUp()
        self.on_branch()

    def here(self, files=None):
        if files:
            self.publish(files)
        return self.done("--here")

    def test_only_the_status_cell_changes_in_a_plan_with_crlf(self):
        plan = PLAN.replace("\n", "\r\n").replace("| todo |\r\n", "|  todo   |\r\n", 1)
        self.merged(book=NO_CHANGELOG)
        self.here({P: plan})
        self.assertEqual(self.read(P), plan.replace("  todo   ", "  done 2026-02-03 (#7)   ", 1))

    def test_an_empty_status_cell(self):
        plan = PLAN.replace("| todo |", "||", 1)
        self.merged(book=NO_CHANGELOG)
        self.here({P: plan})
        self.assertEqual(self.read(P), plan.replace("||", "| done 2026-02-03 (#7) |", 1))

    def test_the_devlog_keeps_its_line_ends_and_gets_a_missing_newline(self):
        entry = "\n## 2026-02-03: ABC-1 The `a | b` step (#7)\n\n- Built.\n"
        self.merged(book=NO_CHANGELOG)
        for name, old, new in (("no newline", "# Devlog\n\n- Old.", f"# Devlog\n\n- Old.\n{entry}"),
                               ("crlf", "# Devlog\r\n\r\n- Old.", "# Devlog\r\n\r\n- Old.\r\n" + entry.replace("\n", "\r\n"))):
            with self.subTest(name):
                self.here({D: old})
                self.assertEqual(self.read(D), new)
                self.git("reset", "-q", "--hard")

    def test_a_devlog_that_names_the_pull_request_is_left_alone(self):
        self.merged()
        devlog = DEVLOG + "\n## 2026-02-03: by hand (#7)\n\n- Mine.\n"
        self.assertIn("record\t001-a", self.here({D: devlog}))
        self.assertEqual(self.read(D), devlog)
        self.assertIn("done 2026-02-03 (#7)", self.read(P))
        self.assertIn(LINK, self.read("CHANGELOG.md"))

    def test_a_pull_request_named_elsewhere_in_the_devlog_does_not_count(self):
        self.merged()
        for text in ("- See (#7)\n", "### Sub (#7)\n", "```\n## x (#7)\n```\n", "## x (#17)\n", "## x (#7) y\n"):
            with self.subTest(text):
                self.here({D: DEVLOG + text})
                self.assertIn("## 2026-02-03: ABC-1", self.read(D))
                self.git("reset", "-q", "--hard")

    def test_a_changelog_that_links_the_pull_request_is_left_alone(self):
        self.merged()
        self.merged("002-b", pr=9, step=None, book=NO_DEVLOG)
        changelog = CHANGELOG.replace("- First.", f"- First {LINK}, ([#9](https://example.invalid/pull/9)).")
        self.assertEqual(self.here({"CHANGELOG.md": changelog}), "record\t001-a\tABC-1\t#7\n")
        self.assertEqual(self.read("CHANGELOG.md"), changelog)
        self.assertIn("done 2026-02-03 (#7)", self.read(P))
        self.assertIn("## 2026-02-03: ABC-1", self.read(D))

    def test_a_link_to_another_number_does_not_count(self):
        self.merged(pr=1, book=BOOK)
        self.here({"CHANGELOG.md": CHANGELOG.replace("- First.", "- First ([#11](https://example.invalid/pull/11)).")})
        self.assertIn("([#1](https://example.invalid/pull/1))", self.read("CHANGELOG.md"))

    def test_a_job_with_no_marker_gets_changelog_items_only(self):
        self.merged(step=None)
        self.assertEqual(self.here(), "record\t001-a\tno step\t#7\n")
        self.assertEqual(self.git("diff", "--name-only"), "CHANGELOG.md")

    def test_a_job_with_no_marker_and_nothing_to_write_is_silent(self):
        self.merged(step=None, book=NO_CHANGELOG)
        self.merged("002-b", pr=8, step=None, book=None)
        self.assertEqual(self.here(), NOTHING)

    def test_no_changelog_to_write(self):
        self.merged()
        self.merged("002-b", pr=9, step=None, book=NO_DEVLOG)
        for name, content in (("missing", None), ("no heading", "# Changelog\n\n## 0.1.0\n"),
                              ("in a fence", "```\n## Unreleased\n```\n"),
                              ("in a comment", "<!--\n## Unreleased\n-->\n"), ("other bytes", b"## Unreleased\n\xff\n")):
            with self.subTest(name):
                start = self.git("rev-parse", "HEAD")
                self.publish({"CHANGELOG.md": content})
                out = self.done("--here").splitlines()
                self.assertEqual(len(out), 2, out)
                self.assertTrue(out[0].startswith("skip\t"), out)
                self.assertEqual(out[1], "record\t001-a\tABC-1\t#7")
                self.assertEqual(self.git("diff", "--name-only").split(), [D, P])
                self.git("reset", "-q", "--hard")
                self.assertEqual(self.done().splitlines(), out)
                self.git("reset", "-q", "--hard", start)
                self.git("push", "-q", "--force", "origin", "HEAD:main")

    def changelog_with(self, unreleased, sections, tail="\n## 0.1.0\n\n### Added\n- First.\n"):
        """The Unreleased part after a job adds one item to each of the sections."""
        book = "## Devlog\nNone.\n## Changelog\n" + "".join(f"### {s}\n- New {s}.\n" for s in sections)
        self.merged(step=None, book=book)
        self.here({"CHANGELOG.md": f"## Unreleased\n{unreleased}{tail}"})
        text = self.read("CHANGELOG.md")
        self.git("reset", "-q", "--hard")
        self.assertTrue(text.startswith("## Unreleased\n") and text.endswith(tail), text)
        return text.removeprefix("## Unreleased\n").removesuffix(tail)

    def test_a_missing_section_goes_in_its_place(self):
        def new(*sections):
            return [f"### {s}\n\n- New {s} {LINK}.\n" for s in sections]

        self.assertEqual(self.changelog_with("", ["Added"]), "\n### Added\n\n" + f"- New Added {LINK}.\n")
        self.assertEqual(self.changelog_with("\n### Added\n- a\n\n### Fixed\n- f\n", ["Fixed", "Changed", "Upgrading"]),
                         f"\n{new('Upgrading')[0]}\n### Added\n- a\n\n{new('Changed')[0]}\n### Fixed\n- New Fixed {LINK}.\n- f\n")
        self.assertEqual(self.changelog_with("\n### Added\n- a\n### Changed\n- c\n", ["Fixed", "Upgrading"]),
                         f"\n{new('Upgrading')[0]}\n### Added\n- a\n### Changed\n- c\n\n{new('Fixed')[0]}")
        self.assertEqual(self.changelog_with("\n### Upgrading\n- u\n### Fixed\n- f\n", ["Added"]),
                         f"\n### Upgrading\n- u\n\n{new('Added')[0]}\n### Fixed\n- f\n")

    def test_text_that_belongs_to_no_section_stays_at_the_end(self):
        item, new = f"- New Upgrading {LINK}.\n", f"\n### Fixed\n\n- New Fixed {LINK}.\n"
        for name, foot in (("a rule", "\n---\n"), ("a link reference", "\n[docs]: https://example.invalid/docs\n"),
                           ("both", "\n[docs]: https://example.invalid/docs\n\n* * *\n"), ("a paragraph", "\nThanks to all.\n")):
            with self.subTest(name):
                old = "\n### Upgrading\n- u\n  more\n\n  and more\n"
                self.assertEqual(self.changelog_with(old + foot, ["Upgrading"]), old + item + foot)
                if name != "a paragraph":
                    self.assertEqual(self.changelog_with("\n### Added\n- a\n" + foot, ["Fixed"]), "\n### Added\n- a\n" + new + foot)
                    self.assertEqual(self.changelog_with("\n### Fixed\n" + foot, ["Fixed"]), new + foot)
                    self.assertEqual(self.changelog_with(foot, ["Fixed"]), new + foot)

    def test_a_comment_with_no_item_outside_it_stays_whole(self):
        comment = "<!-- Like this:\n- An example.\n-->\n"
        for section in ("Upgrading", "Added", "Changed", "Fixed"):
            with self.subTest(section):
                old = f"\n### {section}\n{comment}"
                self.assertEqual(self.changelog_with(old, [section]), f"{old}\n- New {section} {LINK}.\n")
        old = "\n### Upgrading\n- u\n"
        self.assertEqual(self.changelog_with(f"{old}\n{comment}", ["Upgrading"]),
                         f"{old}- New Upgrading {LINK}.\n\n{comment}")

    def test_a_rule_right_under_a_comment_stays_last(self):
        for comment in ("<!--\n- An example.\n-->\n", "<!--\nAn example.\n-->\n", "<!--\nnote\n\n-->\n", "<!-- A note. -->\n",
                        "Thanks.\n<!--\nnote\n-->\n"):
            with self.subTest(comment):
                old = f"\n### Added\n- a\n\n{comment}"
                self.assertEqual(self.changelog_with(f"{old}---\n", ["Fixed"]),
                                 f"{old}\n### Fixed\n\n- New Fixed {LINK}.\n\n---\n")
                old = f"\n### Fixed\n\n{comment}"
                self.assertEqual(self.changelog_with(f"{old}---\n", ["Fixed"]), f"{old}\n- New Fixed {LINK}.\n\n---\n")

    def test_a_heading_underlined_right_under_a_comment_is_no_rule(self):
        for text in ("<!-- A note. -->\nSoon\n---\n", "<!--\nnote\n-->\nSoon\n---\n", "Soon <!-- a note -->\n---\n"):
            with self.subTest(text):
                old = f"\n### Added\n- a\n\n{text}"
                self.assertEqual(self.changelog_with(old, ["Fixed"]), f"{old}\n### Fixed\n\n- New Fixed {LINK}.\n")

    def test_a_section_goes_after_the_text_above_it(self):
        for old in ("\n### Added\n- a\n\nThanks to all.\n", "\nSoon\n---\n"):
            with self.subTest(old):
                self.assertEqual(self.changelog_with(old, ["Fixed"]), f"{old}\n### Fixed\n\n- New Fixed {LINK}.\n")

    def test_an_upgrading_item_goes_right_after_the_last_one(self):
        refs = "\n[a]: https://example.invalid/a\n[b]: https://example.invalid/b\n"
        for name, items, rest in (("two lines after it", "- f\n", refs), ("blank lines between items", "- a\n\n- b\n", ""),
                                  ("a tab-indented paragraph", "- a\n\n\tmore\n", ""), ("a star", "* f\n", "\nThanks.\n"),
                                  ("a plus", "+ f\n", "\nThanks.\n"), ("a lower heading under it", "- f\n", "#### Later\n")):
            with self.subTest(name):
                self.assertEqual(self.changelog_with(f"\n### Upgrading\n{items}{rest}", ["Upgrading"]),
                                 f"\n### Upgrading\n{items}- New Upgrading {LINK}.\n{rest}")

    def test_a_section_goes_above_a_rule_and_below_text(self):
        new = f"\n### Fixed\n\n- New Fixed {LINK}.\n"
        for above, rule in (("- a\n", "\n___\n"), ("- a\n", "---\n"), ("* a\n", "---\n"), ("+ a\n", "---\n"),
                            ("- a\nmore\n", "---\n"), ("- a\n  more\n", "---\n"), ("- a\n\n  more\n", "---\n"),
                            ("- a\n\nThanks.\n", "***\n"), ("- a\n\n[a]: https://example.invalid/a\n\nThanks.\n", "\n---\n"),
                            ("", "---\n")):
            with self.subTest(above=above, rule=rule):
                old = f"\n### Added\n{above}"
                gap = "" if rule.startswith("\n") else "\n"
                self.assertEqual(self.changelog_with(old + rule, ["Fixed"]), old + new + gap + rule)
        for text in ("[Docs](https://example.invalid/d) help.\n", "*Soon*\n---\n", "Soon\n  or later\n---\n"):
            with self.subTest(text=text):
                old = f"\n### Added\n- a\n\n{text}"
                self.assertEqual(self.changelog_with(old, ["Fixed"]), old + new)

    def test_an_item_that_goes_on_with_no_indent_is_kept_whole(self):
        old = "\n### Upgrading\n- u\nmore\n"
        self.assertEqual(self.changelog_with(old + "---\n", ["Upgrading"]), old + f"- New Upgrading {LINK}.\n---\n")

    def test_an_empty_section_takes_the_item(self):
        self.assertEqual(self.changelog_with("\n### Added\n\n### Fixed\n- f\n", ["Added"]),
                         f"\n### Added\n\n- New Added {LINK}.\n\n### Fixed\n- f\n")

    def test_a_heading_in_a_fence_ends_no_section(self):
        old = "\n### Upgrading\n- a\n  ```\n  x\n## y\n### z\n  ```\n"
        self.assertEqual(self.changelog_with(old, ["Upgrading"]), old + f"- New Upgrading {LINK}.\n")

    def test_a_changelog_that_ends_after_unreleased(self):
        self.assertEqual(self.changelog_with("\n### Upgrading\n- u", ["Upgrading", "Fixed"], tail=""),
                         f"\n### Upgrading\n- u\n- New Upgrading {LINK}.\n\n### Fixed\n\n- New Fixed {LINK}.\n")
        self.assertEqual(self.changelog_with("\n### Added\n- a", ["Added"], tail=""),
                         f"\n### Added\n- New Added {LINK}.\n- a\n")

    def test_the_changelog_keeps_its_crlf(self):
        self.merged(step=None)
        self.here({"CHANGELOG.md": CHANGELOG.replace("\n", "\r\n")})
        self.assertEqual(self.read("CHANGELOG.md"), CHANGELOG.replace(
            "- Old thing", f"- A thing\n  on two lines {LINK}.\n- Old thing").replace("\n", "\r\n"))

    def assert_written(self, item, expected):
        """A job's Fixed item is written as expected, above the old one, and nothing else in the changelog changes."""
        old = self.read("CHANGELOG.md")
        self.merged(step=None, book=f"## Devlog\nNone.\n## Changelog\n### Fixed\n{item}\n")
        self.here()
        end = "\r\n" if "\r\n" in old else "\n"
        new = f"{expected}\n".replace("\n", end)
        self.assertEqual(self.read("CHANGELOG.md"), old.replace("- Old fix", f"{new}- Old fix"))
        self.git("reset", "-q", "--hard")

    def text_for(self, length, start="- "):
        """An item's text whose last line has this many characters once the link and its period follow it."""
        return start + "é" * (length - len(f"{start} {LINK}.".split("\n")[-1]))

    def assert_split_after_120(self):
        for start in ("- ", "- A thing\n  ", f"- {'x' * 130}\n  "):
            with self.subTest(start=start):
                fits, too_long = self.text_for(120, start), self.text_for(121, start)
                self.assert_written(f"{fits}.", f"{fits} {LINK}.")
                self.assert_written(f"{too_long}.", f"{too_long}\n  {LINK}.")

    def test_the_link_goes_before_one_final_period(self):
        for item, expected in (("- A fix.", "- A fix"), ("- Wait...", "- Wait.."), ("- Works!", "- Works!"),
                               ("- No end", "- No end"), ("- A fix.  ", "- A fix")):
            with self.subTest(item):
                self.assert_written(item, f"{expected} {LINK}.")

    def test_a_last_line_over_120_characters_puts_the_link_on_the_next(self):
        self.assert_split_after_120()

    def test_a_last_line_over_120_characters_in_crlf(self):
        self.publish({"CHANGELOG.md": CHANGELOG.replace("\n", "\r\n")})
        self.assert_split_after_120()

    def test_an_item_over_120_characters_is_not_rewrapped(self):
        text = "- " + "word " * 30 + "end"
        self.assert_written(f"{text}.", f"{text}\n  {LINK}.")
        self.assert_written(f"{text} .", f"{text}\n  {LINK}.")

    def test_a_jobs_items_go_first_and_in_upgrading_last(self):
        sections = ("Upgrading", "Added", "Changed", "Fixed")
        old = {s: f"- Old {s} 1.\n- Old {s} 2.\n" for s in sections}
        new = {s: f"- New {s} 1 {LINK}.\n- New {s} 2 {LINK}.\n" for s in sections}
        self.merged(step=None, book="## Devlog\nNone.\n## Changelog\n" + "".join(
            f"### {s}\n- New {s} 1.\n- New {s} 2.\n" for s in sections))
        self.here({"CHANGELOG.md": "## Unreleased\n" + "".join(f"\n### {s}\n{old[s]}" for s in sections)})
        self.assertEqual(self.read("CHANGELOG.md"), "## Unreleased\n" + "".join(
            f"\n### {s}\n" + (old[s] + new[s] if s == "Upgrading" else new[s] + old[s]) for s in sections))

    def test_the_newest_merge_is_on_top_and_in_upgrading_last(self):
        sections = ("Upgrading", "Added", "Changed", "Fixed")
        book = "## Devlog\nNone.\n## Changelog\n" + "".join(f"### {s}\n- {{0}} {s}.\n" for s in sections)
        self.merged("001-a", pr=7, step=None, book=book.format("Newer"), at="2026-02-04T10:00:00Z")
        self.merged("002-b", pr=8, step=None, book=book.format("Older"), at="2026-02-03T10:00:00Z")
        older_link = LINK.replace("7", "8")
        for name, gap, old in (("old items", "", "- Old.\n"), ("sections the run makes", "\n", "")):
            with self.subTest(name):
                self.here({"CHANGELOG.md": "## Unreleased\n" + "".join(f"\n### {s}\n{old}" for s in sections if old)})
                expected = "## Unreleased\n"
                for s in sections:
                    newer, older = f"- Newer {s} {LINK}.\n", f"- Older {s} {older_link}.\n"
                    expected += f"\n### {s}\n{gap}" + (old + older + newer if s == "Upgrading" else newer + older + old)
                self.assertEqual(self.read("CHANGELOG.md"), expected)
                self.git("reset", "-q", "--hard")

    def test_text_above_the_first_item_stays_above_the_new_one(self):
        for above in ("\n", "Some text.\n\n", "Some text:\n", "- - -\n", "* * *\n\n", "```\n- in a fence\n```\n\n",
                      "<!-- Like this:\n- An example.\n\n- Another.\n-->\n\n", "   <!--\n- An example. -->\n", "<!-- A note. -->\n",
                      "<!-- Newest first. --> See the docs.\n",
                      "```\n<!--\n```\n\n",
                      "<!--\n### Added\n### Changed\n### Fixed\n## 0.0.1\n-->\n"):
            for section in ("Added", "Changed", "Fixed"):
                with self.subTest(above=above, section=section):
                    self.assertEqual(self.changelog_with(f"\n### {section}\n{above}- a\n- b\n", [section]),
                                     f"\n### {section}\n{above}- New {section} {LINK}.\n- a\n- b\n")


class BookkeepingShapeTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "bookkeeping.md"

    def read(self, content):
        self.path.write_bytes(content if isinstance(content, bytes) else content.encode())
        return read_bookkeeping(self.path)

    def test_accepted_shapes(self):
        fence = "- a\n  ```\n  ## x\n\n  ### y\n  ```\n  end"
        for name, text, expected in (
            ("both None.", "## Devlog\nNone.\n## Changelog\nNone.\n", ([], {})),
            ("no last newline", "## Devlog\nNone.\n## Changelog\nNone.", ([], {})),
            ("the usual file", BOOK, (["- **Built.** It works.\n  More of it.", "- Checked."],
                                      {"Added": ["- A thing\n  on two lines."]})),
            ("crlf", BOOK.replace("\n", "\r\n"), (["- **Built.** It works.\n  More of it.", "- Checked."],
                                                  {"Added": ["- A thing\n  on two lines."]})),
            ("blank lines", "\n\n## Devlog\n\n- a\n\n  b\n\n\n- c\n\n## Changelog\n\nNone.\n\n", (["- a\n\n  b", "- c"], {})),
            ("tab indent", "## Devlog\n- a\n\t- b\n## Changelog\nNone.\n", (["- a\n\t- b"], {})),
            ("a fence", f"## Devlog\n{fence}\n## Changelog\n### Fixed\n{fence}\n", ([fence], {"Fixed": [fence]})),
            ("a Devlog item that ends in a fence", "## Devlog\n- a\n  ~~~\n  x\n  ~~~\n## Changelog\nNone.\n",
             (["- a\n  ~~~\n  x\n  ~~~"], {})),
            ("inline code at the start", "## Devlog\n- ```x``` y\n## Changelog\nNone.\n", (["- ```x``` y"], {})),
            ("any order, one section twice",
             "## Devlog\nNone.\n## Changelog\n### Fixed\n- a\n### Upgrading\n- b\n### Changed\n- c\n### Fixed\n- d\n",
             ([], {"Fixed": ["- a", "- d"], "Upgrading": ["- b"], "Changed": ["- c"]})),
        ):
            with self.subTest(name):
                self.assertEqual(self.read(text), expected)

    def test_refused_shapes(self):
        log, end = "## Devlog\n- a\n", "## Changelog\nNone.\n"
        for name, text in (
            ("empty", ""), ("no Changelog", log), ("no Devlog", end), ("the other order", end + log),
            ("a third heading", log + end + "## More\n"), ("a heading twice", log + log + end),
            ("text before", "Hello\n" + log + end), ("a heading with more", "## Devlog x\n- a\n" + end),
            ("an empty Devlog", "## Devlog\n\n" + end), ("an empty Changelog", log + "## Changelog\n"),
            ("text in the Devlog", "## Devlog\nBuilt.\n" + end), ("text after an item", log + "more\n" + end),
            ("None. and an item", "## Devlog\nNone.\n- a\n" + end), ("None. twice", "## Devlog\nNone.\nNone.\n" + end),
            ("none in lowercase", "## Devlog\nnone.\n" + end), ("an indented None.", "## Devlog\n None.\n" + end),
            ("an indented line first", "## Devlog\n  a\n- b\n" + end), ("an item with no text", "## Devlog\n- \n" + end),
            ("a star item", "## Devlog\n* a\n" + end), ("no space", "## Devlog\n-a\n" + end),
            ("a ### in the Devlog", "## Devlog\n### Added\n- a\n" + end), ("a # heading", log + "# x\n" + end),
            ("items with no section", log + "## Changelog\n- a\n"), ("another section", log + "## Changelog\n### Removed\n- a\n"),
            ("an empty section", log + "## Changelog\n### Added\n### Fixed\n- a\n"),
            ("None. and a section", log + "## Changelog\nNone.\n### Added\n- a\n"),
            ("None. in a section", log + "## Changelog\n### Added\nNone.\n"),
            ("an open fence", log + "  ```\n  x\n" + end), ("an open fence at the end", log + "## Changelog\n### Added\n- a\n  ```\n"),
            ("a fence with no indent", log + "```\nx\n```\n" + end),
            ("a line with no indent in a fence", log + "  ```\n## x\n  ```\n" + end),
            ("an item with no indent in a fence", "## Devlog\n- a\n  ```\n- x\n  ```\n" + end),
            ("an item that starts with a fence", "## Devlog\n- ```\n  x\n  ```\n  ```\n" + end),
            ("a Changelog item that ends in a fence", log + "## Changelog\n### Added\n- a\n  ```\n  x\n  ```\n\n- b\n"),
            ("other bytes", (log + end).encode() + b"\xff"), ("a NUL", log + "- \0\n" + end),
            ("a bare carriage return", log + "- a\r## x\n" + end),
        ):
            with self.subTest(name), self.assertRaises(ValueError) as caught:
                self.read(text)
            self.assertNotIn(str(self.path.parent), str(caught.exception))

    def test_a_changelog_item_that_links_a_pull_request_is_refused(self):
        log, link = "## Devlog\n- a\n## Changelog\n### Added\n- b\n### Fixed\n", "[x](https://example.invalid/pull/{})"
        for name, item in (("another job's", f"- See {link.format(8)}."), ("a long number", f"- {link.format(12345)}"),
                           ("a second line", f"- a\n  {link.format(8)}"),
                           ("a fence", f"- a\n  ```\n  {link.format(8)}\n  ```\n  end")):
            with self.subTest(name), self.assertRaises(ValueError) as caught:
                self.read(f"{log}{item}\n")
            self.assertIn("under Fixed", str(caught.exception))
            self.assertIn("write it as `#<n>` with no link", str(caught.exception))
            self.assertNotIn("example.invalid", str(caught.exception))

    def test_a_number_and_a_devlog_link_are_accepted(self):
        link = "- See [#8](https://example.invalid/pull/8)."
        self.assertEqual(self.read(f"## Devlog\n{link}\n## Changelog\n### Fixed\n- Like #8, in /pull/ and /pull/x).\n- /pull/8 opens.\n"),
                         ([link], {"Fixed": ["- Like #8, in /pull/ and /pull/x).", "- /pull/8 opens."]}))

    def test_a_file_that_cannot_be_read(self):
        for path in (self.path, self.path.parent):
            with self.assertRaises(ValueError) as caught:
                read_bookkeeping(path)
            self.assertNotIn(str(self.path.parent), str(caught.exception))


class RegularFileTest(unittest.TestCase):
    def test_a_path_through_a_file_is_no_regular_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "docs").write_text("a file\n")
            self.assertTrue(is_regular(Path(tmp), "docs"))
            self.assertFalse(is_regular(Path(tmp), "docs/PLAN.md"))


class DoneTest(unittest.TestCase):
    def test_the_same_answer_as_sync_issues(self):
        path = SOURCE / ".claude" / "skills" / "plan-epic" / "scripts" / "sync-issues.py"
        spec = importlib.util.spec_from_file_location("sync_issues", path)
        sync_issues = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sync_issues)
        for status, done in (("done 2026-01-01 (#3)", True), ("Done", True), ("**done**", True), ("✅ done", True),
                             ("done.", True), ("todo", False), ("", False), ("not done", False), ("in progress", False),
                             ("donee", False), ("undone", False), ("todo, half done", False)):
            with self.subTest(status):
                self.assertEqual((is_done(status), sync_issues.is_done(status)), (done, done))


if __name__ == "__main__":
    unittest.main()
