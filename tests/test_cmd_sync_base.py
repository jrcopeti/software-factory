import json
import shutil
import subprocess
import unittest

from tests.git_env import clean_env
from tests.harness import SOURCE, Env
from tests.stage_env import GATE, RouteEnv

JOB = "001-add-dark-mode"
BRANCH = "feat/issue-1-add-dark-mode-to"
GREEN = {"status": "COMPLETED", "conclusion": "SUCCESS"}


def row(num, name, status="todo"):
    """A Steps row of the seven-column table, its Summary, Tasks and Done when the same in every row."""
    return f"| TST | {num} | {name} | Short summary. | <ol><li>**do**: do it</li></ol> | <ol><li>it works</li></ol> | {status} |\n"


PLAN = ("# Plan\n\nIntro.\n\n| Prefix | # | Step | Summary | Tasks | Done when | Status |\n|---|---|---|---|---|---|---|\n"
        + row("1", "one") + row("2", "two") + row("3", "three") + row("4", "four") + "\nTail.\n")
DEVLOG = "# Devlog\n\n## day one\n\nfirst\n"
CHANGELOG = "# Changelog\n\n- one\n"
SEED = {"docs/PLAN.md": PLAN, "docs/DEVLOG.md": DEVLOG, "CHANGELOG.md": CHANGELOG, "notes.txt": "a\n"}


