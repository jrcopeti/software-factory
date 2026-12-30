"""Tests of the spec stage of `job next` and `job advance`."""

import json
import re
import sys
import unittest

from tests.harness import Env
from tests.prompt_text import digest_line
from tests.stage_env import BRANCH, JOB, NextEnv, RouteEnv
from tests.stage_env import ROUTED

BUILD = "1. [build] app.py works. Verify: run app.py\n"
PROSE = "2. [prose] README.md explains it. Verify: read README.md\n"


class SpecNextTest(NextEnv):
    """`job next` at the spec stage."""

    def test_spec_valid(self):
        self.spec()
        self.assert_next("build", "builder", "<header> Build round 1.")

    def test_spec_refused(self):
        self.spec(brief="")
        self.assert_next("spec", "spec-writer", "spec.md has no `## Docs brief` section: write `none` "
                                                "or one `### <path>` per prose file")

    def test_first_spec_writer_gets_the_header(self):
        self.write_job(agents=ROUTED)
        self.write_intake()
        self.ok("advance", JOB)
        self.assertEqual(self.job_state()["stage"], "spec")
        self.assert_next("spec", "spec-writer", "<header>")

    def test_spec_with_untagged_criterion_gets_the_refusal(self):
        self.at("spec", round=0)
        self.write("spec.md", "# Spec\n\n## Files\napp.py\n\n## Docs brief\nnone\n"
                              "\n## Acceptance criteria\n1. app.py works. Verify: run it\n")
        self.assert_next("spec", "spec-writer", "acceptance criterion 1 has tag none: "
                                                "start it with exactly [build] or [prose]")


class SpecRouteTest(RouteEnv):
    """`job advance` from the spec stage."""

    def test_spec_valid_goes_to_build(self):
        self.at("spec", round=0)
        self.write("spec.md", "# Spec\n\n## Files\napp.py\n\n## Docs brief\nnone\n"
                              "\n## Acceptance criteria\n1. [build] app.py works. Verify: run it\n")
        self.assert_route("build", "builder")

    def test_spec_refused_stays_in_spec(self):
        self.at("spec", round=0)
        self.write("spec.md", "# Spec\n\n## Files\napp.py\n")
        self.assert_refused("spec", "spec-writer", {"build"})


