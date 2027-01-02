"""Tests of the builder agent's base-branch rule, its bookkeeping file, its answer to a mutant review and its
branch tests list."""

import re
import sys
import tempfile
import unittest
from pathlib import Path

from tests.harness import SOURCE
from tests.prompt_text import flat, section
from tests.stage_env import TAKE_BASE_VERSION

sys.path.insert(0, str(SOURCE / "factory"))
from lib.reports import CHANGELOG_SECTIONS, read_bookkeeping


class BuilderBaseBranchTest(unittest.TestCase):
    def setUp(self):
        self.text = flat((SOURCE / ".claude" / "agents" / "builder.md").read_text())

    def test_only_job_brings_the_base_in(self):
        self.assertIn("Only `job` brings the base into the branch, when a round from the owner's feedback or a conflict "
                      "round (an approved job whose branch conflicts with the base) starts. Never merge, rebase onto, cherry-pick from or squash-merge the base branch, and never force-push.",
                      self.text)
        self.assertIn("undo it only while it is unpushed. Once it is pushed, write `STATUS: BLOCKED`", self.text)
        for gone in ("sync-base", "merge the base by hand", "MERGE_HEAD", "yourself only"):
            self.assertNotIn(gone, self.text)

    def test_conflict_markers_are_resolved_by_editing_before_other_work(self):
        self.assertIn("When your prompt names files with conflict markers, `job` has merged a base that conflicts. Resolve "
                      "them by editing the files before your other work. Keep what both sides meant, leave no marker, "
                      "then commit and push as usual.", self.text)

    def test_a_prose_or_close_out_file_with_markers_takes_the_merged_bases_version(self):
        self.assertIn("When a file with markers matches `prose_paths`, or is one only `job close-out` writes, write the "
                      f"merged base's whole version of it: `{TAKE_BASE_VERSION}`.", self.text)
        self.assertIn("`<merged base>` is the commit of the base your prompt names", self.text)
        self.assertIn('`<base path>` is `<path>` itself when `git cat-file -e "<merged base>:<path>"` succeeds.',
                      self.text)
        self.assertIn("it is the path after `>>>>>>> origin/<base>:` in the file that the merged base has", self.text)
        self.assertIn("with `job brief-add`, or put it in `bookkeeping.md` for a close-out file", self.text)

    def test_a_builder_that_needs_the_base_with_no_conflict_blocks(self):
        self.assertIn("When the work needs something from the base and your prompt names no file with conflict markers, "
                      "write `STATUS: BLOCKED` and name it. The owner's feedback then starts a round on the newest base, "
                      "with or without a PR.", self.text)

    def test_a_blocked_builder_leaves_a_clean_pushed_branch(self):
        flat = " ".join((Path(__file__).resolve().parents[1] / ".claude" / "agents" / "builder.md").read_text().split())
        self.assertIn("First leave the worktree clean and the branch pushed", flat)
        self.assertIn("`job feedback` refuses while tracked files have uncommitted changes.", flat)

    def test_a_builder_whose_push_is_rejected_blocks_instead_of_taking_the_commits_in(self):
        flat = " ".join((Path(__file__).resolve().parents[1] / ".claude" / "agents" / "builder.md").read_text().split())
        self.assertIn("don't pull, merge or fast-forward them", flat)
        self.assertIn("leave it unpushed, and write `STATUS: BLOCKED` with that reason", flat)
        self.assertIn("A clean merge of the base made on GitHub is taken in when the next feedback round starts", flat)


class BuilderOpenPrTest(unittest.TestCase):
    AGENTS = Path(__file__).resolve().parents[1] / ".claude" / "agents"

    def setUp(self):
        self.part = flat(section((self.AGENTS / "builder.md").read_text(), "## Commit, push, PR"))

    def test_the_pr_is_opened_with_the_main_checkouts_job(self):
        self.assertIn('`<main checkout>/factory/bin/job open-pr <job-id> --title "<spec title>" --body-file <file>`', self.part)
        self.assertIn("Run the main checkout's script, never the worktree's copy.", self.part)
        self.assertIn("reword the text it names and run it again", self.part)

    def test_no_agent_prompt_names_the_gh_command(self):
        self.assertEqual([p.name for p in self.AGENTS.glob("*.md") if "gh pr create" in flat(p.read_text())], [])

    def test_a_push_leak_push_refuses_is_rewritten_and_not_blocked_as_foreign_commits(self):
        self.assertIn("A push refused with a `leak-push:` line", self.part)
        self.assertIn("It is not the rejected push of the Build section: nothing was pushed", self.part)
        self.assertIn("redo the unpushed commits, so that none of them holds it", self.part)
        self.assertIn("without any path or brain file name", self.part)
        self.assertIn("Never use `--no-verify`.", self.part)


