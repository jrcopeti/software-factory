import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.git_env import clean_env

REAL = Path(__file__).resolve().parents[1]
REPO_URL = "https://github.com/jrcopeti/software-factory"
FAKE_GIT = """#!/bin/bash
echo "$@" >> "$FAKE_LOG"
if [ "$1" = "ls-remote" ]; then
  [ -n "$FAKE_LS_FAIL" ] && exit 1
  printf '%s' "$FAKE_LS_OUT"
  exit 0
fi
[ "$3" = "check-ignore" ] && [ -n "$FAKE_IGNORE_FAIL" ] && echo "fatal: fake reason" >&2 && exit 128
exec "$REAL_GIT" "$@"
"""
TAGS = "a\trefs/tags/v0.1.3\nb\trefs/tags/v0.2.0\nc\trefs/tags/v0.2.0^{}\nd\trefs/tags/v1.0.0-rc1\ne\trefs/tags/latest\n"
PREFLIGHT_STUB = "#!/usr/bin/env python3\nprint('preflight: ready')\n"


def tree(root):
    return {str(p.relative_to(root)): (p.read_bytes() if p.is_file() else None)
            for p in sorted(root.rglob("*")) if ".git" not in p.relative_to(root).parts}


class InstallerTest(unittest.TestCase):
    def setUp(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        self.src = tmp / "src"
        (self.src / "bin").mkdir(parents=True)
        shutil.copy2(REAL / "bin/software-factory", self.src / "bin/software-factory")
        shutil.copytree(REAL / "templates", self.src / "templates")
        self.files = ["factory/bin/preflight", "factory/conventions.md", ".claude/agents/x.md"]
        for rel in self.files:
            p = self.src / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(PREFLIGHT_STUB if rel.endswith("preflight") else f"core {rel}\n")
        (self.src / "factory/bin/preflight").chmod(0o755)
        self.set_manifest(self.files)
        self.target = tmp / "target"
        self.target.mkdir()
        (tmp / "gitconfig").write_text("")
        (tmp / "xdg").mkdir()
        # keeps the developer's own git config and global ignore file out of every run
        self.env = clean_env(GIT_CONFIG_GLOBAL=str(tmp / "gitconfig"), GIT_CONFIG_NOSYSTEM="1",
                             XDG_CONFIG_HOME=str(tmp / "xdg"))
        subprocess.run(["git", "init", "-q", str(self.target)], check=True, env=self.env)

    def set_manifest(self, files):
        (self.src / "manifest.json").write_text(json.dumps({"files": files}))

    def run_sf(self, *args, src=None):
        return subprocess.run([sys.executable, str((src or self.src) / "bin/software-factory"), *map(str, args)],
                              capture_output=True, text=True, env=self.env)

    def install(self):
        res = self.run_sf("install", self.target, "--yes")
        self.assertEqual(res.returncode, 0, res.stderr)

    def record(self):
        return json.loads((self.target / "factory/installed.json").read_text())

    def test_dry_run_writes_nothing(self):
        before = tree(self.target)
        res = self.run_sf("install", self.target)
        self.assertEqual(res.returncode, 0, res.stderr)
        for rel in self.files:
            self.assertIn(rel, res.stdout)
        self.assertIn("--yes", res.stdout)
        self.assertEqual(tree(self.target), before)
        self.assertFalse((self.target / "factory").exists())

    def test_bad_arguments_print_usage(self):
        for args in ([], ["install"], ["bogus", "x"], ["install", "--yes"]):
            res = self.run_sf(*args)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("Usage", res.stderr)

    def test_install_yes(self):
        self.install()
        for rel in self.files:
            self.assertEqual((self.target / rel).read_bytes(), (self.src / rel).read_bytes())
        for name in ("project.md", "config.json", "checks.sh"):
            self.assertEqual((self.target / "factory" / name).read_bytes(),
                             (self.src / "templates" / name).read_bytes())
        rec = self.record()
        self.assertTrue(rec["version"])
        self.assertEqual(set(rec["files"]), set(self.files))
        for rel, h in rec["files"].items():
            self.assertEqual(h, hashlib.sha256((self.target / rel).read_bytes()).hexdigest())
        self.assertTrue((self.target / "factory/bin/preflight").stat().st_mode & 0o100)

    def test_install_keeps_custom_profile(self):
        (self.target / "factory").mkdir()
        (self.target / "factory/project.md").write_text("mine\n")
        res = self.run_sf("install", self.target, "--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual((self.target / "factory/project.md").read_text(), "mine\n")
        self.assertRegex(res.stdout, r"keep factory/project\.md")

    def test_install_refuses_non_git_and_installed(self):
        plain = self.target.parent / "plain"
        plain.mkdir()
        res = self.run_sf("install", plain, "--yes")
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(list(plain.iterdir()), [])
        self.install()
        before = tree(self.target)
        res = self.run_sf("install", self.target, "--yes")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("update", res.stderr)
        self.assertEqual(tree(self.target), before)

    def test_update_refuses_edited_or_missing(self):
        for change in ("edit", "delete"):
            self.install() if not (self.target / "factory/installed.json").exists() else None
            victim = self.target / "factory/conventions.md"
            if change == "edit":
                victim.write_text("edited\n")
            else:
                victim.unlink()
            before = tree(self.target)
            res = self.run_sf("update", self.target, "--yes")
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("factory/conventions.md", res.stdout)
            self.assertEqual(tree(self.target), before)
            shutil.copyfile(self.src / "factory/conventions.md", victim)

    def test_update_without_record_points_to_install(self):
        res = self.run_sf("update", self.target, "--yes")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("install", res.stderr)

    def test_update(self):
        self.install()
        (self.target / "factory/project.md").write_text("mine\n")
        (self.src / "factory/new.md").write_text("new\n")
        self.set_manifest([f for f in self.files if f != ".claude/agents/x.md"] + ["factory/new.md"])
        before = tree(self.target)
        res = self.run_sf("update", self.target)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(tree(self.target), before)
        res = self.run_sf("update", self.target, "--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("remove .claude/agents/x.md", res.stdout)
        self.assertFalse((self.target / ".claude/agents/x.md").exists())
        self.assertEqual((self.target / "factory/new.md").read_text(), "new\n")
        self.assertEqual((self.target / "factory/project.md").read_text(), "mine\n")
        self.assertIn("factory/new.md", self.record()["files"])
        self.assertNotIn(".claude/agents/x.md", self.record()["files"])

    def add_old_skill(self):
        old = [".claude/skills/old/SKILL.md", ".claude/skills/old/scripts/s.py"]
        for rel in old:
            (self.src / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.src / rel).write_text(f"core {rel}\n")
        self.set_manifest(self.files + old)
        self.install()
        self.set_manifest([f for f in self.files if f != ".claude/agents/x.md"])
        return old + [".claude/agents/x.md"]

    def test_update_removes_dropped_files_and_empty_folders(self):
        dropped = self.add_old_skill()
        before = tree(self.target)
        res = self.run_sf("update", self.target)
        self.assertEqual(res.returncode, 0, res.stderr)
        for rel in dropped:
            self.assertIn(f"would remove {rel}", res.stdout)
        self.assertEqual(tree(self.target), before)
        res = self.run_sf("update", self.target, "--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        for rel in dropped:
            self.assertIn(f"remove {rel}", res.stdout)
            self.assertNotIn(rel, self.record()["files"])
        self.assertFalse((self.target / ".claude/skills/old").exists())
        self.assertFalse((self.target / ".claude/agents").exists())
        self.assertTrue((self.target / ".claude/skills").is_dir())
        self.assertTrue((self.target / ".claude").is_dir())

    def test_update_moves_the_bin_modules_into_lib(self):
        old = ["factory/bin/checkskey.py", "factory/bin/leakcheck.py"]
        for rel in old:
            (self.src / rel).write_text(f"module {Path(rel).name}\n")
        self.set_manifest(self.files + old)
        self.install()
        real = json.loads((REAL / "manifest.json").read_text())["files"]
        self.assertEqual([f for f in real if fnmatch.fnmatch(f, "factory/bin/*.py")], [])
        lib = [f for f in real if f.startswith("factory/lib/")]
        for rel in lib:
            (self.src / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.src / rel).write_text(f"module {Path(rel).name}\n")
        for rel in old:
            (self.src / rel).unlink()
        self.set_manifest(self.files + lib)
        res = self.run_sf("update", self.target, "--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        for name in ("checkskey.py", "leakcheck.py"):
            self.assertTrue((self.target / "factory/lib" / name).is_file(), name)
            self.assertFalse((self.target / "factory/bin" / name).exists(), name)
        files = self.record()["files"]
        for rel in lib:
            self.assertIn(rel, files)
        for rel in old:
            self.assertNotIn(rel, files)

    def test_update_keeps_folder_with_a_user_file(self):
        self.add_old_skill()
        mine = self.target / ".claude/skills/old/scripts/mine.txt"
        mine.write_text("mine\n")
        res = self.run_sf("update", self.target, "--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse((self.target / ".claude/skills/old/scripts/s.py").exists())
        self.assertFalse((self.target / ".claude/skills/old/SKILL.md").exists())
        self.assertEqual(mine.read_text(), "mine\n")

    def test_update_edited_core_file_blocks_removal(self):
        self.add_old_skill()
        (self.target / "factory/conventions.md").write_text("edited\n")
        before = tree(self.target)
        res = self.run_sf("update", self.target, "--yes")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("factory/conventions.md", res.stdout)
        self.assertEqual(tree(self.target), before)
        self.assertTrue((self.target / ".claude/agents/x.md").exists())

    def test_update_unwritable_dropped_folder_changes_nothing(self):
        self.install()
        self.set_manifest([f for f in self.files if f != ".claude/agents/x.md"])
        (self.src / "factory/conventions.md").write_text("v2\n")
        folder = self.target / ".claude/agents"
        before = tree(self.target)
        folder.chmod(0o555)
        try:
            res = self.run_sf("update", self.target, "--yes")
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("nothing changed", res.stderr)
            self.assertEqual(tree(self.target), before)
        finally:
            folder.chmod(0o755)

    def test_update_unwritable_grandparent_still_completes(self):
        self.add_old_skill()
        (self.src / "factory/conventions.md").write_text("v2\n")
        self.set_manifest([f for f in self.files if f != ".claude/agents/x.md"]
                          + [".claude/skills/old/SKILL.md"])
        folder = self.target / ".claude/skills/old"
        folder.chmod(0o555)
        try:
            res = self.run_sf("update", self.target, "--yes")
        finally:
            folder.chmod(0o755)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse((folder / "scripts/s.py").exists())
        self.assertNotIn(".claude/skills/old/scripts/s.py", self.record()["files"])
        self.assertEqual(self.run_sf("update", self.target, "--yes").returncode, 0)

    def test_doctor(self):
        self.install()
        res = self.run_sf("doctor", self.target)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("version:", res.stdout)
        self.assertIn("preflight: ready", res.stdout)
        (self.target / "factory/conventions.md").write_text("edited\n")
        res = self.run_sf("doctor", self.target)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("factory/conventions.md", res.stdout)
        (self.src / "factory/conventions.md").write_text("x")  # irrelevant to the target
        shutil.copyfile(self.src / "factory/conventions.md", self.target / "factory/conventions.md")
        (self.target / "factory/config.json").unlink()
        res = self.run_sf("doctor", self.target)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("factory/config.json", res.stdout)

    def test_late_symlink_refused_before_any_write(self):
        (self.target / "factory/bin").mkdir(parents=True)
        (self.target / "factory/bin/preflight").symlink_to(self.target.parent / "o")
        for args in ([], ["--yes"]):
            res = self.run_sf("install", self.target, *args)
            self.assertNotEqual(res.returncode, 0)
        self.assertFalse((self.target / "factory/conventions.md").exists())
        self.assertFalse((self.target / "factory/installed.json").exists())

    def test_install_refuses_to_overwrite_differing_file(self):
        (self.target / "factory").mkdir()
        (self.target / "factory/conventions.md").write_text("mine\n")
        res = self.run_sf("install", self.target, "--yes")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("factory/conventions.md", res.stdout)
        self.assertEqual((self.target / "factory/conventions.md").read_text(), "mine\n")
        self.assertFalse((self.target / "factory/installed.json").exists())

    def test_file_where_directory_needed_is_refused(self):
        (self.target / "factory").write_text("hi\n")
        for args in ([], ["--yes"]):
            res = self.run_sf("install", self.target, *args)
            self.assertNotEqual(res.returncode, 0)
            self.assertNotIn("Traceback", res.stderr)
        self.assertFalse((self.target / "conventions.md").exists())
        self.assertFalse((self.target / ".claude").exists())

    def test_malformed_record(self):
        (self.target / "factory").mkdir()
        (self.target / "factory/installed.json").write_text("[]")
        self.assertNotEqual(self.run_sf("update", self.target, "--yes").returncode, 0)
        res = self.run_sf("doctor", self.target)
        self.assertNotEqual(res.returncode, 0)
        self.assertNotIn("Traceback", res.stderr)
        self.assertIn("not valid", res.stdout)

    def test_unsafe_manifest_path_is_refused(self):
        self.set_manifest(["../evil"])
        res = self.run_sf("install", self.target, "--yes")
        self.assertNotEqual(res.returncode, 0)
        self.assertFalse((self.target / "factory").exists())

    def test_symlink_out_of_target_is_refused(self):
        outside = self.target.parent / "outside"
        outside.mkdir()
        (self.target / "factory").symlink_to(outside)
        res = self.run_sf("install", self.target, "--yes")
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(list(outside.iterdir()), [])

    def gi(self):
        return self.target / ".gitignore"

    def test_gitignore_created(self):
        self.install()
        self.assertEqual(self.gi().read_text(), "/factory/jobs/\n/.worktrees/\n")

    def test_gitignore_keeps_other_lines_and_appends_missing(self):
        self.gi().write_text("node_modules\n/factory/jobs/\n")
        self.install()
        self.assertEqual(self.gi().read_text(), "node_modules\n/factory/jobs/\n/.worktrees/\n")

    def test_gitignore_variants_not_duplicated(self):
        self.gi().write_text("  factory/jobs  \n\t/.worktrees\n")
        self.install()
        self.assertEqual(self.gi().read_text(), "  factory/jobs  \n\t/.worktrees\n")
        self.gi().write_text("/factory/jobs\n.worktrees/\n")
        res = self.run_sf("update", self.target, "--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.gi().read_text(), "/factory/jobs\n.worktrees/\n")

    def test_gitignore_without_final_newline(self):
        self.gi().write_text("node_modules")
        self.install()
        self.assertEqual(self.gi().read_text(), "node_modules\n/factory/jobs/\n/.worktrees/\n")

    def test_gitignore_directory_stops_install(self):
        self.gi().mkdir()
        before = tree(self.target)
        res = self.run_sf("install", self.target, "--yes")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn(".gitignore", res.stderr)
        self.assertEqual(tree(self.target), before)

    def test_update_adds_lines(self):
        self.install()
        self.gi().write_text("node_modules\n")
        res = self.run_sf("update", self.target, "--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.gi().read_text(), "node_modules\n/factory/jobs/\n/.worktrees/\n")

    def test_update_drift_leaves_gitignore(self):
        self.install()
        self.gi().unlink()
        (self.target / self.files[1]).write_text("edited\n")
        before = tree(self.target)
        res = self.run_sf("update", self.target, "--yes")
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(tree(self.target), before)
        self.assertFalse(self.gi().exists())

    def test_update_gitignore_directory_stops(self):
        self.install()
        self.gi().unlink()
        self.gi().mkdir()
        before = tree(self.target)
        res = self.run_sf("update", self.target, "--yes")
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(tree(self.target), before)

    def test_dry_run_mentions_gitignore(self):
        before = tree(self.target)
        res = self.run_sf("install", self.target)
        self.assertIn(".gitignore", res.stdout)
        self.assertEqual(tree(self.target), before)
        self.install()
        self.gi().write_text("")
        before = tree(self.target)
        res = self.run_sf("update", self.target)
        self.assertIn(".gitignore", res.stdout)
        self.assertEqual(tree(self.target), before)

    def test_second_runs_change_nothing(self):
        self.install()
        first = self.gi().read_bytes()
        for _ in range(2):
            res = self.run_sf("update", self.target, "--yes")
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(self.gi().read_bytes(), first)

    def test_doctor_flags_missing_line(self):
        self.install()
        self.gi().write_text("/factory/jobs/\n")
        before = tree(self.target)
        res = self.run_sf("doctor", self.target)
        self.assertEqual(res.returncode, 1)
        self.assertIn("problem: .gitignore lacks /.worktrees/", res.stdout)
        self.assertEqual(tree(self.target), before)

    def test_doctor_flags_tracked_files(self):
        self.install()
        for rel in ("factory/jobs/a/x.txt", ".worktrees/w/y.txt"):
            (self.target / rel).parent.mkdir(parents=True)
            (self.target / rel).write_text("x\n")
            subprocess.run(["git", "-C", str(self.target), "add", "-f", rel], check=True, env=self.env)
        before = tree(self.target)
        res = self.run_sf("doctor", self.target)
        self.assertEqual(res.returncode, 1)
        self.assertIn("git rm -r --cached factory/jobs", res.stdout)
        self.assertIn("git rm -r --cached .worktrees", res.stdout)
        self.assertIn("no job is running", res.stdout)
        self.assertIn("deletes those files in other clones", res.stdout)
        self.assertEqual(tree(self.target), before)

    def test_doctor_clean_gitignore(self):
        self.install()
        res = self.run_sf("doctor", self.target)
        self.assertNotIn(".gitignore", res.stdout)
        self.assertNotIn("tracked", res.stdout)

    def test_doctor_gitignore_directory(self):
        self.install()
        self.gi().unlink()
        self.gi().mkdir()
        res = self.run_sf("doctor", self.target)
        self.assertEqual(res.returncode, 1)
        self.assertNotIn("Traceback", res.stderr)
        self.assertIn("not a regular file", res.stdout)

    def fake_git(self):
        bindir = self.src.parent / "fakebin"
        bindir.mkdir()
        (bindir / "git").write_text(FAKE_GIT)
        (bindir / "git").chmod(0o755)
        self.log = self.src.parent / "git.log"
        self.log.write_text("")
        self.env = {**self.env, "PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}",
                    "REAL_GIT": shutil.which("git"), "FAKE_LOG": str(self.log), "FAKE_LS_OUT": TAGS}

    def run_fake(self, *args):
        return subprocess.run([sys.executable, str(self.src / "bin/software-factory"), *map(str, args)],
                              capture_output=True, text=True, env=self.env)

    def set_version(self, version):
        rec = self.record()
        rec["version"] = version
        (self.target / "factory/installed.json").write_text(json.dumps(rec))

    def check(self, version, out=None, fail=False, record=True):
        self.install()
        self.fake_git()
        if record:
            self.set_version(version)
        else:
            (self.target / "factory/installed.json").unlink()
        if out is not None:
            self.env["FAKE_LS_OUT"] = out
        if fail:
            self.env["FAKE_LS_FAIL"] = "1"
        plain = self.run_fake("doctor", self.target)
        res = self.run_fake("doctor", self.target, "--check-update")
        self.assertEqual(res.returncode, plain.returncode, res.stdout)
        return res

    def test_newer_tag(self):
        self.assertIn("update available: v0.1.3 -> v0.2.0\n", self.check("v0.1.3").stdout)

    def test_same_tag(self):
        self.assertIn("up to date: v0.2.0\n", self.check("v0.2.0").stdout)

    def test_installed_newer_than_latest(self):
        self.assertIn("up to date: v0.3.0\n", self.check("v0.3.0").stdout)

    def test_semver_not_string_order(self):
        out = "a\trefs/tags/v0.10.0\nb\trefs/tags/v0.9.0\n"
        self.assertIn("update available: v0.9.0 -> v0.10.0\n", self.check("v0.9.0", out).stdout)

    def test_lookup_fails(self):
        self.assertIn("could not check for an update", self.check("v0.1.3", fail=True).stdout)

    def test_no_semver_tag(self):
        out = "a\trefs/tags/v1.0.0-rc1\nb\trefs/tags/latest\nc\trefs/tags/v1.0.0^{}\n"
        self.assertIn("could not check for an update", self.check("v0.1.3", out).stdout)

    def test_undecodable_output(self):
        self.install()
        self.fake_git()
        self.set_version("v0.1.3")
        self.env["FAKE_LS_OUT"] = "a\trefs/tags/v0.2.0\nb\trefs/tags/\udcff\udcfe\n"
        res = self.run_fake("doctor", self.target, "--check-update")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("update available: v0.1.3 -> v0.2.0", res.stdout)

    def test_huge_version_numbers(self):
        out = "a\trefs/tags/v1.0." + "9" * 5000 + "\nb\trefs/tags/v0.2.0\n"
        res = self.check("v1.0." + "9" * 5000, out)
        self.assertIn("latest release: v0.2.0; cannot compare it with the installed version", res.stdout)

    def test_cannot_compare_commit_hash(self):
        res = self.check("abc1234")
        self.assertIn("latest release: v0.2.0; cannot compare it with the installed version", res.stdout)

    def test_cannot_compare_unknown(self):
        res = self.check("unknown")
        self.assertIn("latest release: v0.2.0; cannot compare it with the installed version", res.stdout)

    def test_cannot_compare_missing_record(self):
        res = self.check(None, record=False)
        self.assertEqual(res.returncode, 1)
        self.assertIn("latest release: v0.2.0; cannot compare it with the installed version", res.stdout)

    def test_flag_before_target(self):
        self.install()
        self.fake_git()
        self.set_version("v0.2.0")
        res = self.run_fake("doctor", "--check-update", self.target)
        self.assertIn("up to date: v0.2.0", res.stdout)

    def test_only_the_flag_goes_online(self):
        self.install()
        self.fake_git()
        self.run_fake("doctor", self.target)
        self.assertNotIn("ls-remote", self.log.read_text())
        self.run_fake("doctor", self.target, "--check-update")
        calls = [x for x in self.log.read_text().splitlines() if "ls-remote" in x]
        self.assertEqual(len(calls), 1)
        self.assertIn("--tags", calls[0])
        self.assertIn(REPO_URL, calls[0])

    def test_flag_only_for_doctor(self):
        for cmd in ("install", "update"):
            res = self.run_sf(cmd, self.target, "--check-update")
            self.assertEqual(res.returncode, 2)
            self.assertIn("Usage", res.stderr)
            self.assertIn("--check-update", res.stderr)

    def git(self, *args, cwd=None):
        subprocess.run(["git", "-C", str(cwd or self.target), "-c", "user.name=t", "-c", "user.email=t@example.com",
                        *args], check=True, capture_output=True, env=self.env)

    def add_lib(self):
        rel = "factory/lib/config.py"
        (self.src / rel).parent.mkdir(parents=True)
        (self.src / rel).write_text("core\n")
        self.files = [*self.files, rel]
        self.set_manifest(self.files)

    def ignored(self, res):
        return [l for l in res.stdout.splitlines() if l.startswith("ignored: ")]

    def unignore(self, res):
        """The ! lines the installer printed."""
        return [l.strip() for l in res.stdout.splitlines() if l.strip().startswith("!")]

    def append_ignores(self, lines):
        old = self.gi().read_text() if self.gi().exists() else ""
        self.gi().write_text(old + "".join(l + "\n" for l in lines))

    def assert_refused(self, cmd, ignored, *texts):
        """cmd refuses with these ignored: lines, in the dry run and with --yes, and writes nothing."""
        before = tree(self.target)
        for flags in ([], ["--yes"]):
            res = self.run_sf(cmd, self.target, *flags)
            self.assertEqual(res.returncode, 1, res.stdout)
            self.assertEqual(self.ignored(res), ignored)
            self.assertIn("nothing changed", res.stderr)
            for text in texts:
                self.assertIn(text, res.stdout)
            self.assertNotRegex(res.stdout, r"(?m)^(copy|add|update|keep|append) ")
            self.assertEqual(tree(self.target), before)
        return res

    def check_folder_rule(self, rule, rel):
        ignored = [f"ignored: {rel} (.gitignore:1: {rule})"]
        fix = f"Add these lines at the end of .gitignore:\n  !/{Path(rel).parent}/\n"
        self.gi().write_text(f"{rule}\n")
        self.assert_refused("install", ignored, fix)
        self.gi().unlink()
        self.install()
        self.gi().write_text(f"{rule}\n")
        self.assert_refused("update", ignored, fix)

    def test_ignored_lib_is_refused(self):
        self.add_lib()
        self.check_folder_rule("lib/", "factory/lib/config.py")

    def test_ignored_bin_is_refused(self):
        self.check_folder_rule("bin/", "factory/bin/preflight")

    def check_fix_survives_a_clone(self, rule):
        self.gi().write_text(f"{rule}\n")
        res = self.run_sf("install", self.target, src=REAL)
        self.assertEqual(res.returncode, 1, res.stderr)
        lines = self.unignore(res)
        self.append_ignores(lines)
        res = self.run_sf("install", self.target, "--yes", src=REAL)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.git("add", ".")
        self.git("commit", "-q", "-m", "chore: install")
        clone = self.target.parent / "clone"
        self.git("clone", "-q", str(self.target), str(clone))
        res = subprocess.run([sys.executable, str(clone / "factory/bin/job"), "summary"], cwd=clone,
                             capture_output=True, text=True, env=self.env)
        self.assertEqual(res.returncode, 0, res.stderr)
        return lines

    def test_folder_fix_survives_a_clone(self):
        self.assertEqual(self.check_fix_survives_a_clone("lib/"), ["!/factory/lib/"])

    def test_file_pattern_fix_survives_a_clone(self):
        self.assertEqual(sorted(self.check_fix_survives_a_clone("*.py")),
                         ["!/.claude/skills/add-step/scripts/*.py", "!/.claude/skills/plan-epic/scripts/*.py",
                          "!/factory/lib/*.py", "!/factory/lib/stages/*.py"])

    def test_rules_no_line_can_override_are_named_for_removal(self):
        for rule in ("factory/", "/factory/bin/", "factory/*", "**/preflight", "f*"):
            with self.subTest(rule=rule):
                self.gi().write_text(f"{rule}\n")
                res = self.run_sf("install", self.target)
                self.assert_refused("install", self.ignored(res),
                                    f"Remove this rule, or change it so it stops matching:\n  .gitignore:1: {rule}\n")
                self.assertIn(f"ignored: factory/bin/preflight (.gitignore:1: {rule})", self.ignored(res))
                self.assertEqual(self.unignore(res), [])

    def test_both_kinds_of_fix_print(self):
        self.gi().write_text("bin/\n.claude/\n")
        self.assert_refused("install", ["ignored: factory/bin/preflight (.gitignore:1: bin/)",
                                        "ignored: .claude/agents/x.md (.gitignore:2: .claude/)"],
                            "  !/factory/bin/\n", "  .gitignore:2: .claude/\n")

    def test_rule_that_matches_at_two_levels_gets_a_line_for_each(self):
        rel = ".claude/skills/add-step/scripts/next-number.py"
        (self.src / rel).parent.mkdir(parents=True)
        (self.src / rel).write_text("core\n")
        self.set_manifest([*self.files, rel])
        self.gi().write_text("*-*\n")
        res = self.assert_refused("install", [f"ignored: {rel} (.gitignore:1: *-*)"])
        self.append_ignores(self.unignore(res))
        self.install()

    def follow_fix(self):
        """Add the printed ! lines until the install passes or names only rules to remove. Returns the lines."""
        added = []
        while (res := self.run_sf("install", self.target, src=REAL)).returncode:
            lines = self.unignore(res)
            if not lines:
                self.assertIn("Remove this rule", res.stdout)
                break
            self.assertFalse(set(lines) & set(added), "a line already added is printed again")
            added += lines
            self.append_ignores(lines)
        return added

    def test_fix_never_repeats_when_git_and_fnmatch_differ(self):
        for ignorecase in ("true", "false"):
            self.git("config", "core.ignorecase", ignorecase)
            for rule in ("skill*", "SKILL*", "s*", "[A-Z]*", "*[^y]", "[^a-z]*", "[[:lower:]]*", "[\\a-z]*", "LIB/"):
                with self.subTest(rule=rule, ignorecase=ignorecase):
                    self.gi().write_text(f"{rule}\n")
                    self.follow_fix()

    def test_rule_to_remove_gets_no_lines_for_its_other_files(self):
        self.gi().write_text("s*\n")  # would give a line for scripts/sync-issues.py, but not for SKILL.md
        res = self.run_sf("install", self.target, src=REAL)
        self.assertIn("  .gitignore:1: s*\n", res.stdout)
        self.assertEqual(self.unignore(res), [])

    def test_rule_whose_file_line_would_unignore_runtime_files_is_named_for_removal(self):
        res = self.run_sf("install", self.target, "--yes", src=REAL)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        base = self.gi().read_text() + "__pycache__/\n"
        n = len(base.splitlines()) + 1
        for rule in ("*j*", "*b*", "_*", "*_*"):
            with self.subTest(rule=rule):
                self.gi().write_text(f"{base}{rule}\n")
                res = self.run_sf("update", self.target, src=REAL)
                self.assertEqual(res.returncode, 1, res.stdout)
                self.assertIn("Remove this rule, or change it so it stops matching:\n"
                              f"  .gitignore:{n}: {rule}\n", res.stdout)
                self.assertEqual(self.unignore(res), [])

    def test_rule_that_matches_jobs_in_another_folder_gets_a_line(self):
        self.gi().write_text("job*\n")  # /factory/bin/job* doesn't reach factory/jobs
        self.assertEqual(self.follow_fix(), ["!/factory/bin/job*"])
        self.assertEqual(self.run_sf("install", self.target, "--yes", src=REAL).returncode, 0)
        self.git("check-ignore", "factory/jobs/x")

    def test_character_class_rule_gets_a_line(self):
        self.gi().write_text("[Bb]in/\n")
        self.assertEqual(self.follow_fix(), ["!/factory/bin/"])

    def test_symlinked_gitignore_gets_the_rule_to_remove(self):
        self.add_lib()
        (self.target / ".git/info").mkdir(exist_ok=True)
        (self.target / ".git/info/exclude").write_text("lib/\n")
        (self.target / "shared").write_text("/x\n")
        self.gi().symlink_to("shared")
        res = self.assert_refused("install", ["ignored: factory/lib/config.py (.git/info/exclude:1: lib/)"],
                                  "Remove this rule, or change it so it stops matching:\n  .git/info/exclude:1: lib/\n")
        self.assertEqual(self.unignore(res), [])

    def test_tracked_file_in_an_ignored_folder_passes(self):
        self.add_lib()
        self.gi().write_text("lib/\n")
        rel = "factory/lib/config.py"
        (self.target / rel).parent.mkdir(parents=True)
        shutil.copyfile(self.src / rel, self.target / rel)
        self.git("add", "-f", rel)
        self.install()

    def test_failed_ignore_check_is_refused(self):
        self.fake_git()
        for cmd in ("install", "update"):
            with self.subTest(cmd=cmd):
                self.env["FAKE_IGNORE_FAIL"] = "1"
                res = self.assert_refused(cmd, [])
                self.assertIn("cannot check for ignored files", res.stderr)
                self.assertIn("fatal: fake reason", res.stderr)
            self.env["FAKE_IGNORE_FAIL"] = ""
            if cmd == "install":
                self.install()

    def test_negated_rule_passes(self):
        self.add_lib()
        for rules in ("lib/\n!/factory/lib/\n", "*.py\n!/factory/lib/*.py\n"):
            with self.subTest(rules=rules):
                self.gi().write_text(rules)
                self.install()
                shutil.rmtree(self.target / "factory")

    def check_outside_rule(self, source):
        self.add_lib()
        res = self.assert_refused("install", [f"ignored: factory/lib/config.py ({source}:1: lib/)"])
        self.append_ignores(self.unignore(res))
        self.install()

    def test_rule_in_info_exclude(self):
        exclude = self.target / ".git/info/exclude"
        exclude.parent.mkdir(exist_ok=True)
        exclude.write_text("lib/\n")
        self.check_outside_rule(".git/info/exclude")

    def test_rule_in_the_global_ignore_file(self):
        # named .gitignore, as many people name theirs: it must not count as a nested one
        path = self.target.parent / ".gitignore"
        path.write_text("lib/\n")
        self.git("config", "core.excludesFile", str(path))
        self.check_outside_rule(path)

    def test_rule_in_a_nested_gitignore(self):
        self.add_lib()
        (self.target / "factory").mkdir()
        (self.target / "factory/.gitignore").write_text("lib/\n")
        res = self.assert_refused("install", ["ignored: factory/lib/config.py (factory/.gitignore:1: lib/)"],
                                  "Remove this rule, or change it so it stops matching:\n  factory/.gitignore:1: lib/\n")
        self.assertEqual(self.unignore(res), [])

    def test_target_in_a_subfolder_of_the_repo(self):
        self.add_lib()
        top, self.target = self.target, self.target / "app"
        (self.target / "factory").mkdir(parents=True)
        for path, fixable in ((top / ".gitignore", True), (self.target / ".gitignore", True),
                              (self.target / "factory/.gitignore", False)):
            with self.subTest(path=path):
                path.write_text("lib/\n")
                res = self.assert_refused("install", [f"ignored: factory/lib/config.py ({path.relative_to(top)}:1: lib/)"])
                self.assertEqual(self.unignore(res), ["!/factory/lib/"] if fixable else [])
                if fixable:
                    self.append_ignores(self.unignore(res))
                    self.assertEqual(self.run_sf("install", self.target).returncode, 0)
                path.unlink()
                self.gi().unlink(missing_ok=True)

    def test_rule_that_ignores_the_target_itself(self):
        top, self.target = self.target, self.target / "lib"
        self.target.mkdir()
        self.install()
        self.git("add", "-f", ".")
        self.add_lib()
        (top / ".gitignore").write_text("lib/\n")
        res = self.assert_refused("update", ["ignored: factory/lib/config.py (.gitignore:1: lib/)"],
                                  "Remove this rule, or change it so it stops matching:\n  .gitignore:1: lib/\n")
        self.assertEqual(self.unignore(res), [])
        # the same rule in the target's own .gitignore doesn't reach the target's folder
        (top / ".gitignore").unlink()
        self.append_ignores(["lib/"])
        res = self.assert_refused("update", ["ignored: factory/lib/config.py (lib/.gitignore:3: lib/)"])
        self.assertEqual(self.unignore(res), ["!/factory/lib/"])
        self.append_ignores(self.unignore(res))
        self.assertEqual(self.run_sf("update", self.target, "--yes").returncode, 0)

    def test_doctor_flags_ignored_files(self):
        self.add_lib()
        self.install()
        self.append_ignores(["lib/"])
        before = tree(self.target)
        res = self.run_sf("doctor", self.target)
        self.assertEqual(res.returncode, 1)
        self.assertIn("problem: git ignores factory/lib/config.py (.gitignore:3: lib/)\n"
                      "Add these lines at the end of .gitignore:\n  !/factory/lib/\n", res.stdout)
        self.assertIn("doctor: 1 problem(s)", res.stdout)
        self.assertEqual(tree(self.target), before)

    def test_doctor_reports_a_failed_ignore_check(self):
        self.install()
        self.fake_git()
        self.env["FAKE_IGNORE_FAIL"] = "1"
        before = tree(self.target)
        res = self.run_sf("doctor", self.target)
        self.assertEqual(res.returncode, 1)
        self.assertIn("problem: cannot check for ignored files (git check-ignore failed)\n", res.stdout)
        self.assertIn("doctor: 1 problem(s)", res.stdout)
        self.assertEqual(tree(self.target), before)

    def test_repo_url_matches_install_sh(self):
        pat = r'^REPO_URL\s*=\s*"([^"]+)"'
        urls = [re.search(pat, (REAL / f).read_text(), re.M).group(1)
                for f in ("install.sh", "bin/software-factory")]
        self.assertEqual(urls[0], urls[1])
        self.assertEqual(urls[0], REPO_URL)


if __name__ == "__main__":
    unittest.main()
