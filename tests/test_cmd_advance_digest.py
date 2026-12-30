"""The digest that `job advance` and `job feedback` write at the start of a round, on a fake brain."""

import os
import re
import unittest

from tests.prompt_text import digest_line
from tests.stage_env import ADVERSARIAL_PASS, JOB, NextEnv

ROLES = ("builder", "prose-writer", "reviewer-code", "reviewer-spec", "reviewer-adversarial", "reviewer-mutant",
         "approver")
FILES = {"taste.md": "---\nsource: own\n---\n\nPrefer amber.\n", "rules/a.md": "Always cobalt.\n\n- one\n- two\n",
         "rules/b.md": "Never quartz.\n", "list.md": "An index.\n", "notes/n.md": "Live note.\n"}
APPLIES = "- `rules/a.md`: it applies.\n- `taste.md`: it applies,\n  to all of it.\n"
OTHERS = "- `rules/b.md`: it is about databases.\n"
NOTES = ("#### `notes/n.md`\nRoles: builder, reviewer-code, builder\n> First.\n>\n> ## Quoted\n\nRoles: builder\n> Second.\n"
         "\n#### notes/m.md\nRoles: approver, builder\n> Third.\n")


class DigestEnv(NextEnv):
    def setUp(self):
        super().setUp()
        self.brain = self.tmp / "mybrain"  # HOME is self.tmp, so this is ~/mybrain
        self.run_cmd(["git", "init", "-q", self.brain], cwd=self.tmp)
        self.commit(self.brain, FILES)
        self.pinned = self.git("rev-parse", "HEAD", cwd=self.brain)
        self.set_brain("~/mybrain")
        self.pin = {"commit": self.pinned, "files": ["taste.md", "rules/a.md", "rules/b.md", "list.md"],
                    "added": ["notes/n.md", "notes/m.md"]}
        self.digest = self.d / "digest.md"

    def set_brain(self, path):
        self.set_config(brain={"path": path, "rules": ["taste.md", "rules/*.md"], "index": "list.md"})

    def write_spec(self, applies=APPLIES, others=OTHERS, notes=NOTES):
        self.write("spec.md", "# Spec\n\n## Brain context\n### Rules that apply\n" + applies
                   + "\n### Not for this job\n" + others + "\n### Notes\n" + notes
                   + "\n## Requirements\n1. It works.\n\n## Files\napp.py\n\n## Docs brief\nnone\n\n"
                     "## Acceptance criteria\n1. [build] app.py works. Verify: run it\n")

    def in_spec(self, pin=None, **spec):
        self.at("spec", round=0, brain={**self.pin, **(pin or {})})
        self.write_spec(**spec)

    def advance(self):
        res = self.job("advance", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        return res

    def warnings(self, res):
        """The digest's own warnings, without the drift warning of `job advance`."""
        return [line for line in res.stderr.splitlines() if line.startswith("warn brain:") and "digest.md" in line]

    def sections(self):
        """The digest's `## ` sections, by name and in order, each without the blank lines around it."""
        parts = re.split(r"(?m)^## (.*)\n", self.digest.read_text())
        return dict(zip(parts[1::2], (p.strip("\n") for p in parts[2::2])))


class SpecToBuildTest(DigestEnv):
    def refused(self, *words, commit=None):
        """The move is refused for the owner, and it changed nothing."""
        before = self.job_bytes()
        res = self.job("advance", JOB, "build")
        self.assertNotEqual(res.returncode, 0)
        self.assertNotIn("Traceback", res.stderr)
        for word in (commit or self.pinned, "The owner must fix it", "delete the `brain` key from job.json", *words):
            self.assertIn(word, res.stderr)
        self.assertEqual(self.job_bytes(), before)
        self.assertEqual(sorted(p.name for p in self.d.iterdir()), [".lock", "job.json", "spec.md"])
        self.assert_next("build", "builder", f"<header> Build round 1. {digest_line('builder')}", advance=False)
        return res

    def test_the_whole_file_at_the_pins_version_after_the_brain_moved_on(self):
        self.in_spec()
        self.commit(self.brain, {"rules/a.md": "Always scarlet.\n", "taste.md": "Prefer jade.\n"})
        self.assertEqual(self.warnings(self.advance()), [])
        self.assertEqual(self.digest.read_text(), f"""DIGEST: brain {self.pinned[:7]}

## Every agent

### rules/a.md

{FILES["rules/a.md"]}
### taste.md

{FILES["taste.md"]}
## builder

### notes/n.md

> First.
>
> ## Quoted

> Second.

### notes/m.md

> Third.

## prose-writer

None.

## reviewer-code

### notes/n.md

> First.
>
> ## Quoted

## reviewer-spec

None.

## reviewer-adversarial

None.

## reviewer-mutant

None.

## approver

### notes/m.md

> Third.
""")
        self.assertNotIn("digest", str(self.job_state()))
        self.assertEqual(self.git("status", "--porcelain", cwd=self.brain), "")
        self.assertFalse((self.d / "digest.tmp").exists())

    def test_each_passage_is_under_every_role_it_names_and_no_other(self):
        self.pin["added"] = ["notes/n.md"]
        for i, role in enumerate(ROLES):
            named = {role, ROLES[(i + 2) % len(ROLES)]}
            with self.subTest(named=named):
                self.in_spec_again(notes=f"#### notes/n.md\nRoles: {', '.join(sorted(named))}\n> Passage.\n")
                self.advance()
                sections = self.sections()
                self.assertEqual(list(sections), ["Every agent", *ROLES])
                self.assertNotIn("Passage", sections["Every agent"])
                for other in ROLES:
                    self.assertEqual(sections[other], "\n### notes/n.md\n\n> Passage.".strip("\n") if other in named
                                     else "None.")

    def in_spec_again(self, **spec):
        """The job back in spec on the worktree it has, or in spec for the first time."""
        if self.d.exists():
            self.write_job(**{**self.job_state(), "stage": "spec", "round": 0, "brain": self.pin})
            self.write_spec(**spec)
        else:
            self.in_spec(**spec)

    def test_empty_sections_say_none(self):
        self.pin["added"] = []
        self.in_spec(applies="None.\n", others=APPLIES + OTHERS, notes="None.\n")
        self.advance()
        self.assertEqual(self.sections(), {name: "None." for name in ("Every agent", *ROLES)})

    def test_a_heading_in_a_rule_is_pushed_down_in_a_fence_too(self):
        self.commit(self.brain, {"rules/a.md": "# Title\n\n   ## builder\n    ## four spaces\n#tag\ntext ## not\n##\n"
                                              "###### six\n```\n## approver\n#!/bin/sh\n```\n> ## quoted\n#"})
        self.pin["commit"] = self.pinned = self.git("rev-parse", "HEAD", cwd=self.brain)
        self.in_spec()
        self.advance()
        text = self.digest.read_text()
        self.assertIn("### rules/a.md\n\n#### Title\n\n   ##### builder\n    ## four spaces\n#tag\ntext ## not\n#####\n"
                      "######### six\n```\n##### approver\n#!/bin/sh\n```\n> ## quoted\n####\n\n### taste.md\n", text)
        self.assertEqual(re.findall(r"(?m)^ {0,3}## .*$", text), [f"## {name}" for name in ("Every agent", *ROLES)])

    def test_a_heading_after_any_line_ending_is_pushed_down(self):
        (self.brain / "rules/a.md").write_bytes(b"one\r\n## builder\r\ntwo\r## approver\r\n")
        self.git("commit", "-qam", "endings", cwd=self.brain)
        self.pin["commit"] = self.git("rev-parse", "HEAD", cwd=self.brain)
        self.in_spec()
        self.advance()
        self.assertIn(b"one\r\n##### builder\r\ntwo\r##### approver\r\n", self.digest.read_bytes())

    def test_a_pinned_file_the_commit_lacks_is_read_live_with_one_warning(self):
        (self.brain / "rules/c.md").write_text("Only live.\n")
        self.pin["files"].append("rules/c.md")
        self.in_spec(applies=APPLIES + "- `rules/c.md`: new.\n")
        warnings = self.warnings(self.advance())
        self.assertEqual(len(warnings), 1, warnings)
        self.assertIn("rules/c.md", warnings[0])
        self.assertIn(self.pinned[:7], warnings[0])
        self.assertIn("### rules/c.md\n\nOnly live.\n", self.digest.read_text())

    def test_a_file_the_commit_holds_only_as_a_symlink_is_read_live(self):
        os.symlink("a.md", self.brain / "rules/c.md")
        self.git("add", ".", cwd=self.brain)
        self.git("commit", "-qm", "link", cwd=self.brain)
        self.pin["commit"] = self.git("rev-parse", "HEAD", cwd=self.brain)
        self.pin["files"].append("rules/c.md")
        (self.brain / "rules/c.md").unlink()
        (self.brain / "rules/c.md").write_text("A file now.\n")
        self.in_spec(applies=APPLIES + "- `rules/c.md`: new.\n")
        self.assertEqual(len(self.warnings(self.advance())), 1)
        self.assertIn("### rules/c.md\n\nA file now.\n", self.digest.read_text())

    def test_a_rule_deleted_from_the_live_brain_comes_from_the_commit(self):
        self.in_spec()
        (self.brain / "rules/a.md").unlink()
        self.assertEqual(self.warnings(self.advance()), [])
        self.assertIn(FILES["rules/a.md"], self.digest.read_text())

    def test_a_rule_that_became_a_symlink_is_refused_until_it_is_a_file_again(self):
        self.in_spec()
        path = self.brain / "rules/a.md"
        path.unlink()
        os.symlink(self.brain / "taste.md", path)
        res = self.refused("`rules/a.md` is a symlink")
        self.assertNotIn("amber", res.stderr)
        path.unlink()
        path.write_text("back\n")
        self.advance()
        self.assertIn("Always cobalt.", self.digest.read_text())

    def test_a_file_in_neither_place_is_refused(self):
        self.pin["files"].append("rules/c.md")
        self.in_spec(applies=APPLIES + "- `rules/c.md`: gone.\n")
        self.refused("`rules/c.md` is in neither that commit nor the live brain")

    def test_a_path_outside_the_brain_is_refused(self):
        (self.tmp / "out.md").write_text("Outside.\n")
        self.pin["files"].append("../out.md")
        self.in_spec(applies=APPLIES + "- `../out.md`: no.\n")
        self.refused("`../out.md` is outside the brain")

    def test_a_rule_that_is_not_utf8_is_refused(self):
        (self.brain / "rules/a.md").write_bytes(b"\xff\xfe\n")
        self.git("commit", "-qam", "bytes", cwd=self.brain)
        self.pin["commit"] = self.pinned = self.git("rev-parse", "HEAD", cwd=self.brain)
        self.in_spec()
        self.refused("`rules/a.md` is not valid UTF-8")

    def lose_object(self, name):
        """Delete the brain's git object that name stands for, as a damaged repo would."""
        sha = self.git("rev-parse", name, cwd=self.brain)
        (self.brain / ".git" / "objects" / sha[:2] / sha[2:]).unlink()

    def test_a_rule_git_cannot_read_from_the_commit_is_refused(self):
        self.in_spec()
        self.lose_object("HEAD:rules/a.md")
        self.refused("git could not read `rules/a.md`")

    def test_a_rule_git_cannot_look_up_in_the_commit_is_refused_and_not_read_live(self):
        self.in_spec()
        self.lose_object("HEAD:rules")
        self.refused("git could not look up `rules/a.md`")

    def test_an_executable_rule_comes_from_the_commit(self):
        (self.brain / "rules/a.md").chmod(0o755)
        self.git("commit", "-qam", "mode", cwd=self.brain)
        self.assertIn("100755", self.git("ls-tree", "HEAD", "rules/a.md", cwd=self.brain))
        self.pin["commit"] = self.git("rev-parse", "HEAD", cwd=self.brain)
        self.in_spec()
        (self.brain / "rules/a.md").write_text("Edited.\n")
        self.assertEqual(self.warnings(self.advance()), [])
        self.assertIn(FILES["rules/a.md"], self.digest.read_text())
        self.assertNotIn("Edited.", self.digest.read_text())

    def test_a_brain_with_sha256_commit_ids_gives_a_digest(self):
        brain = self.tmp / "sha256brain"
        self.git("init", "-q", "--object-format=sha256", brain, cwd=self.tmp)
        self.commit(brain, FILES)
        commit = self.git("rev-parse", "HEAD", cwd=brain)
        self.assertEqual(len(commit), 64)
        self.set_brain("~/sha256brain")
        self.in_spec(pin={"commit": commit})
        self.advance()
        self.assertTrue(self.digest.read_text().startswith(f"DIGEST: brain {commit[:7]}\n"))
        self.assertIn(FILES["rules/a.md"], self.digest.read_text())

    def test_an_unreadable_or_malformed_commit_is_refused_even_with_no_rules(self):
        tree = self.git("rev-parse", "HEAD^{tree}", cwd=self.brain)
        self.pin["added"] = []
        for commit in ("0" * 40, tree, "HEAD", self.pinned[:12], "--help", self.pinned + "\n"):
            with self.subTest(commit=commit):
                self.pin["commit"] = commit
                self.in_spec_again(applies="None.\n", others=APPLIES + OTHERS, notes="None.\n")
                self.refused(commit=commit.strip())

    def test_an_unset_or_missing_brain_is_refused_until_it_is_back(self):
        self.in_spec()
        self.set_brain(None)
        self.refused("no brain is set")
        self.set_brain("~/absent")
        self.refused("is not a directory")
        self.set_brain("~/mybrain")
        self.advance()
        self.assertTrue(self.digest.exists())

    def test_a_git_that_times_out_or_cannot_start_is_refused(self):
        self.in_spec()
        real = self.run_cmd(["which", "git"]).stdout.strip()
        fake = self.tmp / "fakebin" / "git"
        self.patch_job("BRAIN_TIMEOUT = 30", "BRAIN_TIMEOUT = 2")
        fake.write_text(f'#!/bin/sh\ncase "$*" in *cat-file*) exec sleep 10;; esac\nexec {real} "$@"\n')
        fake.chmod(0o755)
        self.refused("timed out")
        fake.unlink()
        self.patch_job('["git", "-C", str(root), "--literal-pathspecs"', '["no-such-git", "-C", str(root)')
        self.refused("no-such-git")

    def test_deleting_the_brain_key_lets_the_job_go_on_with_no_digest(self):
        self.in_spec(pin={"commit": "0" * 40})
        self.refused(commit="0" * 40)
        state = self.job_state()
        del state["brain"]
        self.write_job(**state)
        self.assert_next("spec", "spec-writer", "spec.md has a `## Brain context` section, but job.json has no brain "
                                                "pin: remove the section")
        text = (self.d / "spec.md").read_text()
        self.write("spec.md", re.sub(r"(?s)## Brain context.*(?=## Requirements)", "", text))
        self.assert_next("build", "builder", "<header> Build round 1.")
        self.assertFalse(self.digest.exists())

    def test_a_job_with_no_brain_key_gets_no_digest_and_no_warning(self):
        self.spec()
        self.assertNotIn("warn brain:", self.advance().stderr)
        self.assertFalse(self.digest.exists())


class LaterRoundTest(DigestEnv):
    OLD = "DIGEST: brain 0000000\n\nold\n"

    def in_review(self, digest=OLD, pin=None):
        """A job whose round 1 review sends it back to the builder."""
        self.at("review", pr=5, brain=self.pin if pin is None else pin)
        self.write_spec()
        self.write("round-1/review-code.md", "VERDICT: CHANGES\n\n## Findings\n1. [build] fix it\n")
        self.write("round-1/review-adversarial.md", ADVERSARIAL_PASS)
        if digest:
            self.write("digest.md", digest)

    def assert_kept(self, res):
        """Round 2 started, with the old digest and one warning that says so."""
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertNotIn("Traceback", res.stderr)
        self.assertEqual((self.job_state()["stage"], self.job_state()["round"]), ("build", 2))
        self.assertTrue((self.d / "round-2").is_dir())
        self.assertEqual(self.digest.read_text(), self.OLD)
        self.assertFalse((self.d / "digest.tmp").exists())
        warnings = self.warnings(res)
        self.assertEqual(len(warnings), 1, warnings)
        self.assertIn("the job keeps the digest.md it has", warnings[0])
        self.assertNotIn("Always cobalt", res.stderr)

    def test_a_round_from_review_writes_the_file_again(self):
        self.in_review()
        self.assertEqual(self.warnings(self.advance()), [])
        self.assertEqual(self.job_state()["round"], 2)
        self.assertIn(FILES["rules/a.md"], self.digest.read_text())
        self.assertIn("> Third.", self.sections()["approver"])

    def test_a_round_from_feedback_writes_the_file_again(self):
        self.at("needs-human", pr=5, brain=self.pin)
        self.write_spec()
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        self.write("digest.md", self.OLD)
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual(self.job_state()["round"], 2)
        self.assertIn(FILES["rules/a.md"], self.digest.read_text())

    def test_feedback_with_no_readable_brain_keeps_the_file(self):
        self.at("needs-human", pr=5, brain=self.pin)
        self.write_spec()
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        self.write("digest.md", self.OLD)
        self.set_brain("~/absent")
        self.assert_kept(self.job("feedback", JOB, stdin="Go on.\n"))

    def test_a_resolver_merge_writes_the_file_again(self):
        self.small_conflict(checked="")
        state = self.job_state()
        state["small_conflict"]["checked"] = self.head()
        self.write_job(**{**state, "brain": self.pin})
        self.write_spec()
        self.advance()
        self.assertEqual((self.job_state()["stage"], self.job_state()["round"]), ("gate", 2))
        self.assertIn(FILES["rules/a.md"], self.digest.read_text())

    def test_a_brain_that_cannot_be_read_keeps_the_file(self):
        self.in_review(pin={**self.pin, "commit": "0" * 40})
        self.assert_kept(self.job("advance", JOB))

    def test_a_live_rule_beside_a_missing_one_gives_one_warning(self):
        (self.brain / "taste.md").write_text("live\n")
        self.git("rm", "-q", "--cached", "taste.md", "rules/a.md", cwd=self.brain)
        self.git("commit", "-qm", "untrack", cwd=self.brain)
        self.pin["commit"] = self.git("rev-parse", "HEAD", cwd=self.brain)
        (self.brain / "taste.md").unlink()  # rules/a.md, before it in the spec, is read live
        self.in_review()
        self.assert_kept(self.job("advance", JOB))

    def test_a_missing_or_older_spec_keeps_the_file(self):
        for spec in (None, "# Spec\n\n## Brain context\n- taste.md: Always cobalt\n\n## Requirements\n1. x\n"):
            with self.subTest(spec=spec):
                if self.d.exists():
                    self.write_job(**{**self.job_state(), "stage": "review", "round": 1})
                    (self.d / "round-2").rmdir()
                else:
                    self.in_review()
                if spec is None:
                    (self.d / "spec.md").unlink()
                else:
                    self.write("spec.md", spec)
                self.assert_kept(self.job("advance", JOB))

    def test_a_spec_that_is_not_utf8_keeps_the_file(self):
        self.in_review()
        (self.d / "spec.md").write_bytes(b"\xff\n")
        self.assert_kept(self.job("advance", JOB))

    def test_a_digest_that_cannot_be_put_in_place_leaves_no_temporary_file(self):
        self.in_review(digest=None)
        self.digest.mkdir()
        self.assertEqual(len(self.warnings(self.advance())), 1)
        self.assertEqual((self.job_state()["stage"], self.job_state()["round"]), ("build", 2))
        self.assertFalse((self.d / "digest.tmp").exists())

    def test_a_malformed_pin_keeps_the_file(self):
        for pin in (None, "x", {**self.pin, "files": 7}, {"files": self.pin["files"], "added": self.pin["added"]}):
            with self.subTest(pin=pin):
                if self.d.exists():
                    self.write_job(**{**self.job_state(), "stage": "review", "round": 1, "brain": pin})
                    (self.d / "round-2").rmdir()
                else:
                    self.in_review()
                    self.write_job(**{**self.job_state(), "brain": pin})
                self.assert_kept(self.job("advance", JOB))

    def test_no_file_to_keep_is_said(self):
        self.in_review(digest=None)
        self.set_brain(None)
        warnings = self.warnings(self.advance())
        self.assertEqual(len(warnings), 1, warnings)
        self.assertIn("the job has no digest.md", warnings[0])
        self.assertEqual(self.job_state()["round"], 2)
        self.assertFalse(self.digest.exists())


if __name__ == "__main__":
    unittest.main()