class BuilderBookkeepingTest(unittest.TestCase):
    def setUp(self):
        self.builder = (SOURCE / ".claude" / "agents" / "builder.md").read_text()
        self.flat = flat(self.builder)
        # not section(), which would stop at a heading in the example
        self.raw = self.builder.split("\n## Write the bookkeeping file\n", 1)[1].split("\n## Commit, push, PR\n", 1)[0]
        self.part = flat(self.raw)

    def test_the_example_is_a_file_the_reader_accepts_with_every_section(self):
        [example] = re.findall(r"(?ms)^```markdown\n(.*?)^```$", self.raw)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bookkeeping.md"
            path.write_text(example)
            devlog, changelog = read_bookkeeping(path)
        self.assertTrue(any("\n  " in item for item in devlog))
        self.assertEqual(tuple(changelog), CHANGELOG_SECTIONS)

    def test_the_example_has_the_labels_of_the_devlog_standard_in_order(self):
        standard = section((SOURCE / "factory" / "conventions.md").read_text(), "## Devlog")
        labels = re.findall(r"(?m)^  - `(\*\*.+?\*\*)`:", standard)
        self.assertEqual(len(labels), 6)
        [example] = re.findall(r"(?ms)^```markdown\n(.*?)^```$", self.raw)
        self.assertEqual(re.findall(r"(?m)^- (\*\*.+?\*\*)", section(example, "## Devlog")), labels)

    def test_the_devlog_items_an_epic_step_needs(self):
        self.assertIn("The Devlog items follow the Devlog section of `factory/conventions.md`. An epic step needs at "
                      "least one Part item and `**Checks.**`", self.part)
        self.assertIn("Leave out an optional item when there is nothing to say.", self.part)
        self.assertNotIn("what the checks found", self.part)

    def test_a_reviews_item_for_each_round_with_a_fixed_finding_and_its_three_exceptions(self):
        self.assertIn("For an epic step, from round 2 on, add a `**Round <n> reviews.**` item for each earlier round "
                      "that has a fixed finding, also one fixed only by a test. `<n>` is the round whose reviews found "
                      "it.", self.part)
        self.assertIn("Three kinds of fix need no item: pure wording or formatting, a fix to `bookkeeping.md` itself, "
                      "and a fix the prose-writer made.", self.part)

    def test_a_feedback_item_for_a_round_the_owner_started(self):
        self.assertIn("A round from the owner's feedback gets a `**Round <n> feedback.**` item, where `<n>` is the round "
                      "the feedback started.", self.part)

    def test_when_it_is_written(self):
        self.assertIn("As the last thing of round 1, write `<job folder>/bookkeeping.md`, also when the job has no build "
                      "files. A later round that finds no file writes it.", self.part)
        self.assertIn("In a later round, rewrite the file when it needs a reviews or feedback item, when a review "
                      "changed what was built, or when one found the file wrong or incomplete.", self.part)
        self.assertIn("and write `bookkeeping.md` and a READY `build.md`. The prose stage opens the PR.", self.flat)

    def test_when_a_part_is_none(self):
        self.assertIn("An empty Devlog or Changelog is the line `None.`", self.part)
        self.assertIn("The Devlog is `None.` only when `issue.md` names no epic step", self.part)
        self.assertIn("They are `None.` when a user sees no change or the repo has no `CHANGELOG.md`.", self.part)

    def test_a_changelog_item_links_no_pull_request(self):
        self.assertIn("Put no link to any pull request in them: the close-out adds the job's own link, and you write "
                      "another one as `#<n>`.", self.part)

    def test_a_round_that_only_corrects_the_file_ends_ready(self):
        self.assertIn("When a review started the round and nothing needs a commit, rewrite the file, then write a READY "
                      "`build.md`, if each review at CHANGES is one of these: - the code review, with every finding "
                      "naming `bookkeeping.md` - the mutant review, with every finding answered by an equivalent claim",
                      self.part)
        self.assertNotIn("STATUS: BLOCKED", self.part)
        self.assertNotIn("can't leave `build` without a commit", self.flat)

    def test_a_leak_only_in_the_file(self):
        self.assertIn("When the gate's leak check names `bookkeeping.md`, reword the file. That needs no commit",
                      self.part)

    def test_the_files_the_close_out_writes_are_never_edited(self):
        self.assertIn("Never edit `docs/<topic>/PLAN.md`, `docs/<topic>/DEVLOG.md` or the root `CHANGELOG.md`, even when "
                      "an older spec lists them. `job close-out` writes them after the merge, and `job` refuses "
                      "a round whose commits change one and a `job brief-add` that names one.", self.part)
        for old in ("Keep the epic's plan current", "set the step's Status", "append one dated entry"):
            self.assertNotIn(old, self.flat)

    def test_an_undone_part_is_named_and_the_text_is_public(self):
        self.assertIn("say so in `build.md` and propose the follow-up in the PR description", self.part)
        self.assertIn("`bookkeeping.md` counts as outside the job folder", self.part)

    def test_both_files_are_named_where_the_prompt_lists_what_it_writes(self):
        self.assertIn("writes build.md and bookkeeping.md.", self.flat)
        self.assertIn("two factory files, `<job folder>/build.md` and `<job folder>/bookkeeping.md`", self.flat)
        self.assertIn("`build.md` and `bookkeeping.md` are the only files you write there",
                      flat(section(self.builder, "## Where you work")))


