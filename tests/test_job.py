import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from tests.harness import SOURCE, Env

JOB = "001-add-dark-mode"
BRANCH = "feat/issue-1-add-dark-mode-to"
ROUTED = {"reviewers": {"code": "sonnet", "adversarial": "sonnet"}}


class TransitionTest(Env):
    def test_legal_intake_to_spec(self):
        self.add_issue(1, "Add dark mode to the app")
        self.write_job()
        self.write_intake()
        self.assertEqual(self.route(JOB).returncode, 0)
        res = self.job("advance", JOB, "spec")
        self.assertEqual(res.returncode, 0, res.stderr)
        job = self.job_state()
        self.assertEqual(job["stage"], "spec")
        self.assertEqual(job["branch"], BRANCH)
        self.assertEqual(self.git("rev-parse", "--abbrev-ref", "HEAD", cwd=job["worktree"]), BRANCH)
        self.assert_no_merge_call()

    def test_legal_intake_to_needs_info(self):
        self.add_issue(1, "Add dark mode to the app")
        self.write_job()
        self.write_intake(decision="NEEDS-INFO")
        res = self.job("advance", JOB, "needs-info")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "needs-info")
        self.assert_no_merge_call()

    def test_illegal_transition_leaves_job_json_unchanged(self):
        cases = [("intake", "build"), ("spec", "review"), ("rejected", "build"),
                 ("rejected", "merged"), ("merged", "build"), ("merged", "rejected")]
        for old, new in cases:
            with self.subTest(old=old, new=new):
                self.write_job(stage=old, pr=5, agents=ROUTED)
                self.write_intake()
                self.set_pr(5, "MERGED")
                before = self.job_bytes()
                res = self.job("advance", JOB, new)
                self.assertNotEqual(res.returncode, 0)
                self.assertIn("not a legal transition", res.stderr)
                self.assertEqual(self.job_bytes(), before)

    def test_reject_intake_refuses_spec(self):
        self.add_issue(1, "Add dark mode to the app")
        self.write_job(agents=ROUTED)
        self.write_intake(decision="REJECT")
        before = self.job_bytes()
        res = self.job("advance", JOB, "spec")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("next picks rejected, not spec", res.stderr)
        self.assertEqual(self.job_bytes(), before)


def lib_modules(factory):
    """Every .py file under factory/lib/, recursive, skipping __pycache__."""
    return sorted(p for p in (factory / "lib").rglob("*.py") if "__pycache__" not in p.parts)


def merge_problems(factory):
    """`pr merge` calls in factory/bin/* and factory/lib/ outside the one module-level cmd_merge."""
    pattern = re.compile(r"""pr["',\s]+merge\b""")
    files = [p for p in sorted((factory / "bin").iterdir()) if p.is_file()] + lib_modules(factory)
    owners = [p for p in files if any(l.startswith("def cmd_merge(") for l in p.read_text().splitlines())]
    problems = []
    if len(owners) > 1:
        problems.append(f"cmd_merge defined in more than one file: {[str(p.relative_to(factory)) for p in owners]}")
    for path in files:
        lines = path.read_text().splitlines()
        for n, line in enumerate(lines, 1):
            if not pattern.search(line):
                continue
            owner = next((l for l in reversed(lines[:n]) if l.startswith("def ")), "")
            if owners != [path] or not owner.startswith("def cmd_merge("):
                problems.append(f"{path.relative_to(factory)}:{n} calls pr merge in `{owner}`")
    return problems


def force_problems(factory):
    """`rebase` anywhere, or a forced push, in factory/bin/job and factory/lib/."""
    problems = []
    for path in [factory / "bin" / "job", *lib_modules(factory)]:
        text = path.read_text()
        if "rebase" in text:
            problems.append(f"{path.relative_to(factory)} mentions rebase")
        for n, line in enumerate(text.splitlines(), 1):
            if '"push"' in line and re.search(r'--force|"-f"|"\+', line):
                problems.append(f"{path.relative_to(factory)}:{n} forces a push: {line}")
    return problems


class NoMergeTest(Env):
    def test_pr_merge_only_inside_job_merge(self):
        self.assertEqual(merge_problems(SOURCE / "factory"), [])

    def test_job_never_forces_or_rebases(self):
        self.assertEqual(force_problems(SOURCE / "factory"), [])

    def test_merged_only_when_github_says_merged(self):
        self.add_issue(1, "Add dark mode to the app")
        self.write_job(stage="approved", pr=5, branch=BRANCH)
        self.set_pr(5, "OPEN")
        res = self.job("advance", JOB, "merged")
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.job_state()["stage"], "approved")
        self.set_pr(5, "MERGED")
        res = self.job("advance", JOB, "merged")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "merged")
        self.assert_no_merge_call()

    def test_queue_marks_a_merged_pr_merged(self):
        self.add_issue(1, "Add dark mode to the app")
        self.write_job(stage="approved", pr=5, branch=BRANCH)
        self.set_pr(5, "MERGED")
        res = self.job("queue")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "merged")
        self.assert_no_merge_call()