class SyncBaseTest(Env):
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
        """A job with PR 5 whose branch has one commit changing files, pushed."""
        self.add_issue(1, "Add dark mode to the app")
        wt = self.make_worktree(JOB, BRANCH)
        self.commit(wt, files)
        self.git("push", "-q", "-u", "origin", BRANCH, cwd=wt)
        self.write_job(stage=stage, branch=BRANCH, round=1, pr=5, worktree=str(wt))
        (self.job_dir(JOB) / "round-1").mkdir()
        self.set_pr(5, checks=[GREEN])
        return wt

    def pushed(self, name):
        return self.git("show", f"{BRANCH}:{name}", cwd=self.origin)

    def tip(self):
        return self.git("rev-parse", BRANCH, cwd=self.origin)

    def merge_calls(self):
        return [c for c in self.gh_calls() if c[:2] == ["pr", "merge"]]

    def comments(self):
        return [c for c in self.gh_calls() if c[:3] == ["pr", "comment", "5"] and "conflicts resolved" in c[-1]]

    def assert_aborted(self, wt, head, tip, stage="approved"):
        res = self.job("sync-base", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.git("status", "--porcelain", cwd=wt), "")
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=wt), head)
        self.assertEqual(self.tip(), tip)
        self.assertEqual(self.job_state()["stage"], "needs-human")
        self.assertEqual(self.comments(), [])
        self.assertEqual(self.merge_calls(), [])
        return res

    # ---- resolved

    def test_two_plan_rows_resolve(self):
        wt = self.at_job({"docs/PLAN.md": PLAN.replace("| 3 | three |", "| 3 | job three |")})
        self.push_to_main({"docs/PLAN.md": PLAN.replace("| 2 | two |", "| 2 | base two |")})
        main = self.git("rev-parse", "origin/main")
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        plan = self.pushed("docs/PLAN.md")
        self.assertIn("| 2 | base two |", plan)
        self.assertIn("| 3 | job three |", plan)
        self.assertNotIn("<<<<", plan)
        self.assertEqual(plan + "\n", PLAN.replace("| 2 | two |", "| 2 | base two |").replace("| 3 | three |", "| 3 | job three |"))
        parents = self.git("rev-list", "--parents", "-n", "1", self.tip(), cwd=self.origin).split()
        self.assertEqual(len(parents), 3)
        self.assertIn(main, parents)
        self.assertIn("GATE: PASS", (self.job_dir(JOB) / "round-1" / "checks.md").read_text())
        self.assertEqual(list(self.job_dir(JOB).glob("review-*")) + list((self.job_dir(JOB) / "round-1").glob("review-*")), [])
        self.assertEqual(self.job_state()["stage"], "approved")
        self.assertEqual(self.merge_calls(), [])
        self.assertIn(self.git("rev-parse", "--short", "HEAD", cwd=wt), res.stdout)
        self.assertIn(BRANCH, res.stdout)
        self.assertEqual(self.git("rev-parse", "main", cwd=self.origin), main)

    def test_new_rows_from_both_sides_go_by_step_number(self):
        four = row("4", "four")
        self.at_job({"docs/PLAN.md": PLAN.replace(four, four + row("6", "job six"))})
        self.push_to_main({"docs/PLAN.md": PLAN.replace(four, four + row("5", "base five"))})
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn(four + row("5", "base five") + row("6", "job six"), self.pushed("docs/PLAN.md"))

    def test_two_rows_marked_done_on_each_side_resolve(self):
        job_done = PLAN.replace(row("3", "three"), row("3", "three", "done 2026-12-20 (#5)"))
        base_done = PLAN.replace(row("2", "two"), row("2", "two", "done 2026-12-19 (#4)"))
        self.at_job({"docs/PLAN.md": job_done})
        self.push_to_main({"docs/PLAN.md": base_done})
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.pushed("docs/PLAN.md") + "\n",
                         job_done.replace(row("2", "two"), row("2", "two", "done 2026-12-19 (#4)")))
        self.assertEqual(len(self.comments()), 1)

    def test_devlog_keeps_both_entries_base_first(self):
        self.at_job({"docs/DEVLOG.md": DEVLOG + "\n## job day\n\njob\n"})
        self.push_to_main({"docs/DEVLOG.md": DEVLOG + "\n## base day\n\nbase\n"})
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.pushed("docs/DEVLOG.md") + "\n", DEVLOG + "\n## base day\n\nbase\n\n## job day\n\njob\n")

    def test_changelog_keeps_both_entries_base_first(self):
        self.at_job({"CHANGELOG.md": CHANGELOG + "- job\n"})
        self.push_to_main({"CHANGELOG.md": CHANGELOG + "- base\n"})
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.pushed("CHANGELOG.md") + "\n", CHANGELOG + "- base\n- job\n")

    def test_crlf_line_endings_are_kept(self):
        crlf = "# Changelog\r\n\r\n- one\r\n"
        self.push_to_main({"CHANGELOG.md": crlf})
        self.at_job({"CHANGELOG.md": crlf + "- job\r\n"})
        self.push_to_main({"CHANGELOG.md": crlf + "- base\r\n"})
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        raw = subprocess.run(["git", "show", f"{BRANCH}:CHANGELOG.md"], cwd=self.origin, capture_output=True,
                             env=clean_env()).stdout
        self.assertEqual(raw, b"# Changelog\r\n\r\n- one\r\n- base\r\n- job\r\n")

    def assert_non_utf8_refuses(self, name, text, job_line, base_line):
        wt = self.at_job({name: text + job_line})
        (wt / name).write_bytes(text.encode() + job_line.encode().replace(b"job", b"caf\xe9"))
        self.git("commit", "-q", "-am", "latin1", cwd=wt)
        self.git("push", "-q", "origin", BRANCH, cwd=wt)
        head, tip = self.git("rev-parse", "HEAD", cwd=wt), self.tip()
        self.push_to_main({name: text + base_line})
        res = self.assert_aborted(wt, head, tip)
        self.assertNotIn("Traceback", res.stderr)

    def test_non_utf8_changelog_refuses(self):
        self.assert_non_utf8_refuses("CHANGELOG.md", CHANGELOG, "- job\n", "- base\n")

    def test_non_utf8_devlog_refuses(self):
        self.assert_non_utf8_refuses("docs/DEVLOG.md", DEVLOG, "\n## job\n", "\n## base\n")

    def test_non_utf8_plan_refuses(self):
        wt = self.at_job({"docs/PLAN.md": PLAN.replace("| 3 | three |", "| 3 | job three |")})
        (wt / "docs/PLAN.md").write_bytes(PLAN.replace("| 3 | three |", "| 3 | caf\xe9 |").encode("latin-1"))
        self.git("commit", "-q", "-am", "latin1", cwd=wt)
        self.git("push", "-q", "origin", BRANCH, cwd=wt)
        head, tip = self.git("rev-parse", "HEAD", cwd=wt), self.tip()
        self.push_to_main({"docs/PLAN.md": PLAN.replace("| 2 | two |", "| 2 | base two |")})
        res = self.assert_aborted(wt, head, tip)
        self.assertNotIn("Traceback", res.stderr)

    def test_clean_hunks_stay(self):
        job_plan = PLAN.replace("Intro.", "Job intro.").replace("| 3 | three |", "| 3 | job three |")
        base_plan = PLAN.replace("Tail.", "Base tail.").replace("| 2 | two |", "| 2 | base two |")
        self.at_job({"docs/PLAN.md": job_plan})
        self.push_to_main({"docs/PLAN.md": base_plan})
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        plan = self.pushed("docs/PLAN.md")
        for text in ("Job intro.", "Base tail.", "| 2 | base two |", "| 3 | job three |"):
            self.assertIn(text, plan)

    def test_resolution_posts_one_comment(self):
        self.at_job({"CHANGELOG.md": CHANGELOG + "- job\n"})
        self.push_to_main({"CHANGELOG.md": CHANGELOG + "- base\n"})
        self.assertEqual(self.job("sync-base", JOB).returncode, 0)
        self.assertEqual(len(self.comments()), 1)
        body = self.comments()[0][-1]
        self.assertIn("### Factory: conflicts resolved", body)
        self.assertIn("CHANGELOG.md", body)
        self.assertIn("- base\n- job\n", body)

    def test_clean_merge_posts_no_comment(self):
        self.at_job({"notes.txt": "mine\n"})
        self.push_to_main({"other.txt": "theirs\n"})
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.comments(), [])
        self.assertEqual(self.job_state()["stage"], "approved")

    def test_needs_human_stays_needs_human(self):
        self.at_job({"CHANGELOG.md": CHANGELOG + "- job\n"}, stage="needs-human")
        self.push_to_main({"CHANGELOG.md": CHANGELOG + "- base\n"})
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "needs-human")

    def test_merge_resolves_then_merges_on_green_checks(self):
        self.set_config(auto_merge={"enabled": True})
        self.at_job({"CHANGELOG.md": CHANGELOG + "- job\n"})
        self.push_to_main({"CHANGELOG.md": CHANGELOG + "- base\n"})
        res = self.job("merge", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(len(self.merge_calls()), 1)
        self.assertEqual(len(self.comments()), 1)
        self.assertEqual(self.job_state()["stage"], "merged")

    def test_merge_refuses_an_escalate_pr_before_syncing_it(self):
        self.set_config(auto_merge={"enabled": True})
        self.at_job({"CHANGELOG.md": CHANGELOG + "- job\n", ".claude/agents/x.md": "x\n"})
        self.push_to_main({"CHANGELOG.md": CHANGELOG + "- base\n"})
        res = self.job("merge", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn(".claude/agents/x.md", res.stderr)
        self.assertEqual(self.pushed("CHANGELOG.md") + "\n", CHANGELOG + "- job\n")  # nothing was synced
        self.assertEqual(self.job_state()["stage"], "approved")
        self.assertEqual(self.merge_calls(), [])

    # ---- refused

    def test_same_row_refuses(self):
        wt = self.at_job({"docs/PLAN.md": PLAN.replace("| 2 | two |", "| 2 | job two |")}, stage="needs-human")
        self.push_to_main({"docs/PLAN.md": PLAN.replace("| 2 | two |", "| 2 | base two |")})
        head, tip = self.git("rev-parse", "HEAD", cwd=wt), self.tip()
        res = self.assert_aborted(wt, head, tip)
        self.assertIn("step 2", res.stderr)

    def test_same_row_changed_the_same_way_resolves(self):
        self.at_job({"docs/PLAN.md": PLAN.replace("| 2 | two |", "| 2 | both |")})
        self.push_to_main({"docs/PLAN.md": PLAN.replace("| 2 | two |", "| 2 | both |")})
        self.assertEqual(self.job("sync-base", JOB).returncode, 0)

    def test_other_file_refuses(self):
        wt = self.at_job({"notes.txt": "mine\n"}, stage="needs-human")
        self.push_to_main({"notes.txt": "theirs\n"})
        self.assert_aborted(wt, self.git("rev-parse", "HEAD", cwd=wt), self.tip())

    def test_other_file_mixed_with_plan_refuses(self):
        wt = self.at_job({"notes.txt": "mine\n", "docs/PLAN.md": PLAN.replace("| 3 | three |", "| 3 | job three |")})
        self.push_to_main({"notes.txt": "theirs\n", "docs/PLAN.md": PLAN.replace("| 2 | two |", "| 2 | base two |")})
        self.assert_aborted(wt, self.git("rev-parse", "HEAD", cwd=wt), self.tip())

    def test_plan_prose_in_hunk_refuses(self):
        wt = self.at_job({"docs/PLAN.md": PLAN.replace(row("3", "three"), row("3", "three") + "Job prose.\n")}, stage="needs-human")
        self.push_to_main({"docs/PLAN.md": PLAN.replace(row("3", "three"), row("3", "three") + "Base prose.\n")})
        self.assert_aborted(wt, self.git("rev-parse", "HEAD", cwd=wt), self.tip())

    def test_rows_under_a_table_without_a_number_column_refuse(self):
        old = "# Plan\n\n| Step | What |\n|---|---|\n| 1 | one |\n| 2 | two |\n| 3 | three |\n"
        self.push_to_main({"docs/PLAN.md": old})
        wt = self.at_job({"docs/PLAN.md": old.replace("| 3 | three |", "| 3 | job three |")}, stage="needs-human")
        self.push_to_main({"docs/PLAN.md": old.replace("| 2 | two |", "| 2 | base two |")})
        res = self.assert_aborted(wt, self.git("rev-parse", "HEAD", cwd=wt), self.tip())
        self.assertIn("no # column", res.stderr)

    def test_plan_row_edited_differently_refuses(self):
        wt = self.at_job({"docs/PLAN.md": PLAN.replace("| 3 | three |", "| 3 | job |").replace("| 2 | two |", "| 2 | j |")}, stage="needs-human")
        self.push_to_main({"docs/PLAN.md": PLAN.replace("| 3 | three |", "| 3 | base |")})
        self.assert_aborted(wt, self.git("rev-parse", "HEAD", cwd=wt), self.tip())

    def test_devlog_edit_of_old_entry_refuses(self):
        wt = self.at_job({"docs/DEVLOG.md": DEVLOG.replace("first", "job first")}, stage="needs-human")
        self.push_to_main({"docs/DEVLOG.md": DEVLOG.replace("first", "base first")})
        self.assert_aborted(wt, self.git("rev-parse", "HEAD", cwd=wt), self.tip())

    def test_gate_failure_after_resolution_goes_to_needs_human(self):
        self.at_job({"CHANGELOG.md": CHANGELOG + "- job\n"})
        self.push_to_main({"CHANGELOG.md": CHANGELOG + "- base\n"})
        self.set_checks(1)
        tip = self.tip()
        res = self.job("sync-base", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.job_state()["stage"], "needs-human")
        self.assertEqual(self.tip(), tip)
        self.assertEqual(self.comments(), [])

    def at_gated_merge(self, fail):
        """An approved job with the brain set, a clean merge of a moved base waiting, and gh failing `pr view` as fail says."""
        brain = self.tmp / "brain"
        (brain / "notes").mkdir(parents=True)
        (brain / "notes" / "idea.md").write_text("A note.\n")
        self.set_config(brain={**json.loads((SOURCE / "templates" / "config.json").read_text())["brain"],
                               "path": str(brain)})
        wt = self.at_job({"notes.txt": "mine\n"})
        self.push_to_main({"docs/DEVLOG.md": DEVLOG + "\n## day two\n\nsecond\n"})
        self.fixtures["prs"]["5"]["body"] = "clean"
        self.fixtures[fail] = [["pr", "view"]]
        self.save_fixtures()
        return wt

    def test_gate_with_no_verdict_once_runs_again_and_pushes(self):
        wt = self.at_gated_merge("fail_once")
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        head = self.git("rev-parse", "HEAD", cwd=wt)
        self.assertEqual(self.tip(), head)
        self.assertEqual(len(self.git("rev-list", "--parents", "-n", "1", head, cwd=wt).split()), 3)
        self.assertEqual(self.job_state()["stage"], "approved")

    def test_gate_with_no_verdict_twice_resets_and_refuses(self):
        wt = self.at_gated_merge("fail")
        head, tip = self.git("rev-parse", "HEAD", cwd=wt), self.tip()
        res = self.job("sync-base", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertNotEqual(res.returncode, 3)
        self.assertIn("gate: PR body", res.stderr)
        self.assertEqual(self.job_state()["stage"], "approved")
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=wt), head)
        self.assertEqual(self.git("status", "--porcelain", cwd=wt), "")
        self.assertEqual(self.tip(), tip)
        self.assertEqual(self.comments(), [])
        self.assertEqual(len([c for c in self.gh_calls() if c[:2] == ["pr", "view"]]), 2)

    def test_gate_failure_on_a_needs_human_job_undoes_the_merge(self):
        wt = self.at_job({"notes.txt": "mine\n"}, stage="needs-human")
        self.push_to_main({"other.txt": "theirs\n"})
        self.set_checks(1)
        self.assert_aborted(wt, self.git("rev-parse", "HEAD", cwd=wt), self.tip())
        self.assertIn("GATE: FAIL", (self.job_dir(JOB) / "round-1" / "checks.md").read_text())

    def assert_refused(self, wt, reason):
        """sync-base refuses with reason and leaves job.json, the worktree and origin as they were."""
        def state():
            return (self.job_bytes(), self.git("rev-parse", "HEAD", cwd=wt), self.git("diff", "HEAD", cwd=wt),
                    self.git("for-each-ref", cwd=self.origin))
        before = state()
        res = self.job("sync-base", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn(reason, res.stderr)
        self.assertEqual(state(), before)

    def test_failed_push_undoes_the_merge_and_keeps_the_stage(self):
        for stage in ("approved", "build"):
            with self.subTest(stage=stage):
                if stage == "approved":
                    wt = self.at_job({"notes.txt": "mine\n"})
                    (self.job_dir(JOB) / "round-1" / "checks.md").write_text(
                        f"GATE: PASS\nCOMMIT: {self.tip().strip()}\n")  # nothing was pushed after the round's gate
                    self.push_to_main({"other.txt": "theirs\n"})
                    hook = self.origin / "hooks" / "pre-receive"
                    hook.parent.mkdir(exist_ok=True)
                    hook.write_text("#!/bin/sh\necho push declined >&2\nexit 1\n")
                    hook.chmod(0o755)
                else:
                    self.to_build(wt)
                    self.assertEqual(self.job("sync", JOB).returncode, 0)  # adds the counts any saved job.json has
                self.assert_refused(wt, "push declined")
                self.assertEqual(self.git("status", "--porcelain", cwd=wt), "")

    def test_a_push_that_landed_but_reported_failure_counts_as_pushed(self):
        wt = self.at_job({"notes.txt": "mine\n"})
        self.push_to_main({"other.txt": "theirs\n"})
        fake = self.tmp / "fakebin" / "git"  # a connection that drops after origin took the push
        fake.write_text(f'#!/bin/sh\n"{shutil.which("git")}" "$@" || exit $?\n'
                        'if [ "$1" = push ]; then echo "the remote end hung up" >&2; exit 128; fi\n')
        fake.chmod(0o755)
        res = self.job("sync-base", JOB)
        fake.unlink()
        self.assertEqual(res.returncode, 0, res.stderr)
        head = self.git("rev-parse", "HEAD", cwd=wt)
        self.assertEqual(self.tip(), head)
        self.assertEqual(len(self.git("rev-list", "--parents", "-n", "1", head, cwd=wt).split()), 3)
        self.assertEqual(self.job_state()["stage"], "approved")

    def test_a_push_rejected_for_someone_elses_commit_undoes_the_merge(self):
        wt = self.at_job({"notes.txt": "mine\n"})
        self.push_to_main({"other.txt": "theirs\n"})
        head = self.git("rev-parse", "HEAD", cwd=wt)
        other = self.make_worktree("other", "test/other")
        self.git("reset", "-q", "--hard", head, cwd=other)
        self.commit(other, {"more.txt": "more\n"})
        theirs = self.git("rev-parse", "HEAD", cwd=other)
        real, fake = shutil.which("git"), self.tmp / "fakebin" / "git"  # their push lands just before the sync's
        fake.write_text(f'#!/bin/sh\n[ "$1" = push ] && "{real}" push -q origin {theirs}:refs/heads/{BRANCH}\n'
                        f'exec "{real}" "$@"\n')
        fake.chmod(0o755)
        res = self.job("sync-base", JOB)
        fake.unlink()
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("rejected", res.stderr)
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=wt), head)
        self.assertEqual(self.tip(), theirs)
        self.assertEqual(self.job_state()["stage"], "approved")

    def test_an_untracked_file_does_not_stop_the_sync(self):
        wt = self.at_job({"notes.txt": "mine\n"})
        self.push_to_main({"other.txt": "theirs\n"})
        (wt / "stray.txt").write_text("stray\n")
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.tip(), self.git("rev-parse", "HEAD", cwd=wt))
        self.assertEqual(self.git("show", f"{BRANCH}:other.txt", cwd=self.origin), "theirs")
        self.assertEqual((wt / "stray.txt").read_text(), "stray\n")

    def test_uncommitted_tracked_changes_refuse_and_stay(self):
        wt = self.at_job({"notes.txt": "mine\n"})
        self.push_to_main({"other.txt": "theirs\n"})
        (wt / "notes.txt").write_text("not committed\n")
        self.assert_refused(wt, "the worktree has uncommitted changes")
        self.assertEqual((wt / "notes.txt").read_text(), "not committed\n")

    def test_an_unfinished_merge_goes_to_the_owner(self):
        wt = self.at_job({"notes.txt": "mine\n"}, stage="needs-human")
        self.push_to_main({"notes.txt": "theirs\n"})
        head = self.git("rev-parse", "HEAD", cwd=wt)
        self.assertNotEqual(self.run_cmd(["git", "merge", "origin/main"], cwd=wt).returncode, 0)
        self.assert_aborted(wt, head, self.tip())

    # ---- a build job at its round's start

    def to_build(self, wt, **fields):
        """Move the job to build round 2, begun at the worktree's HEAD."""
        self.write_job(**{**self.job_state(), "stage": "build", "round": 2,
                          "round_head": self.git("rev-parse", "HEAD", cwd=wt),
                          "owners": {"prose": [], "build": ["notes.txt"]}, **fields})
        (self.job_dir(JOB) / "round-2").mkdir(exist_ok=True)

    def at_build(self, files=None, base=None, **fields):
        wt = self.at_job(files or {"notes.txt": "mine\n"})
        self.push_to_main(base or {"other.txt": "theirs\n"})
        self.to_build(wt, **fields)
        return wt

    def test_build_job_at_its_round_start_is_synced(self):
        wt = self.at_build()
        began, main = self.git("rev-parse", "HEAD", cwd=wt), self.git("rev-parse", "origin/main")
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        merge = self.git("rev-parse", "HEAD", cwd=wt)
        self.assertEqual(self.git("rev-list", "--parents", "-n", "1", merge, cwd=wt).split(), [merge, began, main])
        self.assertEqual(self.tip(), merge)
        state = self.job_state()
        self.assertEqual((state["stage"], state["round"], state["round_head"], state["gate"]), ("build", 2, merge, None))
        self.assertNotIn("unreviewed", state)  # the round's own gate and reviews are still to come
        self.assertEqual(list((self.job_dir(JOB) / "round-2").iterdir()), [])
        events = [json.loads(l) for l in (self.job_dir(JOB) / "events.jsonl").read_text().splitlines()]
        self.assertEqual([(e["kind"], e["sha"], e["exit"]) for e in events], [("checks", merge, 0)])  # it was gated
        before = self.job_bytes()
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("up to date", res.stdout)
        self.assertEqual(self.job_bytes(), before)

    def test_build_sync_drops_a_gate_result_from_before_it(self):
        wt = self.at_build()
        self.assertEqual(self.gate(JOB).returncode, 0)  # run by hand on the round's first commit
        self.assertEqual(self.job("sync", JOB).returncode, 0)
        self.assertEqual(self.job_state()["gate"], "PASS")
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.tip(), self.git("rev-parse", "HEAD", cwd=wt))
        self.assertIsNone(self.job_state()["gate"])

    def test_build_job_not_at_a_later_rounds_start_refuses(self):
        wt = self.at_build()
        head = self.git("rev-parse", "HEAD", cwd=wt)
        cases = {"build round 1": {"round": 1}, "has no PR": {"pr": None},
                 "fix pass": {"fix": {"head": head, "passes": 1, "rerun": []}}}
        for reason, fields in cases.items():
            with self.subTest(reason):
                self.to_build(wt, **{"pr": 5, "fix": None, **fields})
                self.assert_refused(wt, reason)
        self.to_build(wt, pr=5, fix=None)
        self.commit(wt, {"notes.txt": "round two\n"})
        self.git("push", "-q", "origin", BRANCH, cwd=wt)
        self.assert_refused(wt, "isn't the commit round 2 began at")

    def test_build_job_with_no_branch_on_origin_refuses(self):
        wt = self.at_build()
        self.git("push", "-q", "origin", "--delete", BRANCH, cwd=wt)
        self.assert_refused(wt, f"{BRANCH} isn't on origin")

    def assert_build_goes_to_the_owner(self, wt, why):
        res = self.assert_aborted(wt, self.git("rev-parse", "HEAD", cwd=wt), self.tip())
        self.assertNotIn("SMALL-CONFLICT", res.stdout)
        self.assertNotIn("small_conflict", self.job_state())
        decision = (self.job_dir(JOB) / "decision-2.md").read_text()
        self.assertTrue(decision.startswith("ESCALATE"))
        self.assertIn(why, decision)

    def test_build_clash_small_enough_for_the_resolver_goes_to_the_owner(self):
        wt = self.at_build(base={"notes.txt": "theirs\n"})
        self.assert_build_goes_to_the_owner(wt, "notes.txt conflicts")

    def test_build_gate_failure_goes_to_the_owner(self):
        wt = self.at_build()
        began = self.git("rev-parse", "HEAD", cwd=wt)
        self.set_checks(1)
        self.assert_build_goes_to_the_owner(wt, "See round-2/checks.md")
        self.assertEqual(self.job_state()["round_head"], began)
        self.assertNotIn("build_sync", self.job_state())
        self.assertIn("GATE: FAIL", (self.job_dir(JOB) / "round-2" / "checks.md").read_text())

    # ---- stages

    def test_wrong_stage_refuses_and_leaves_job_alone(self):
        self.at_job({"notes.txt": "mine\n"})
        for stage in ("review", "gate", "merged"):
            with self.subTest(stage=stage):
                self.write_job(stage=stage, branch=BRANCH, round=1, pr=5, worktree=str(self.repo / ".worktrees" / JOB))
                before = self.job_bytes()
                res = self.job("sync-base", JOB)
                self.assertNotEqual(res.returncode, 0)
                self.assertIn("not approved, needs-human or build", res.stderr)
                self.assertEqual(self.job_bytes(), before)

    def test_no_pr_refuses_and_leaves_job_alone(self):
        self.at_job({"notes.txt": "mine\n"})
        self.write_job(stage="approved", branch=BRANCH, round=1, pr=None, worktree=str(self.repo / ".worktrees" / JOB))
        before = self.job_bytes()
        res = self.job("sync-base", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.job_bytes(), before)

    def test_the_hand_merge_for_a_job_with_no_pr_names_the_configured_base(self):
        wt = self.at_job({"notes.txt": "mine\n"}, stage="needs-human")
        self.write_job(**{**self.job_state(), "pr": None})
        self.set_config(base_branch="trunk")
        self.assertIn(f"`git -C {wt} fetch origin {BRANCH} trunk && git -C {wt} merge --no-edit origin/{BRANCH} && "
                      f"git -C {wt} merge --no-edit origin/trunk`", self.job("sync-base", JOB).stderr)
        self.git("push", "-q", "origin", "--delete", BRANCH, cwd=wt)
        self.assertIn(f"`git -C {wt} fetch origin trunk && git -C {wt} merge --no-edit origin/trunk`",
                      self.job("sync-base", JOB).stderr)

    def test_a_job_with_no_pr_whose_worktree_is_gone_gets_no_command(self):
        wt = self.at_job({"notes.txt": "mine\n"}, stage="needs-human")
        self.write_job(**{**self.job_state(), "pr": None})
        self.git("worktree", "remove", "--force", wt)
        res = self.job("sync-base", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("has no worktree", res.stderr)
        self.assertNotIn("git -C", res.stderr)

    def test_up_to_date_changes_nothing(self):
        self.at_job({"notes.txt": "mine\n"})
        before, tip = self.job_bytes(), self.tip()
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("up to date", res.stdout)
        self.assertEqual(self.job_bytes(), before)
        self.assertEqual(self.tip(), tip)


class InterruptedBuildSyncTest(RouteEnv):
    """A `job sync-base` of a build job that stops halfway, and the round that goes on after it."""

    KILLED_AFTER_PUSH = '"{git}" "$@" || exit $?\nif [ "$1" = push ]; then kill -9 $PPID; fi\n'
    KILLED_BEFORE_PUSH = 'if [ "$1" = push ]; then kill -9 $PPID; exit 1; fi\nexec "{git}" "$@"\n'
    OFFLINE = 'if [ -e "{down}" ] && [ "$1" = ls-remote ]; then echo "could not resolve host" >&2; exit 128; fi\n'
    LOST_AFTER_PUSH = OFFLINE + ('"{git}" "$@" || exit $?\n'
                                 'if [ "$1" = push ]; then touch "{down}"; echo "hung up" >&2; exit 128; fi\n')
    LOST_BEFORE_PUSH = OFFLINE + ('if [ "$1" = push ]; then touch "{down}"; echo "hung up" >&2; exit 128; fi\n'
                                  'exec "{git}" "$@"\n')

    def interrupted(self, script):
        """Build round 2 is behind main, and its sync-base stops under this git wrapper."""
        self.at("build", pr=5, round=2)
        self.write("round-1/review-code.md", "VERDICT: CHANGES\n\n## Findings\n1. [build] fix it\n")
        self.began = self.head()
        self.write_job(**{**self.job_state(), "round_head": self.began})
        self.base_commit({"other.py": "y = 1\n"})
        fake = self.tmp / "fakebin" / "git"
        fake.write_text("#!/bin/sh\n" + script.format(git=shutil.which("git"), down=self.tmp / "down"))
        fake.chmod(0o755)
        self.assertNotEqual(self.job("sync-base", JOB).returncode, 0)
        fake.unlink()  # the network, or the session, is back

    def on_origin(self):
        return self.git("rev-parse", BRANCH, cwd=self.origin)

    def assert_running_it_again_settles(self, script, landed):
        """The second sync-base leaves one pushed merge that the round starts at, and the build then leaves build."""
        self.interrupted(script)
        self.assertEqual(self.on_origin() != self.began, landed)
        self.ok("sync-base", JOB)
        merge, state = self.head(), self.job_state()
        self.assertEqual(self.git("rev-parse", f"{merge}^1", cwd=self.wt), self.began)
        self.assertEqual(self.on_origin(), merge)
        self.assertEqual((state["stage"], state["round_head"], state["gate"]), ("build", merge, None))
        self.assertFalse((self.d / "round-2" / "checks.md").exists())
        self.assert_the_build_goes_to_the_gate()

    def assert_the_build_goes_to_the_gate(self):
        self.ready_build(2)
        self.assert_next("gate", GATE, "none")

    def test_killed_after_the_push(self):
        self.assert_running_it_again_settles(self.KILLED_AFTER_PUSH, landed=True)

    def test_killed_before_the_push(self):
        self.assert_running_it_again_settles(self.KILLED_BEFORE_PUSH, landed=False)

    def test_connection_lost_after_the_push_landed(self):
        self.assert_running_it_again_settles(self.LOST_AFTER_PUSH, landed=True)

    def test_connection_lost_before_the_push_landed(self):
        self.assert_running_it_again_settles(self.LOST_BEFORE_PUSH, landed=False)

    def test_a_builder_that_goes_on_after_a_kill_past_the_push_leaves_build(self):
        self.interrupted(self.KILLED_AFTER_PUSH)
        self.assert_the_build_goes_to_the_gate()

    def test_a_builder_that_goes_on_after_a_kill_before_the_push_leaves_build(self):
        self.interrupted(self.KILLED_BEFORE_PUSH)
        self.assert_the_build_goes_to_the_gate()

    def test_running_it_again_after_the_builder_committed_refuses_and_keeps_the_commit(self):
        self.interrupted(self.KILLED_AFTER_PUSH)
        self.ready_build(2)
        head = self.head()
        res = self.job("sync-base", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("isn't the commit round 2 began at", res.stderr)
        self.assertEqual((self.head(), self.on_origin()), (head, head))

    def test_undoing_the_merge_keeps_uncommitted_changes(self):
        self.interrupted(self.KILLED_BEFORE_PUSH)
        (self.wt / "app.py").write_text("x = 'not committed'\n")
        res = self.job("sync-base", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("uncommitted changes", res.stderr)
        self.assertEqual((self.wt / "app.py").read_text(), "x = 'not committed'\n")
        self.assertEqual(self.head(), self.began)

    def test_finishing_a_landed_sync_keeps_uncommitted_changes(self):
        self.interrupted(self.KILLED_AFTER_PUSH)
        (self.wt / "app.py").write_text("x = 'not committed'\n")
        self.ok("sync-base", JOB)
        self.assertEqual((self.wt / "app.py").read_text(), "x = 'not committed'\n")
        self.assertEqual(self.head(), self.on_origin())

    def test_a_builder_that_goes_on_after_a_push_that_failed_offline_leaves_build(self):
        self.interrupted(self.LOST_BEFORE_PUSH)
        self.assertEqual((self.head(), self.job_state()["round_head"]), (self.began, self.began))
        self.assert_the_build_goes_to_the_gate()

    def test_a_builder_that_goes_on_after_the_undo_was_refused_leaves_build(self):
        self.interrupted(self.KILLED_BEFORE_PUSH)
        (self.wt / "app.py").write_text("x = 'not committed'\n")
        self.assertIn("uncommitted changes", self.job("sync-base", JOB).stderr)
        self.assert_the_build_goes_to_the_gate()

    def test_a_builder_that_goes_on_after_a_gate_with_no_verdict_leaves_build(self):
        gate = self.repo / "factory" / "bin" / "gate"
        real = gate.read_text()
        gate.write_text("import sys\nsys.exit(2)\n")
        self.interrupted('exec "{git}" "$@"\n')
        gate.write_text(real)
        self.assertEqual(self.head(), self.began)
        self.assertNotIn("build_sync", self.job_state())
        self.assert_the_build_goes_to_the_gate()

    def push_from_elsewhere(self):
        """A commit on origin's branch, on top of its head, that the worktree lacks."""
        other = self.repo / ".worktrees" / "elsewhere"
        self.git("fetch", "-q", "origin", BRANCH)
        self.git("worktree", "add", "-q", "--detach", other, "FETCH_HEAD")
        self.commit(other, {"elsewhere.py": "z = 1\n"})
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=other)

    def assert_refused_in_place(self):
        """sync-base refuses over origin's extra commit and leaves the worktree and the round's start alone."""
        head = self.head()
        self.assertEqual(self.job_state()["round_head"], head)
        self.push_from_elsewhere()
        res = self.job("sync-base", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("it has commits the worktree lacks", res.stderr)
        self.assertEqual((self.head(), self.job_state()["round_head"]), (head, head))

    def test_a_finished_sync_is_not_undone_when_origin_moves(self):
        self.interrupted(self.KILLED_AFTER_PUSH)
        self.ok("sync-base", JOB)
        self.assert_refused_in_place()

    def test_a_sync_nobody_settled_is_not_undone_in_the_next_round(self):
        self.interrupted(self.KILLED_AFTER_PUSH)
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nwhich colour?\n")
        self.ok("advance", JOB)
        self.ok("feedback", JOB, stdin="Use dark grey.\n")
        self.assertEqual(self.job_state()["round"], 3)
        self.assert_refused_in_place()

    def test_a_refused_push_after_the_build_leaves_the_rounds_start_alone(self):
        self.interrupted(self.KILLED_AFTER_PUSH)
        start = self.job_state()["round_head"]
        self.ready_build(2)
        self.ok("advance", JOB)
        self.write_job(**{**self.job_state(), "stage": "approved"})
        self.base_commit({"another.py": "y = 2\n"})
        hook = self.origin / "hooks" / "pre-receive"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\necho push declined >&2\nexit 1\n")
        hook.chmod(0o755)
        self.assertIn("push declined", self.job("sync-base", JOB).stderr)
        self.assertEqual(self.job_state()["round_head"], start)
        self.assertNotIn("build_sync", self.job_state())


if __name__ == "__main__":
    unittest.main()