class BuilderMutantAnswerTest(unittest.TestCase):
    ROOT = Path(__file__).resolve().parents[1]

    def setUp(self):
        self.builder = (self.ROOT / ".claude" / "agents" / "builder.md").read_text()
        self.flat = " ".join(self.builder.split())  # the prompt's words, free of its line breaks

    def rule(self, start):
        """The flattened bullet of the mutant section that starts with start."""
        return " ".join((start + re.split(r"\n- |\n\n", self.builder.split(start, 1)[1], maxsplit=1)[0]).split())

    def test_a_survivor_is_fixed_with_a_test_of_the_business_outcome(self):
        rule = self.rule("A `[SURVIVED]` finding")
        self.assertIn("asserts the business outcome the finding names, through the public entry point", rule)
        self.assertIn("Never write a test that asserts the mutant's own behaviour", rule)
        self.assertIn("never change the source line", rule)

    def test_an_equivalent_mutant_gets_a_claim_and_no_exclusion_comment(self):
        rule = self.rule("When no input can tell the mutant from the code")
        self.assertIn("add a numbered entry under `## Equivalent claims` in `build.md`", rule)
        self.assertIn("finding's number and round", rule)
        self.assertIn("why no input tells them apart", rule)
        self.assertIn("in isolation or only for the current callers", rule)
        self.assertIn("Never add an exclusion comment to the source", rule)
        self.assertIn("never mark that finding fixed", rule)

    def test_a_reasoned_gap_is_fixed_with_the_test_it_asks_for(self):
        self.assertEqual(self.rule("A `[REASONED]`"), "A `[REASONED]` finding is fixed with the test it asks for.")

    def test_claims_go_before_the_log_only_with_a_claim_and_never_as_template_text(self):
        template = self.builder.split("```markdown\nSTATUS: READY", 1)[1].split("```", 1)[0]
        self.assertNotIn("## Equivalent claims", template)
        self.assertIn("Only when there is a claim, add a `## Equivalent claims` section between `## Validation` and "
                      "`## Log`", self.flat)
        self.assertIn('With no claim, leave the heading out, and never write "None" under it.', self.flat)
        self.assertNotIn("any text under it counts", self.flat)

    def test_only_numbered_claims_for_every_survivor_leave_build_and_only_beside_a_bookkeeping_code_review(self):
        self.assertIn("Only numbered entries count as claims. A READY `build.md` with claims leaves build without a "
                      "commit only when every mutant finding has its own numbered claim, none is `[REASONED]`, no "
                      "other review asked for changes, and the owner's feedback didn't start the round. The code "
                      "review may have asked too, when every finding in it names `bookkeeping.md` and you rewrote "
                      "that file this round.", self.flat)

    def test_a_claim_answers_only_its_own_finding(self):
        self.assertIn("A claim answers only its own finding. Every other finding, from any review, still needs its fix, "
                      "committed and pushed, except a code review finding that names `bookkeeping.md`: its fix is the "
                      "rewritten file, which makes no commit.", self.flat)

    def test_builder_and_mutant_reviewer_use_the_same_heading(self):
        reviewer = (self.ROOT / ".claude" / "agents" / "reviewer-mutant.md").read_text()
        for text in (self.builder, reviewer):
            self.assertIn("`## Equivalent claims`", text)


