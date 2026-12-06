import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REAL = Path(__file__).resolve().parents[1]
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
        subprocess.run(["git", "init", "-q", str(self.target)], check=True)

    def set_manifest(self, files):
        (self.src / "manifest.json").write_text(json.dumps({"files": files}))

    def run_sf(self, *args):
        return subprocess.run([sys.executable, str(self.src / "bin/software-factory"), *map(str, args)],
                              capture_output=True, text=True)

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
        self.assertIn("dropped .claude/agents/x.md", res.stdout)
        self.assertTrue((self.target / ".claude/agents/x.md").exists())
        self.assertEqual((self.target / "factory/new.md").read_text(), "new\n")
        self.assertEqual((self.target / "factory/project.md").read_text(), "mine\n")
        self.assertIn("factory/new.md", self.record()["files"])
        self.assertNotIn(".claude/agents/x.md", self.record()["files"])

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
            subprocess.run(["git", "-C", str(self.target), "add", "-f", rel], check=True)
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


if __name__ == "__main__":
    unittest.main()