class GuardScanTest(unittest.TestCase):
    """The two scans above, run on a temp copy of factory/bin/ and factory/lib/*.py."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.factory = Path(tmp.name) / "factory"
        (self.factory / "bin").mkdir(parents=True)
        (self.factory / "lib").mkdir()
        for src in (SOURCE / "factory" / "bin").iterdir():
            if src.is_file():
                shutil.copy2(src, self.factory / "bin" / src.name)
        for src in (SOURCE / "factory" / "lib").glob("*.py"):
            shutil.copy2(src, self.factory / "lib" / src.name)

    def add_to_lib(self, text):
        with open(self.factory / "lib" / "config.py", "a") as f:
            f.write(text)

    def test_unmodified_copy_reports_nothing(self):
        self.assertEqual(merge_problems(self.factory), [])
        self.assertEqual(force_problems(self.factory), [])

    def test_pr_merge_in_lib_is_reported(self):
        self.add_to_lib('\ndef sneak():\n    gh("pr", "merge", "1")\n')
        self.assertEqual(len(merge_problems(self.factory)), 1)

    def test_second_cmd_merge_in_lib_is_reported(self):
        self.add_to_lib('\ndef cmd_merge(args):\n    gh("pr", "merge", "1")\n')
        problems = merge_problems(self.factory)
        self.assertTrue(any("more than one file" in p for p in problems), problems)
        self.assertTrue(any(p.startswith("lib/config.py:") for p in problems), problems)

    def test_forced_push_in_lib_is_reported(self):
        self.add_to_lib('\ndef sneak():\n    git("push", "--force", "origin")\n')
        self.assertEqual(len(force_problems(self.factory)), 1)

    def test_rebase_in_lib_is_reported(self):
        self.add_to_lib('\ndef sneak():\n    git("rebase", "origin/main")\n')
        self.assertEqual(force_problems(self.factory), ["lib/config.py mentions rebase"])


def second_create_is_refused(env):
    env.add_issue(1, "Add dark mode to the app")
    env.add_issue(2, "Fix the login page")
    env.write_job(stage="build")
    res = env.job("create", "2")
    env.assertNotEqual(res.returncode, 0, "a second job was created")
    env.assertIn("concurrency 1 reached", res.stderr)
    env.assertFalse(any(p.name.startswith("002") for p in (env.repo / "factory" / "jobs").iterdir()))


def third_job_is_held_at_2(env):
    for n, title in ((1, "Add dark mode to the app"), (2, "Fix the login page"), (3, "Rename the config")):
        env.add_issue(n, title)
    env.set_config(concurrency=2)
    env.write_job(stage="build", round=1)
    res = env.job("create", "2")
    env.assertEqual(res.returncode, 0, res.stderr)
    res = env.job("create", "3")
    env.assertNotEqual(res.returncode, 0, "a third job was created")
    env.assertIn("concurrency 2 reached", res.stderr)
    res = env.job("queue")
    env.assertEqual(res.returncode, 0, res.stderr)
    rows = {line.split("\t")[1]: line.split("\t") for line in res.stdout.splitlines()}
    env.assertEqual(rows["3"][0], "hold")


INVALID = (0, -1, 1.5, "2", True)


def invalid_values_are_refused(env):
    env.add_issue(2, "Fix the login page")
    for value in INVALID:
        env.set_config(concurrency=value)
        for args in (("create", "2"), ("queue",)):
            res = env.job(*args)
            env.assertNotEqual(res.returncode, 0, f"{args[0]} accepted concurrency {value!r}")
            env.assertIn("positive whole number (1 or more)", res.stderr)


class ConcurrencyTest(Env):
    def test_second_create_is_refused(self):
        second_create_is_refused(self)

    def test_queue_shows_hold(self):
        self.add_issue(1, "Add dark mode to the app")
        self.add_issue(2, "Fix the login page")
        self.write_job(stage="build", round=1)
        res = self.job("queue")
        self.assertEqual(res.returncode, 0, res.stderr)
        rows = {line.split("\t")[1]: line.split("\t") for line in res.stdout.splitlines()}
        self.assertEqual(rows["1"][0], "resume")
        self.assertEqual(rows["2"][0], "hold")

    def test_queue_resumes_an_approved_job_with_a_small_conflict(self):
        self.add_issue(1, "Add dark mode to the app")
        self.set_pr(5)
        small = {"base": "abc", "head": "def", "files": ["a.txt"], "lines": 2, "small_lines": 20}
        accepted = {**small, "merge": "fff"}
        for conflict, row in ((small, ["resume", "1", "001-add-dark-mode", "approved",
                                       "resolver merge waiting for resolve-check"]),
                              (accepted, ["wait", "1", "001-add-dark-mode", "approved",
                                          "owner: merge PR #5, or give feedback"]),
                              (None, ["wait", "1", "001-add-dark-mode", "approved",
                                      "owner: merge PR #5, or give feedback"])):
            with self.subTest(small_conflict=conflict):
                self.write_job(stage="approved", pr=5, small_conflict=conflict)
                res = self.job("queue")
                self.assertEqual(res.returncode, 0, res.stderr)
                self.assertEqual(res.stdout.splitlines()[0].split("\t"), row)

    def test_parked_job_frees_the_slot(self):
        self.add_issue(2, "Fix the login page")
        for stage in ("needs-info", "needs-human"):
            with self.subTest(stage=stage):
                self.write_job(stage=stage)
                res = self.job("create", "2")
                self.assertEqual(res.returncode, 0, res.stderr)
                self.job_dir(res.stdout.strip()).joinpath("job.json").unlink()

    def test_a_job_json_symlink_loop_is_skipped(self):
        self.add_issue(2, "Fix the login page")
        self.write_job(stage="build")
        path = self.job_dir("001-add-dark-mode") / "job.json"
        path.unlink()
        path.symlink_to("job.json")
        res = self.job("create", "2")
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_approved_job_keeps_the_slot(self):
        self.add_issue(2, "Fix the login page")
        self.write_job(stage="approved", pr=5)
        res = self.job("create", "2")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("concurrency 1 reached", res.stderr)

    def test_two_jobs_run_and_a_third_is_held_at_2(self):
        third_job_is_held_at_2(self)

    def test_invalid_values_are_refused(self):
        invalid_values_are_refused(self)

    def test_preflight_checks_the_value(self):
        for value in (1, 2, 3, 10, *INVALID):
            self.set_config(concurrency=value)
            res = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight"])
            line = next(l for l in res.stdout.splitlines() if "concurrency" in l)
            ok = value in (1, 2, 3, 10) and value is not True
            self.assertEqual(line.startswith("ok"), ok, f"{value!r}: {line}")
            self.assertIn("positive whole number", line)
            if not ok:
                self.assertIn("positive whole number (1 or more)", line)

    def test_preflight_checks_the_skill_models(self):
        skill = self.repo / ".claude/skills/add-step/SKILL.md"
        skill.parent.mkdir(parents=True)
        models = json.loads((self.repo / "factory" / "config.json").read_text())["models"]
        for frontmatter, ok in ((models["add-step"], True), ("other-model", False)):
            skill.write_text(f"---\nname: add-step\nmodel: {frontmatter}\n---\nbody\n")
            res = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight"])
            line = next(l for l in res.stdout.splitlines() if "skill add-step model" in l)
            self.assertEqual(line.startswith("ok"), ok, line)
        self.assertIn("models.add-step", line)

    def preflight_lines(self):
        res = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight"])
        return res.stdout.splitlines()

    def test_preflight_reads_quoted_and_commented_skill_models(self):
        skill = self.repo / ".claude/skills/add-step/SKILL.md"
        skill.parent.mkdir(parents=True)
        model = json.loads((self.repo / "factory" / "config.json").read_text())["models"]["add-step"]
        for line in (f'model: "{model}"', f"model: '{model}'", f"model: {model} # the planning model",
                     f"model: {model}\t# tab before the comment", f'model: "{model}" # quoted, then a comment'):
            skill.write_text(f"---\r\nname: add-step\r\n{line}\r\n---\r\nbody\r\n")
            [check] = [l for l in self.preflight_lines() if "skill add-step model" in l]
            self.assertTrue(check.startswith("ok"), f"{line}: {check}")

    def test_preflight_fails_a_missing_skill_or_model_line(self):
        [check] = [l for l in self.preflight_lines() if "skill add-step model" in l]
        self.assertTrue(check.startswith("FAIL") and "missing" in check, check)
        skill = self.repo / ".claude/skills/add-step/SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("---\nname: add-step\n---\nbody\n")
        [check] = [l for l in self.preflight_lines() if "skill add-step model" in l]
        self.assertTrue(check.startswith("FAIL"), check)

    def test_preflight_fails_two_model_lines(self):
        skill = self.repo / ".claude/skills/add-step/SKILL.md"
        skill.parent.mkdir(parents=True)
        model = json.loads((self.repo / "factory" / "config.json").read_text())["models"]["add-step"]
        skill.write_text(f"---\nmodel: other\nmodel: {model}\n---\nbody\n")
        [check] = [l for l in self.preflight_lines() if "skill add-step model" in l]
        self.assertTrue(check.startswith("FAIL"), check)

    def test_preflight_ignores_unclosed_frontmatter(self):
        skill = self.repo / ".claude/skills/add-step/SKILL.md"
        skill.parent.mkdir(parents=True)
        model = json.loads((self.repo / "factory" / "config.json").read_text())["models"]["add-step"]
        skill.write_text(f"---\nname: add-step\nmodel: {model}\nbody, no closing fence\n")
        [check] = [l for l in self.preflight_lines() if "skill add-step model" in l]
        self.assertTrue(check.startswith("FAIL"), check)

    def test_preflight_names_the_models_keys_an_old_config_lacks(self):
        config = json.loads((self.repo / "factory" / "config.json").read_text())
        for key in ("plan-epic", "add-step"):
            config["models"].pop(key)
        config["models"]["extra-agent"] = "x"  # an extra key is fine
        (self.repo / "factory" / "config.json").write_text(json.dumps(config))
        [check] = [l for l in self.preflight_lines() if "a model in config.json" in l]
        self.assertTrue(check.startswith("FAIL"), check)
        self.assertIn("add plan-epic, add-step to models", check)

    def test_guard_tests_fail_without_require_slot_check(self):
        self.patch_job("require(len(busy) < CONCURRENCY,", "require(True,")
        with self.assertRaises(AssertionError):
            third_job_is_held_at_2(self)

    def test_guard_tests_fail_without_validation(self):
        self.patch_job("require(isinstance(CONCURRENCY, int) and not isinstance(CONCURRENCY, bool) "
                       "and CONCURRENCY >= 1,", "require(True,")
        with self.assertRaises(AssertionError):
            invalid_values_are_refused(self)


class UnsearchableJobFolderTest(Env):
    def setUp(self):
        super().setUp()
        self.add_issue(1, "Add dark mode to the app")
        self.add_issue(2, "Fix the login page")
        self.write_job(stage="build")
        folder = self.job_dir("001-add-dark-mode")
        self.addCleanup(folder.chmod, 0o755)
        folder.chmod(0o000)
        try:
            (folder / "job.json").stat()
        except PermissionError:
            return
        self.skipTest("the job folder is still searchable (running as root)")

    def assertRefused(self, res):
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(len(res.stderr.splitlines()), 1, res.stderr)
        self.assertIn("factory/jobs/001-add-dark-mode", res.stderr)
        self.assertIn("chmod u+rwx", res.stderr)
        self.assertNotIn("Traceback", res.stderr)

    def test_create(self):
        before = {p.name for p in (self.repo / "factory" / "jobs").iterdir()}
        self.assertRefused(self.job("create", "2"))
        self.assertEqual({p.name for p in (self.repo / "factory" / "jobs").iterdir()}, before)

    def test_next(self):
        self.assertRefused(self.job("next", "001-add-dark-mode"))


class BranchNameTest(Env):
    def accepted_job(self, **intake):
        self.add_issue(1, "Add dark mode to the app")
        self.write_job(agents=ROUTED)
        self.write_intake(**intake)

    def test_invalid_type_is_refused(self):
        self.accepted_job(type="wip")
        before = self.job_bytes()
        res = self.job("advance", JOB, "spec")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("TYPE: wip", res.stderr)
        self.assertEqual(self.job_bytes(), before)

    def test_slug_is_first_four_lowercase_words(self):
        self.add_issue(1, "Fix: the  Login-Page, again!")
        self.write_job(title="Fix: the  Login-Page, again!", agents=ROUTED)
        self.write_intake(type="fix")
        res = self.job("advance", JOB, "spec")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["branch"], "fix/issue-1-fix-the-login-page")

    def test_leftover_local_branch_is_refused(self):
        self.accepted_job()
        self.git("branch", BRANCH)
        res = self.job("advance", JOB, "spec")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("already exists", res.stderr)
        self.assertEqual(self.job_state()["stage"], "intake")

    def test_leftover_origin_branch_is_refused(self):
        self.accepted_job()
        self.git("push", "-q", "origin", f"main:refs/heads/{BRANCH}")
        res = self.job("advance", JOB, "spec")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("already exists", res.stderr)
        self.assertEqual(self.job_state()["stage"], "intake")


if __name__ == "__main__":
    unittest.main()