class BuilderNoChangeTest(unittest.TestCase):
    def setUp(self):
        self.builder = (Path(__file__).resolve().parents[1] / ".claude" / "agents" / "builder.md").read_text()
        self.rules = " ".join(section(self.builder, "## Answer feedback that needs no code change").split())

    def test_the_section_is_only_for_a_feedback_round_with_nothing_to_commit(self):
        for term in ("the owner's feedback started the round", "nothing needs a commit", "an open finding",
                     "a failed gate", "leave the section out", "started by a review can't use it"):
            self.assertIn(term, self.rules)

    def test_each_feedback_item_gets_a_reason_outside_a_fence(self):
        for term in ("a reason for each feedback item", "`job brief-add`", "Fenced text doesn't count"):
            self.assertIn(term, self.rules)

    def test_every_criterion_is_checked_again_on_head(self):
        self.assertIn("every acceptance criterion again on HEAD", self.rules)

    def test_a_review_that_wants_only_an_answer_goes_to_the_owner(self):
        self.assertIn("wants only an answer", self.rules)
        self.assertIn("`STATUS: BLOCKED`", self.rules)

    def test_the_heading_goes_before_the_log_and_never_in_the_template(self):
        self.assertIn("between `## Validation` and `## Log`", self.rules)
        template = self.builder.split("```markdown\nSTATUS: READY", 1)[1].split("```", 1)[0]
        self.assertNotIn("## No change", template)