class SpecCheckTest(Env):
    """`advance <id> build` from spec checks the acceptance criteria's tags, `Verify:` clauses and prose owners."""

    def setUp(self):
        super().setUp()
        self.set_config(prose_paths=["README.md"])
        self.wt = self.make_worktree(JOB, BRANCH)
        self.write_job(stage="spec", branch=BRANCH, round=0, worktree=str(self.wt))

    def spec(self, criteria, files="README.md\napp.py", brief="### README.md\n- facts"):
        (self.job_dir(JOB) / "spec.md").write_text(
            f"# Spec\n\n## Files\n{files}\n\n## Docs brief\n{brief}\n\n## Acceptance criteria\n{criteria}\n"
            "## Out of scope\n- x\n")

    def refused(self, *words):
        before = self.job_bytes(JOB)
        res = self.job("advance", JOB, "build")
        self.assertNotEqual(res.returncode, 0)
        self.assertNotIn("Traceback", res.stderr)
        for w in words:
            self.assertIn(w, res.stderr)
        self.assertEqual(self.job_bytes(JOB), before)
        self.assertEqual(self.job_state()["stage"], "spec")
        return res

    def test_missing_spec_is_refused(self):
        self.refused("next picks spec, not build")

    def test_criterion_with_no_tag_is_refused(self):
        self.spec(BUILD + "2. README.md explains it. Verify: read README.md\n")
        self.refused("criterion 2", "tag none")

    def test_wrong_case_tag_is_refused(self):
        self.spec(BUILD + "2. [Prose] README.md explains it. Verify: read README.md\n")
        self.refused("criterion 2", "[Prose]")

    def test_unknown_tag_is_refused(self):
        self.spec("1. [docs] README.md explains it. Verify: read README.md\n" + PROSE)
        self.refused("criterion 1", "[docs]")

    def test_tag_with_spaces_is_named(self):
        self.spec(BUILD + "2. [ prose] README.md explains it. Verify: read README.md\n")
        self.refused("criterion 2", "[ prose]")
        self.spec(BUILD + "2. [prose docs] README.md explains it. Verify: read README.md\n")
        self.refused("criterion 2", "[prose docs]")

    def test_prose_criterion_without_prose_files_is_refused(self):
        self.spec(BUILD + PROSE, files="app.py", brief="none")
        self.refused("criterion 2", "[build]", "`## Files` and the Docs brief")

    def test_prose_files_without_prose_criterion_are_refused(self):
        self.spec(BUILD)
        self.refused("README.md", "[prose]")

    def test_criterion_without_verify_is_refused(self):
        self.spec(BUILD + "2. [prose] README.md explains it\n   and it reads well.\n")
        self.refused("criterion 2", "Verify:")

    def test_empty_criteria_are_refused(self):
        self.spec("")
        self.refused("no numbered criterion")

    def test_verify_on_a_wrapped_line_counts_and_fenced_lines_are_not_items(self):
        self.spec(BUILD + "2. [prose] README.md shows the output:\n   ```\n3. not an item\n   ```\n"
                  "   Verify: read README.md\n")
        res = self.job("advance", JOB, "build")
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_criterion_after_a_fenced_heading_is_checked(self):
        self.spec(BUILD + "2. [prose] README.md has this heading:\n   ```\n## Install\n   ```\n   Verify: read README.md\n"
                  "3. [docs] no verify\n")
        self.refused("criterion 3", "[docs]")

    def test_spec_meeting_every_rule_advances_and_saves_owners(self):
        self.spec(BUILD + PROSE)
        res = self.job("advance", JOB, "build")
        self.assertEqual(res.returncode, 0, res.stderr)
        state = self.job_state()
        self.assertEqual(state["stage"], "build")
        self.assertEqual(state["owners"], {"prose": ["README.md"], "build": ["app.py"]})


RULE = "- `rules/a.md`: it applies.\n"
OTHER = "- `rules/b.md`: it is about databases.\n"
NOTE = "#### notes/n.md\nRoles: builder\n> Keep it small.\n"