class BuilderBranchTestsTest(unittest.TestCase):
    """The builder names, for each branch in the code it adds or changes, the test that fails when it is flipped."""

    LINE = "- <file>:<line> <what> → <test name>"

    def setUp(self):
        self.builder = (Path(__file__).resolve().parents[1] / ".claude" / "agents" / "builder.md").read_text()
        self.testing = flat(section(self.builder, "## Test"))
        self.template, after = self.builder.split("```markdown\nSTATUS: READY", 1)[1].split("\n```\n", 1)
        [bullet] = [b for b in re.split(r"\n(?=- )|\n\n", after) if b.startswith("- `## Branch tests`")]
        self.bullet = flat(bullet)

    def test_each_changed_item_has_a_test_that_fails_on_its_flip(self):
        self.assertIn("Before `STATUS: READY`", self.testing)
        self.assertIn("each condition, `except` type, boundary number and default or config value that the job "
                      "branch's diff adds or changes, in code that has tests, has one test that fails when the item "
                      "is flipped", self.testing)

    def test_each_kind_of_item_has_its_flip(self):
        for flip in ("- a condition: negated, or changed to a near one (`== 0` for `!= 1`, `startswith` for `in`)",
                     "- an `except` type: swapped for another type",
                     "- a boundary number: moved by one", "- a default or config value: changed"):
            with self.subTest(flip):
                self.assertIn(flip, self.testing)

    def test_the_listed_kinds_are_exactly_four(self):
        kinds = section(self.builder, "## Test").split("A flip is:\n\n", 1)[1].split("\n\n", 1)[0]
        self.assertEqual([line.split(":")[0] for line in kinds.splitlines()],
                         ["- a condition", "- an `except` type", "- a boundary number", "- a default or config value"])

    def test_four_more_kinds_are_only_places_to_spend_a_flip(self):
        self.assertIn("Four more kinds are only places where you may spend a flip, so they need no test and line of "
                      "their own: - a computed value: swapped for the nearest wrong formula - a call that changes the "
                      "output, such as escaping: dropped - text a person reads: its words changed, or two of its "
                      "values swapped - a markup attribute with an effect: removed Flip at most", self.testing)

    def test_the_least_sure_items_are_flipped_up_to_the_configured_limit(self):
        self.assertNotIn("Flip a line by hand only", self.testing)
        self.assertIn("flip by hand the items you are least sure of, highest blast radius first", self.testing)
        self.assertIn("Flip at most `mutant.max_mutants` (`factory/config.json`) items a round", self.testing)
        self.assertIn("Never flip the whole list when it is longer than the limit.", self.testing)

    def test_the_limit_is_not_a_number_to_reach(self):
        self.assertIn("a limit and never a number to reach: when you are sure of every item's test, flip nothing",
                      self.testing)

    def test_a_missing_or_invalid_limit_means_no_flips_and_a_log_line(self):
        self.assertIn("When the key is missing or is not a positive whole number, flip nothing and say so in the "
                      "round's Log entry in `build.md`.", self.testing)

    def test_a_flip_that_passes_gets_a_test_or_a_reason_before_any_mark(self):
        self.assertIn("When a flip's test still passes, restore the line, then write a test that fails on the flip, or "
                      "give the reason no test can tell. Write and commit the new test in the job's worktree", self.testing)
        self.assertIn("That rerun is not another flip. Mark an item as flipped only once you saw a test fail on the "
                      "change.", self.testing)

    def test_the_covering_tests_pass_unflipped_in_the_new_worktree_before_a_flip(self):
        self.assertIn("The new worktree holds no ignored files, so run the setup AGENTS.md gives for a fresh checkout "
                      "there when the tests need it. Before you flip in a file, run its covering tests there on the "
                      "unflipped code. While they fail, flip nothing in that file", self.testing)
        self.assertLess(self.testing.index("git worktree add --detach"), self.testing.index("Before you flip in a file"))
        self.assertLess(self.testing.index("Before you flip in a file"), self.testing.index("Make one flip at a time"))

    def test_a_timeout_or_an_early_error_earns_no_mark(self):
        self.assertIn("A timeout, or a test that errors before it reaches the flipped line, is not such a failure.",
                      self.testing)

    def test_flips_happen_only_in_a_scratch_worktree_and_are_never_committed(self):
        self.assertIn("Flip only in the scratch worktree `.worktrees/<job-id>-flips`, never in the job's worktree, and "
                      "never commit a flip. A round with no flips makes no such worktree.", self.testing)
        self.assertIn("The one exception to both rules is your scratch worktree for flips, "
                      "`.worktrees/<job-id>-flips`", flat(section(self.builder, "## Where you work")))

    def test_the_worktree_is_made_after_the_commit_and_a_cleared_leftover_and_removed_before_handing_back(self):
        path = ".worktrees/<job-id>-flips"
        steps = ["Commit the round's code and tests first", f"if [ -L {path} ]; then rm {path}",
                 f"git worktree unlock {path}", f"git worktree remove --force {path} || true", f"rm -rf {path}",
                 "git worktree prune", f"git worktree add --detach {path} <branch>",
                 "Remove the worktree before you hand back, READY or BLOCKED: "
                 f"`cd <main checkout> && git worktree remove --force {path}`"]
        at = -1
        for step in steps:
            with self.subTest(step):
                self.assertIn(step, self.testing[at + 1:])
                at = self.testing.index(step, at + 1)

    def test_the_template_has_the_section_between_validation_and_the_log(self):
        heads = re.findall(r"(?m)^## .+$", self.template)
        at = heads.index("## Validation")
        self.assertEqual(heads[at:at + 3], ["## Validation", "## Branch tests", "## Log"])
        self.assertEqual(section(self.template, "## Branch tests").strip(), self.LINE)

    def test_one_line_per_item_across_the_whole_diff_and_every_round(self):
        self.assertIn(f"one line per item of the flip rule under \"Test\", as `{self.LINE}`", self.bullet)
        self.assertIn("covers the job branch's whole diff against the base, so a later round keeps the list and adds "
                      "its own lines", self.bullet)

    def test_a_later_round_corrects_and_drops_stale_lines(self):
        self.assertIn("It also corrects each line number or test name that changed, and drops an item that is no "
                      "longer in the diff.", self.bullet)

    def test_a_flipped_item_is_marked_with_the_change_made(self):
        self.assertIn("When you flipped the item and that test failed, end the line with "
                      "`, flipped: <the change made>`.", self.bullet)
        self.assertIn("An item of the four kinds that are only for flips gets a line only when you flipped it.",
                      self.bullet)

    def test_a_later_round_flips_only_its_own_items_and_drops_stale_marks(self):
        self.assertIn("A later round flips only among the items it added or changed, and drops the mark from a line "
                      "whose code or test changed since its flip.", self.bullet)

    def test_an_item_no_test_can_tell_gives_the_reason(self):
        self.assertIn("List each item with its test, or the reason no test can tell, under `## Branch tests`",
                      self.testing)
        self.assertIn("An item no test can tell from its flip gives the reason in place of the test name.", self.bullet)

    def test_none_without_such_an_item_or_without_tests(self):
        self.assertIn("Write `None.` when the diff adds or changes no such item, and in a project with no file "
                      "matching `test_paths`", self.bullet)


if __name__ == "__main__":
    unittest.main()