class BrainContextCheckTest(NextEnv):
    """`next` and `advance <id> build` from spec check the Brain context against the job's brain pin."""

    PIN = {"commit": "0" * 40, "files": ["rules/a.md", "rules/b.md", "list.md"], "added": ["notes/n.md"]}

    def setUp(self):
        super().setUp()
        self.brain = self.tmp / "mybrain"  # HOME is self.tmp, so this is ~/mybrain
        self.run_cmd(["git", "init", "-q", self.brain], cwd=self.tmp)
        self.commit(self.brain, {name: "x\n" for name in self.PIN["files"]})
        self.PIN = {**self.PIN, "commit": self.git("rev-parse", "HEAD", cwd=self.brain)}
        self.set_config(brain={"path": "~/mybrain", "rules": ["rules/*.md"], "index": "list.md"})
        self.at("spec", round=0, brain=self.PIN)

    def pin(self, **fields):
        """The job back in spec, with these fields of its pin changed."""
        self.write_job(**{**self.job_state(), "stage": "spec", "round": 0, "brain": {**self.PIN, **fields}})

    def pin_from_brain(self, index, rules):
        """The job pinned by the real pin_brain, on a brain with two rules files and this index."""
        path = self.brain / index
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x\n")
        self.set_config(brain={"path": "~/mybrain", "rules": rules, "index": index})
        code = ("import json, sys; sys.path.insert(0, 'factory'); from lib.brain import pin_brain; "
                "print(json.dumps(pin_brain()))")
        pin = json.loads(self.run_cmd([sys.executable, "-c", code], cwd=self.repo).stdout)
        self.pin(**{**pin, "added": self.PIN["added"]})
        return pin["files"]

    def write_spec(self, section):
        self.write("spec.md", f"# Spec\n\n{section}\n## Requirements\n1. It works.\n\n## Files\napp.py\n"
                              "\n## Docs brief\nnone\n\n## Acceptance criteria\n"
                              "1. [build] app.py works. Verify: run it\n")

    def context(self, applies=RULE, others=OTHER, notes=NOTE):
        self.write_spec(f"## Brain context\n### Rules that apply\n{applies}\n### Not for this job\n{others}\n"
                        f"### Notes\n{notes}")

    def line_of(self, text):
        return (self.d / "spec.md").read_text().split("\n").index(text) + 1

    def passes(self):
        """next goes to the builder, whose prompt names the digest only when the job has a pin."""
        sentence = f" {digest_line('builder')}" if "brain" in self.job_state() else ""
        self.assert_next("build", "builder", f"<header> Build round 1.{sentence}")

    def refused(self, *words):
        before = self.job_bytes()
        res = self.job("advance", JOB, "build")
        self.assertNotEqual(res.returncode, 0)
        self.assertNotIn("Traceback", res.stderr)
        for w in words:
            self.assertIn(w, res.stderr)
        self.assertEqual(self.job_bytes(), before)
        return res

    def next_fails(self, *words):
        """next names no agent for a problem only the owner can fix, and advance is refused."""
        self.refused(*words)
        for w in words:
            self.assert_fails(w)

    def accepted(self):
        """The job's brain key after `advance <id> build` takes the spec."""
        self.ok("advance", JOB, "build")
        return self.job_state().get("brain")

    # ---- what an accepted spec stores

    def test_accepting_a_spec_stores_the_rules_that_apply_in_the_specs_order(self):
        self.context(applies=OTHER + RULE, others="None.\n")
        self.assertEqual(self.accepted(), {**self.PIN, "applies": ["rules/b.md", "rules/a.md"]})

    def test_accepting_a_spec_with_no_applying_rule_stores_an_empty_list(self):
        self.context(applies="None.\n", others=RULE + OTHER)
        self.assertEqual(self.accepted(), {**self.PIN, "applies": []})

    def test_accepting_a_spec_replaces_an_earlier_applies(self):
        self.pin(applies=["rules/b.md"])
        self.context()
        self.assertEqual(self.accepted(), {**self.PIN, "applies": ["rules/a.md"]})

    def test_next_stores_nothing(self):
        self.context()
        before = self.job_bytes()
        self.ok("next", JOB)
        self.assertEqual(self.job_bytes(), before)

    def test_a_spec_refused_after_the_brain_check_stores_nothing(self):
        self.context()
        (self.d / "digest.tmp").mkdir()  # the digest can't be written
        self.refused("digest.md could not be written")

    def test_accepting_a_spec_without_a_pin_adds_no_brain_key(self):
        job = self.job_state()
        del job["brain"]
        self.write_job(**job)
        self.write_spec("")
        self.accepted()
        self.assertNotIn("brain", self.job_state())

    # ---- the right shape

    def test_right_shape_with_an_unlisted_index_passes(self):
        self.context()
        self.passes()

    def test_two_blocks_a_quoted_heading_and_a_blank_quoted_line_pass(self):
        self.context(notes=NOTE + "\nRoles: reviewer-code, approver\n> ## A heading\n>\n> ### Notes\n"
                                  "> Roles: nobody\n> ```\n")
        self.passes()

    def test_wrapped_reason_passes(self):
        self.context(applies="- `rules/a.md`: it applies,\n  since the job\n\tadds code.\n")
        self.passes()

    def test_reason_that_starts_on_the_wrapped_line_passes(self):
        self.context(applies="- `rules/a.md`:\n  it applies, since the job adds code.\n")
        self.passes()

    def test_trailing_spaces_pass(self):
        self.pin(added=[])
        self.context(notes="None. \n")
        text = (self.d / "spec.md").read_text()
        self.write("spec.md", re.sub(r"(?m)^(##.*)$", r"\1 ", text.split("## Files")[0])
                   + "## Files" + text.split("## Files")[1])
        self.passes()

    def test_passage_that_ends_in_a_blank_quoted_line_passes(self):
        self.context(notes=NOTE + ">\n")
        self.passes()

    def test_none_under_empty_headings_passes(self):
        self.pin(added=[])
        self.context(applies=RULE + OTHER, others="None.\n", notes="None.\n")
        self.passes()
        self.pin(files=["list.md"], added=[])
        self.context(applies="None.\n", others="None.\n", notes="None.\n")
        self.passes()

    def test_backticks_around_a_note_path_pass(self):
        self.context(notes=NOTE.replace("notes/n.md", "`notes/n.md`"))
        self.passes()

    def test_unusual_separators_in_a_passage_start_no_line(self):
        self.context(notes="#### notes/n.md\nRoles: builder\n> one\u2028two\x0cthree\x85## four\n")
        self.passes()

    def test_every_role_passes(self):
        self.context(notes=NOTE.replace("builder", "builder, prose-writer, reviewer-code, reviewer-spec, "
                                                   "reviewer-adversarial, reviewer-mutant, approver"))
        self.passes()

    def test_index_a_rules_glob_matches_is_a_rules_file(self):
        self.set_config(brain={"path": "~/mybrain", "rules": ["rules/*.md", "*.md"], "index": "list.md"})
        self.context()
        self.refused("`list.md`", "neither")
        self.context(others=OTHER + "- `list.md`: it only lists files.\n")
        self.passes()
        # A glob that Python refuses doesn't hide the ones after it.
        self.set_config(brain={"path": "~/mybrain", "rules": ["/abs/*.md", "*.md"], "index": "list.md"})
        self.pin()
        self.context()
        self.refused("`list.md`", "neither")
        self.context(others=OTHER + "- `list.md`: it only lists files.\n")
        self.passes()

    def test_index_not_in_the_pins_form_is_still_the_index(self):
        for index, pinned in (("./list.md", "list.md"), ("docs//list.md", "docs/list.md")):
            with self.subTest(index=index):
                self.assertEqual(self.pin_from_brain(index, ["rules/*.md"]), ["rules/a.md", "rules/b.md", pinned])
                self.context()
                self.passes()

    def test_index_not_in_the_pins_form_that_a_glob_matches_is_a_rules_file(self):
        self.assertIn("list.md", self.pin_from_brain("./list.md", ["rules/*.md", "*.md"]))
        self.context()
        self.refused("`list.md`", "neither")

    def test_index_a_recursive_rules_glob_matches_is_a_rules_file(self):
        for index, glob in (("list.md", "**/*.md"), ("docs/deep/list.md", "docs/**/*.md")):
            with self.subTest(index=index, glob=glob):
                self.set_config(brain={"path": "~/mybrain", "rules": [glob], "index": index})
                self.pin(files=["rules/a.md", "rules/b.md", index])
                self.context()
                self.refused(f"`{index}`", "neither")
                self.context(others=OTHER + f"- `{index}`: it only lists files.\n")
                self.passes()

    def test_index_no_rules_glob_matches_is_no_rules_file(self):
        for index, glob in (("list.md", "rules/**/*.md"), ("docs/deep/list.md", "docs/*"),
                            ("docs/list.md", "docs/rules/*.md"), ("docs/list.md", "**/"), ("list.md", "/list.md"),
                            ("list.md", "")):
            with self.subTest(index=index, glob=glob):
                self.set_config(brain={"path": "~/mybrain", "rules": [glob], "index": index})
                self.pin(files=["rules/a.md", "rules/b.md", index])
                self.context()
                self.passes()

    def test_index_under_a_glob_that_ends_in_two_stars_follows_path_glob(self):
        self.set_config(brain={"path": "~/mybrain", "rules": ["docs/**"], "index": "docs/list.md"})
        self.pin(files=["rules/a.md", "rules/b.md", "docs/list.md"])
        self.context()
        if sys.version_info >= (3, 13):  # an older Path.glob matches only folders with it
            self.refused("`docs/list.md`", "neither")
        else:
            self.passes()

    # ---- the section and its headings

    def test_missing_section_is_refused(self):
        self.write_spec("")
        self.refused("no `## Brain context` section")

    def test_section_only_in_a_fence_is_missing(self):
        self.write_spec(f"```\n## Brain context\n### Rules that apply\n{RULE}```\n")
        self.refused("no `## Brain context` section")

    def test_second_section_is_refused(self):
        self.context(notes=NOTE + "\n## Brain context\n")
        self.refused("more than one `## Brain context`")

    def test_text_on_the_section_heading_is_refused(self):
        self.write_spec("## Brain context: some words\n")
        self.refused("line 3", "exactly `## Brain context`")

    def test_each_missing_heading_is_refused(self):
        self.context()
        text = (self.d / "spec.md").read_text()
        for heading in ("### Rules that apply", "### Not for this job", "### Notes"):
            with self.subTest(heading=heading):
                self.write("spec.md", text.replace(heading + "\n", ""))
                self.refused(f"no `{heading}` heading")

    def test_headings_out_of_order_are_refused(self):
        self.write_spec(f"## Brain context\n### Not for this job\n{OTHER}\n### Rules that apply\n{RULE}\n"
                        f"### Notes\n{NOTE}")
        self.refused("out of order")

    def test_repeated_heading_is_refused(self):
        self.context(notes=NOTE + "### Notes\nNone.\n")
        self.refused("more than one `### Notes`")

    def test_other_heading_is_refused_by_its_line(self):
        self.context(notes=NOTE + "### Quartz plan\n")
        res = self.refused(f"line {self.line_of('### Quartz plan')} ")
        self.assertNotIn("Quartz", res.stderr)

    def test_empty_heading_without_none_is_refused(self):
        self.context(applies=RULE + OTHER, others="")
        self.refused("`### Not for this job`", "write `None.`")

    def test_none_beside_entries_is_refused(self):
        self.context(others=OTHER + "None.\n")
        self.refused("`### Not for this job`", "`None.` beside")

    # ---- the rules files

    def test_rules_file_listed_twice_is_refused(self):
        self.context(others=OTHER + RULE)
        self.refused("`rules/a.md`", "listed twice")
        self.context(applies=RULE + RULE)
        self.refused("`rules/a.md`", "listed twice")

    def test_rules_file_not_listed_is_refused(self):
        self.context(others="None.\n")
        self.refused("`rules/b.md`", "neither")

    def test_path_outside_the_pin_is_refused(self):
        self.context(others=OTHER + "- `rules/c.md`: new.\n")
        self.refused("`rules/c.md`", "isn't one of the job's rules files")

    def test_unmatched_index_and_an_added_note_are_no_rules_files(self):
        for path in ("list.md", "notes/n.md"):
            with self.subTest(path=path):
                self.context(others=OTHER + f"- `{path}`: no.\n")
                self.refused(f"`{path}`", "isn't one of the job's rules files")

    def test_entry_with_no_reason_is_refused(self):
        self.context(applies="- `rules/a.md`:\n")
        self.refused("`rules/a.md`", "no reason")

    def test_nested_entry_is_refused(self):
        self.context(others=OTHER + "  " + RULE)
        self.refused(f"line {self.line_of('  ' + RULE.rstrip())} ")

    # ---- the notes

    def test_added_note_with_no_heading_is_refused(self):
        self.context(notes="None.\n")
        self.refused("`notes/n.md`", "no `#### notes/n.md` heading")

    def test_heading_for_a_note_not_added_is_refused(self):
        self.context(notes=NOTE + NOTE.replace("notes/n.md", "notes/other.md"))
        self.refused("`notes/other.md`", "no `job brain-add` added it")

    def test_repeated_note_heading_is_refused(self):
        self.context(notes=NOTE + NOTE)
        self.refused("`notes/n.md`", "more than one heading")

    def test_heading_with_no_block_is_refused(self):
        self.context(notes="#### notes/n.md\n")
        self.refused("`notes/n.md`", "no Roles line and passage")

    def test_block_with_no_roles_line_is_refused(self):
        self.context(notes="#### notes/n.md\n> Keep it small.\n")
        res = self.refused("`notes/n.md`", "no Roles line above it")
        self.assertNotIn("Keep it small", res.stderr)

    def test_empty_roles_line_or_name_is_refused(self):
        for roles in ("Roles:", "Roles: builder,", "Roles: builder,, approver"):
            with self.subTest(roles=roles):
                self.context(notes=NOTE.replace("Roles: builder", roles))
                self.refused("`notes/n.md`", "empty role")

    def test_unknown_role_is_refused(self):
        self.context(notes=NOTE.replace("builder", "builder, reviewer-ui"))
        self.refused("`notes/n.md`", "unknown role, `reviewer-ui`")

    def test_empty_passage_is_refused(self):
        for notes in (NOTE.replace("> Keep it small.", ">"), NOTE.replace("> Keep it small.\n", ""),
                      NOTE.replace("> Keep it small.\n", "Roles: approver\n> x\n")):
            with self.subTest(notes=notes):
                self.context(notes=notes)
                self.refused("`notes/n.md`", "empty passage")

    # ---- lines that fit nothing, named by number only

    def test_passage_line_with_no_quote_mark_is_refused_by_its_line(self):
        self.context(notes=NOTE + "The quartz meeting moved.\n")
        res = self.refused(f"line {self.line_of('The quartz meeting moved.')} ", "starts with `> `")
        self.assertNotIn("quartz", res.stderr + res.stdout)

    def test_unquoted_note_heading_is_refused_by_its_line(self):
        self.context(notes=NOTE + "#### The quartz meeting\n")
        res = self.refused(f"line {self.line_of('#### The quartz meeting')} ")
        self.assertNotIn("quartz", res.stderr + res.stdout)

    def test_unquoted_section_heading_of_a_note_is_refused_by_its_line(self):
        for heading in ("## The quartz meeting", "## Context", "## Requirements of the quartz meeting"):
            with self.subTest(heading=heading):
                self.context(notes=NOTE + f"{heading}\nQuartz moved to Friday.\n")
                res = self.refused(f"line {self.line_of(heading)} ", "only `## Requirements`")
                self.assertNotIn("quartz", (res.stderr + res.stdout).lower())

    def test_requirements_heading_in_a_note_is_refused(self):
        self.context(notes=NOTE + "## Requirements\nQuartz moved to Friday.\n")
        res = self.refused("exactly one `## Requirements`")
        self.assertNotIn("Quartz", res.stderr)

    def test_spec_with_no_requirements_heading_is_refused(self):
        self.write("spec.md", "# Spec\n\n## Files\napp.py\n\n## Docs brief\nnone\n\n## Acceptance criteria\n"
                              "1. [build] app.py works. Verify: run it\n\n## Brain context\n"
                              f"### Rules that apply\n{RULE}\n### Not for this job\n{OTHER}\n### Notes\n{NOTE}")
        self.refused("exactly one `## Requirements`")

    def test_capitalised_word_that_is_no_role_is_refused_by_its_line(self):
        self.context(notes=NOTE.replace("builder", "builder, Quartz"))
        res = self.refused("unknown role", f"line {self.line_of('Roles: builder, Quartz')}")
        self.assertNotIn("Quartz", res.stderr + res.stdout)

    def test_note_text_in_place_of_a_name_is_refused_by_its_line(self):
        for text in ("the quartz meeting moved.md", "the quartz meeting moved", "会議は金曜日に移動しました"):
            for bad, parts in ((f"Roles: builder, {text}", {"notes": NOTE.replace("builder", f"builder, {text}")}),
                               (f"- `{text}`: x", {"applies": f"- `{text}`: x\n" + RULE}),
                               (f"#### {text}", {"notes": NOTE + f"#### {text}\n"})):
                with self.subTest(bad=bad):
                    self.context(**parts)
                    res = self.refused(f"line {self.line_of(bad)}")
                    self.assertNotIn(text, res.stderr + res.stdout)

    def test_line_outside_every_part_is_refused(self):
        for parts in ({"applies": "Quartz.\n" + RULE}, {"applies": "  Quartz.\n" + RULE}, {"notes": "Quartz.\n" + NOTE},
                      {"applies": RULE + "Quartz.\n"}):
            with self.subTest(parts=parts):
                self.context(**parts)
                res = self.refused("doesn't fit the Brain context's shape")
                self.assertNotIn("Quartz", res.stderr)
        self.write_spec("## Brain context\nQuartz.\n### Rules that apply\nNone.\n### Not for this job\nNone.\n"
                        "### Notes\nNone.\n")
        self.refused("line 4 ")

    def test_fence_in_the_section_is_refused(self):
        self.context(applies="- `rules/a.md`: it applies\n  ```\n  quartz\n  ```\n")
        res = self.refused(f"line {self.line_of('  ```')} ", "code fence")
        self.assertNotIn("quartz", res.stderr)

    # ---- the pin and the prompt

    def test_malformed_pin_is_refused(self):
        self.context()
        for pin in (None, "x", [], {"commit": "0" * 40, "added": []}, {**self.PIN, "files": "rules/a.md"},
                    {**self.PIN, "added": [1]}):
            with self.subTest(pin=pin):
                self.write_job(**{**self.job_state(), "brain": pin})
                self.next_fails("malformed brain pin", "The owner must repair it")

    def test_deleting_a_malformed_pin_lets_the_job_go_on(self):
        self.context()
        self.write_job(**{**self.job_state(), "brain": None})
        self.next_fails("delete the `brain` key")
        state = self.job_state()
        del state["brain"]
        self.write_job(**state)
        self.assert_next("spec", "spec-writer", "spec.md has a `## Brain context` section, but job.json has no brain "
                                                "pin: remove the section")
        self.write_spec("")
        self.passes()

    def test_config_without_rules_or_index_fails_for_the_owner(self):
        self.context()
        for brain in (None, {"path": None, "index": "list.md"}, {"path": None, "rules": ["rules/*.md"]},
                      {"path": None, "rules": [7], "index": "list.md"}):
            with self.subTest(brain=brain):
                self.set_config(brain=brain)
                self.next_fails("brain.rules", "brain.index", "the owner must put them back")

    def test_pin_with_a_commit_that_is_no_string_is_refused(self):
        self.pin(commit=7)
        self.context()
        self.refused("commit 7", "not a full commit id", "The owner must fix it")

    def test_the_move_itself_checks_the_context(self):
        self.write_spec("")
        code = ("import json, sys; sys.path.insert(0, 'factory'); from lib.stages.machine import advance; "
                "from lib.tools import Refused; job = json.load(open(sys.argv[1]))\n"
                "try: advance(job, 'build')\nexcept Refused as e: print(job['stage'], e)")
        out = self.run_cmd([sys.executable, "-c", code, self.d / "job.json"], cwd=self.repo).stdout
        self.assertIn("spec spec.md has no `## Brain context` section", out)

    def test_next_gives_the_refusal_to_the_spec_writer(self):
        self.context(notes="None.\n")
        self.assert_next("spec", "spec-writer", "the added note `notes/n.md` has no `#### notes/n.md` heading under "
                                                "`### Notes`")

    def test_job_without_a_pin_may_not_have_the_section(self):
        state = self.job_state()
        del state["brain"]
        self.write_job(**state)
        self.context()
        self.refused("no brain pin")
        self.write_spec("## Brain context\nNone.\n")
        self.refused("no brain pin")

    def test_job_without_a_pin_passes_with_the_heading_absent_or_fenced(self):
        state = self.job_state()
        del state["brain"]
        for section in ("", "## Context\n```\n## Brain context\n```\n"):
            with self.subTest(section=section):
                self.write_job(**state)
                self.write_spec(section)
                self.passes()


if __name__ == "__main__":
    unittest.main()
