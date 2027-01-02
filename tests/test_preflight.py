"""factory/bin/preflight's checks, one class per check."""

import json
import os
import re
import sys
import unittest

from tests.harness import SOURCE, Env

SKILL = "adversarial" + "-tester"  # split, so this file doesn't match its own grep
AGENTS = ["reviewer-ui", "reviewer-ux", "approver"]


class AgentBrowserTest(Env):
    def lines(self):
        r = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight", "--offline"])
        return [x for x in (r.stdout + r.stderr).splitlines() if "agent-browser" in x]

    def test_fails_naming_the_install_commands_when_not_on_path(self):
        self.set_config(frontend=True)
        dirs = [self.tmp / "fakebin"] + [d for d in os.environ["PATH"].split(os.pathsep)
                                          if not os.path.exists(os.path.join(d, "agent-browser"))]
        self.env["PATH"] = os.pathsep.join(str(d) for d in dirs)
        lines = self.lines()
        self.assertEqual(len(lines), 1, lines)
        self.assertTrue(lines[0].startswith("FAIL"), lines[0])
        self.assertIn("npm install -g agent-browser", lines[0])
        self.assertIn("agent-browser install", lines[0])

    def test_ok_with_agent_browser_on_path(self):
        self.set_config(frontend=True)
        fake = self.tmp / "tool"
        fake.mkdir()
        (fake / "agent-browser").write_text("#!/bin/sh\nexit 0\n")
        (fake / "agent-browser").chmod(0o755)
        self.env["PATH"] = f"{fake}{os.pathsep}{self.env['PATH']}"
        lines = self.lines()
        self.assertEqual(len(lines), 1, lines)
        self.assertTrue(lines[0].startswith("ok"), lines[0])

    def test_says_nothing_when_frontend_is_false(self):
        self.set_config(frontend=False)
        self.assertEqual(self.lines(), [])

    def test_agents_name_the_not_looked_at_rule(self):
        for name in AGENTS:
            text = (SOURCE / f".claude/agents/{name}.md").read_text()
            self.assertIn("not looked at in a browser", text, name)


class EscalateWarningTest(Env):
    def lines(self):
        r = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight", "--offline"])
        return [x for x in (r.stdout + r.stderr).splitlines() if "escalate_paths" in x]

    def assert_warns(self):
        lines = self.lines()
        self.assertEqual(len(lines), 1, lines)
        self.assertTrue(lines[0].startswith("warn "), lines[0])
        self.assertIn(".github/*", lines[0])
        self.assertIn("factory/config.json", lines[0])

    def test_warns_when_the_list_lacks_the_entry(self):
        self.set_config(escalate_paths=[".claude/*", "AGENTS.md"])
        self.assert_warns()

    def test_warns_when_the_key_is_missing(self):
        path = self.repo / "factory" / "config.json"
        config = json.loads(path.read_text())
        config.pop("escalate_paths", None)
        path.write_text(json.dumps(config, indent=2) + "\n")
        self.assert_warns()

    def test_silent_with_the_entry(self):
        self.set_config(escalate_paths=[".claude/*", ".github/*"])
        self.assertEqual(self.lines(), [])

    def test_the_warning_does_not_change_the_exit_code(self):
        preflight = [sys.executable, self.repo / "factory" / "bin" / "preflight", "--offline"]
        self.set_config(escalate_paths=[".github/*"])
        with_entry = self.run_cmd(preflight).returncode
        self.set_config(escalate_paths=[])
        self.assertEqual(with_entry, self.run_cmd(preflight).returncode)


class BaseBranchTest(Env):
    def setUp(self):
        super().setUp()
        self.other = self.tmp / "other"
        self.run_cmd(["git", "clone", "-q", self.origin, self.other], cwd=self.tmp)
        self.pushed = 0

    def preflight(self, *args):
        return self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight", *args])

    def base_lines(self, res):
        return [x for x in res.stdout.splitlines() if x.startswith(("warn base:", "ok   base:"))]

    def warns(self, res):
        return [x for x in self.base_lines(res) if x.startswith("warn base:")]

    def push_from_other(self, count):
        for _ in range(count):
            self.pushed += 1
            self.commit(self.other, {f"remote-{self.pushed}.txt": "x\n"}, f"remote {self.pushed}")
        self.git("push", "-q", "origin", "main", cwd=self.other)

    def test_level_prints_ok_and_no_warning(self):
        res = self.preflight()
        self.assertEqual(self.warns(res), [], res.stdout)
        self.assertEqual(self.base_lines(res), ["ok   base: local main is up to date with origin/main"], res.stdout)

    def test_only_ahead_prints_ok(self):
        self.commit(self.repo, {"local.txt": "x\n"}, "local")
        res = self.preflight()
        self.assertEqual(self.warns(res), [], res.stdout)
        self.assertEqual(len(self.base_lines(res)), 1, res.stdout)

    def test_behind_warns_once_and_keeps_the_exit_code(self):
        level = self.preflight().returncode
        self.push_from_other(2)
        res = self.preflight()
        self.assertEqual(self.base_lines(res), self.warns(res))
        self.assertEqual(self.warns(res),
                         ["warn base: local main is 2 commits behind origin/main; run git merge --ff-only refs/remotes/origin/main"], res.stdout)
        self.assertEqual(res.returncode, level)

    def test_one_commit_behind_warns(self):
        self.push_from_other(1)
        res = self.preflight()
        self.assertEqual(self.base_lines(res),
                         ["warn base: local main is 1 commits behind origin/main; run git merge --ff-only refs/remotes/origin/main"], res.stdout)

    def run_the_named_command(self):
        """Run the command the behind line names, which the skill runs too."""
        line = self.warns(self.preflight())[0]
        res = self.run_cmd(line.split("; run ", 1)[1].split())
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_the_named_command_fast_forwards_a_base_with_no_upstream(self):
        self.git("branch", "-q", "--set-upstream-to", "origin/main", "main")
        self.git("branch", "--unset-upstream", "main")
        self.push_from_other(2)
        self.run_the_named_command()
        self.assertEqual(self.base_lines(self.preflight()), ["ok   base: local main is up to date with origin/main"])

    def test_the_named_command_lands_on_origin_base_whatever_the_upstream(self):
        self.git("switch", "-q", "-c", "dev")
        self.commit(self.repo, {"dev.txt": "x\n"}, "dev")
        self.git("push", "-q", "origin", "dev")
        self.git("switch", "-q", "main")
        self.git("branch", "-q", "--set-upstream-to", "origin/dev", "main")
        self.push_from_other(2)
        self.run_the_named_command()
        self.assertEqual(self.git("rev-parse", "main"), self.git("rev-parse", "refs/remotes/origin/main"))

    def test_the_named_command_skips_a_local_branch_named_origin_base(self):
        self.git("switch", "-q", "-c", "origin/main")  # a slip that makes the short name origin/main ambiguous
        self.commit(self.repo, {"stray.txt": "x\n"}, "stray")
        self.git("switch", "-q", "main")
        self.push_from_other(1)
        self.run_the_named_command()
        self.assertEqual(self.git("rev-parse", "main"), self.git("rev-parse", "refs/remotes/origin/main"))
        self.assertFalse((self.repo / "stray.txt").exists())

    def test_the_named_command_names_the_configured_base(self):
        self.set_config(base_branch="trunk")
        self.git("switch", "-q", "-c", "trunk")
        self.git("push", "-q", "origin", "trunk")
        self.git("fetch", "-q", "origin", cwd=self.other)
        self.git("switch", "-q", "trunk", cwd=self.other)
        for n in range(2):
            self.commit(self.other, {f"trunk-{n}.txt": "x\n"}, f"trunk {n}")
        self.git("push", "-q", "origin", "trunk", cwd=self.other)
        self.assertEqual(self.warns(self.preflight()),
                         ["warn base: local trunk is 2 commits behind origin/trunk; run git merge --ff-only refs/remotes/origin/trunk"])
        self.run_the_named_command()
        self.assertEqual(self.base_lines(self.preflight()), ["ok   base: local trunk is up to date with origin/trunk"])

    def test_one_ahead_and_one_behind_is_diverged(self):
        self.push_from_other(1)
        self.commit(self.repo, {"local.txt": "x\n"}, "local")
        res = self.preflight()
        self.assertEqual(self.base_lines(res),
                         ["warn base: local main has diverged from origin/main: 1 commits ahead and 1 behind"], res.stdout)

    def test_a_tag_named_like_the_base_is_not_another_branch(self):
        self.git("tag", "main")
        res = self.preflight("--offline")
        self.assertEqual([x for x in self.warns(res) if "checkout is on" in x], [], res.stdout)

    def test_behind_is_found_when_the_fetch_refspec_skips_the_base(self):
        self.git("config", "remote.origin.fetch", "+refs/heads/dev:refs/remotes/origin/dev")
        self.push_from_other(2)
        res = self.preflight()
        self.assertEqual(self.base_lines(res),
                         ["warn base: local main is 2 commits behind origin/main; run git merge --ff-only refs/remotes/origin/main"], res.stdout)

    def test_a_force_pushed_origin_is_diverged_not_a_failed_fetch(self):
        self.push_from_other(1)
        self.git("fetch", "-q", "origin")
        self.git("merge", "-q", "--ff-only", "origin/main")
        self.git("reset", "-q", "--hard", "HEAD~1", cwd=self.other)
        self.commit(self.other, {"rewritten.txt": "x\n"}, "rewritten")  # in place of the one local main already has
        self.git("push", "-q", "-f", "origin", "main", cwd=self.other)
        res = self.preflight()
        self.assertEqual(self.base_lines(res),
                         ["warn base: local main has diverged from origin/main: 1 commits ahead and 1 behind"], res.stdout)

    def test_diverged_names_both_counts(self):
        self.push_from_other(2)
        self.commit(self.repo, {"local.txt": "x\n"}, "local")
        res = self.preflight()
        lines = self.warns(res)
        self.assertEqual(len(self.base_lines(res)), 1, res.stdout)
        self.assertIn("diverged", lines[0])
        self.assertIn("1 commits ahead", lines[0])
        self.assertIn("2 behind", lines[0])

    def test_another_branch_is_named_with_every_flag(self):
        self.git("switch", "-q", "-c", "feature/x")
        for args in ((), ("--planning",), ("--offline",)):
            lines = [x for x in self.warns(self.preflight(*args)) if "checkout" in x]
            self.assertEqual(lines, ["warn base: the checkout is on feature/x, not main"], args)

    def test_a_detached_head_counts_as_another_branch(self):
        self.git("switch", "-q", "--detach")
        lines = [x for x in self.warns(self.preflight("--offline")) if "checkout" in x]
        self.assertEqual(lines, ["warn base: the checkout is on a detached HEAD, not main"])

    def test_an_unfetchable_origin_warns_once_and_keeps_the_exit_code(self):
        level = self.preflight().returncode
        self.git("remote", "set-url", "origin", str(self.tmp / "missing.git"))
        res = self.preflight()
        lines = self.base_lines(res)
        self.assertEqual(len(lines), 1, res.stdout)
        self.assertTrue(lines[0].startswith("warn base: git fetch origin main failed"), lines[0])
        self.assertIn("using the checkout as it is", lines[0])
        self.assertEqual(res.returncode, level)

    def test_a_missing_local_base_warns_it_cant_compare(self):
        self.git("switch", "-q", "-c", "feature/x")
        self.git("branch", "-q", "-D", "main")
        res = self.preflight()
        self.assertEqual(len([x for x in self.warns(res) if "can't compare" in x]), 1, res.stdout)

    def test_offline_neither_fetches_nor_compares(self):
        before = self.git("rev-parse", "refs/remotes/origin/main")
        level = self.preflight("--offline").returncode
        self.push_from_other(2)
        res = self.preflight("--offline")
        self.assertEqual(self.base_lines(res), [], res.stdout)
        self.assertEqual(self.git("rev-parse", "refs/remotes/origin/main"), before)
        self.assertEqual(res.returncode, level)

    def test_the_lines_print_with_planning_too(self):
        self.push_from_other(2)
        self.git("switch", "-q", "-c", "feature/x")
        res = self.preflight("--planning")
        self.assertEqual(self.warns(res), [
            "warn base: the checkout is on feature/x, not main",
            "warn base: local main is 2 commits behind origin/main; run git merge --ff-only refs/remotes/origin/main"], res.stdout)
        self.git("switch", "-q", "main")
        self.commit(self.repo, {"local.txt": "x\n"}, "local")
        self.assertTrue([x for x in self.warns(self.preflight("--planning")) if "diverged" in x])
        self.git("remote", "set-url", "origin", str(self.tmp / "missing.git"))
        self.assertTrue([x for x in self.warns(self.preflight("--planning")) if "fetch" in x])


class ObjectFormatTest(Env):
    def line(self):
        r = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight", "--offline"])
        lines = [x for x in (r.stdout + r.stderr).splitlines() if "SHA-1" in x]
        self.assertEqual(len(lines), 1, r.stdout + r.stderr)
        return lines[0], r.returncode

    def test_ok_in_a_sha1_repository(self):
        line, _ = self.line()
        self.assertTrue(line.startswith("ok"), line)

    def test_fails_in_a_sha256_repository(self):
        other = self.tmp / "sha256"
        self.git("init", "-q", "--object-format=sha256", str(other))
        self.env["GIT_DIR"] = str(other / ".git")
        line, code = self.line()
        self.assertTrue(line.startswith("FAIL"), line)
        self.assertIn("sha256", line)
        self.assertEqual(code, 1)


class SkillsTest(Env):
    def test_frontend_project_is_not_asked_for_verify_in_browser(self):
        self.set_config(frontend=True)
        r = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight", "--offline"])
        for line in (r.stdout + r.stderr).splitlines():
            self.assertNotIn("verify-in-browser", line)


class PreflightDashboardTest(Env):
    def fails(self, key="pr_state_cache_seconds", **config):
        self.set_config(**config)
        res = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight", "--offline"])
        return [l for l in res.stdout.splitlines() if l.startswith("FAIL") and key in l]

    def test_out_of_range_fails(self):
        for n in (29, 301, 10):
            self.assertTrue(self.fails(dashboard={"pr_state_cache_seconds": n}), n)

    def test_in_range_or_absent_passes(self):
        for n in (30, 60, 300):
            self.assertEqual(self.fails(dashboard={"pr_state_cache_seconds": n}), [], n)
        self.assertEqual(self.fails(dashboard={}), [])
        self.assertEqual(self.fails(dashboard=None), [])

    def test_archive_after_days_not_a_whole_number_from_0_fails(self):
        for n in (-1, True, 1.5, "7", None):
            [line] = self.fails("archive_after_days", dashboard={"archive_after_days": n})
            self.assertIn("set dashboard.archive_after_days to a whole number of days, 0 or more", line)

    def test_archive_after_days_from_0_or_absent_passes(self):
        for n in (0, 7):
            self.assertEqual(self.fails("archive_after_days", dashboard={"archive_after_days": n}), [], n)
        self.assertEqual(self.fails("archive_after_days", dashboard={"pr_state_cache_seconds": 60}), [])
        self.assertEqual(self.fails("archive_after_days", dashboard=None), [])


class PreflightSpecTest(Env):
    def test_a_routed_spec_reviewer_has_its_agent_file(self):
        agents = self.repo / ".claude" / "agents"
        agents.mkdir(parents=True)
        for src in (SOURCE / ".claude/agents").glob("*.md"):
            (agents / src.name).write_text(src.read_text())
        config = json.loads((self.repo / "factory/config.json").read_text())
        for level in config["routing"].values():
            level["spec"] = "sonnet"
        self.set_config(routing=config["routing"])
        res = self.run_cmd(["python3", self.repo / "factory/bin/preflight"])
        [line] = [l for l in res.stdout.splitlines() if "a model in config.json for each agent" in l]
        self.assertTrue(line.startswith("ok"), line)
        (agents / "reviewer-spec.md").unlink()
        res = self.run_cmd(["python3", self.repo / "factory/bin/preflight"])
        [line] = [l for l in res.stdout.splitlines() if "a model in config.json for each agent" in l]
        self.assertFalse(line.startswith("ok"), line)


class AdversarialPreflightTest(Env):
    def test_passes_without_the_skill(self):
        # The fake HOME has no skills at all, so preflight fails on others (pr-tour, labels); what matters is
        # that it reached the skill checks and none of them asks for the copied skill.
        for name in ("pr-tour", "humanizer"):
            skill = self.tmp / ".agents/skills" / name
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text("---\nname: x\n---\n")
        res = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight"])
        self.assertNotIn("Traceback", res.stderr)
        self.assertRegex(res.stdout, r"(?m)^ok\s+skill pr-tour$")
        self.assertNotIn(SKILL, res.stdout + res.stderr)
        self.assertNotRegex(res.stdout, r"(?m)^FAIL\s+skill (?!.* model matches )")


class ProsePreflightTest(Env):
    def preflight(self):
        res = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight"])
        return res, res.stdout.splitlines()

    def test_a_missing_model_key_fails_and_names_the_writer(self):
        config = json.loads((self.repo / "factory" / "config.json").read_text())
        config["models"].pop("prose-writer")
        self.set_config(models=config["models"])
        _, lines = self.preflight()
        [line] = [l for l in lines if "a model in config.json for each agent" in l]
        self.assertTrue(line.startswith("FAIL"), line)
        self.assertIn("prose-writer", line)

    def test_humanizer_is_checked_only_with_prose_paths(self):
        self.set_config(prose_paths=["README.md"])
        res, lines = self.preflight()
        [line] = [l for l in lines if "skill humanizer" in l]
        self.assertTrue(line.startswith("FAIL"), line)
        self.assertEqual(res.returncode, 1)
        skill = self.tmp / ".agents" / "skills" / "humanizer" / "SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("---\nname: humanizer\n---\n")
        [line] = [l for l in self.preflight()[1] if "skill humanizer" in l]
        self.assertTrue(line.startswith("ok"), line)
        for paths in ([], None):
            skill.unlink()
            if paths is None:
                config = json.loads((self.repo / "factory" / "config.json").read_text())
                config.pop("prose_paths")
                (self.repo / "factory" / "config.json").write_text(json.dumps(config))
            else:
                self.set_config(prose_paths=paths)
            self.assertEqual([l for l in self.preflight()[1] if "skill humanizer" in l], [])
            skill.write_text("---\nname: humanizer\n---\n")


class SkillModelsTest(Env):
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


class MutantPreflightTest(Env):
    def setUp(self):
        super().setUp()
        self.config = json.loads((self.repo / "factory" / "config.json").read_text())
        medium = self.config["routing"]["medium"]
        medium["mutant"] = next(iter(medium.values()))  # beside the other reviewers, on one of their models

    def preflight(self):
        (self.repo / "factory" / "config.json").write_text(json.dumps(self.config, indent=2) + "\n")
        res = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight", "--offline"])
        lines = [l for l in (res.stdout + res.stderr).splitlines()
                 if any(key in l for key in ("test_paths", "mutant.max_mutants", "routing."))]
        return res, lines

    def assert_fails(self, key):
        res, lines = self.preflight()
        failing = [l for l in lines if l.startswith("FAIL")]
        self.assertEqual(len(failing), 1, lines)
        self.assertIn(key, failing[0])
        self.assertIn("templates/config.json", failing[0])
        self.assertEqual(res.returncode, 1)

    def test_missing_test_paths_fails(self):
        self.config.pop("test_paths")
        self.assert_fails("test_paths")

    def test_empty_test_paths_fails(self):
        self.config["test_paths"] = []
        self.assert_fails("test_paths")

    def test_missing_max_mutants_fails(self):
        self.config["mutant"].pop("max_mutants")
        self.assert_fails("mutant.max_mutants")

    def test_zero_max_mutants_fails(self):
        self.config["mutant"]["max_mutants"] = 0
        self.assert_fails("mutant.max_mutants")

    def test_string_max_mutants_fails(self):
        self.config["mutant"]["max_mutants"] = "10"
        self.assert_fails("mutant.max_mutants")

    def test_a_risk_routing_only_mutant_fails(self):
        self.config["routing"]["low"] = {"mutant": self.config["routing"]["medium"]["mutant"]}
        self.assert_fails("routing.low")

    def test_all_three_right_pass(self):
        res, lines = self.preflight()
        self.assertEqual([l for l in lines if l.startswith("FAIL")], [], lines)
        for key in ("test_paths", "mutant.max_mutants", "routing."):
            self.assertEqual(len([l for l in lines if l.startswith("ok") and key in l]), 1, lines)

    def test_nothing_checked_when_mutant_is_not_routed(self):
        for reviewers in self.config["routing"].values():
            reviewers.pop("mutant", None)
        self.config.pop("test_paths")
        self.config.pop("mutant")
        res, _ = self.preflight()
        out = res.stdout + res.stderr
        self.assertNotIn("Traceback", out)
        self.assertNotIn("test_paths", out)
        self.assertNotIn("max_mutants", out)


class RecheckPreflightTest(Env):
    def setUp(self):
        super().setUp()
        self.agent = self.repo / ".claude" / "agents" / "recheck.md"
        self.agent.parent.mkdir(parents=True, exist_ok=True)
        self.agent.write_text((SOURCE / ".claude/agents/recheck.md").read_text())

    def recheck_lines(self, block):
        config = json.loads((self.repo / "factory" / "config.json").read_text())
        config.pop("recheck", None)
        if block is not None:
            config["recheck"] = block
        (self.repo / "factory" / "config.json").write_text(json.dumps(config))
        res = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight", "--offline"])
        self.assertNotIn("Traceback", res.stderr)
        return [l for l in res.stdout.splitlines() if "recheck" in l]

    def test_no_block_or_off_prints_no_recheck_line(self):
        self.assertEqual(self.recheck_lines(None), [])
        self.assertEqual(self.recheck_lines({"enabled": False}), [])

    def test_only_a_real_true_turns_it_on(self):
        for enabled in ("true", 1):
            self.assertEqual(self.recheck_lines({"enabled": enabled, "model": "two words"}), [], enabled)
        self.agent.unlink()
        self.assertEqual(self.recheck_lines({"enabled": 1, "model": "opus"}), [])

    def test_enabled_without_a_model_fails(self):
        for block in ({"enabled": True}, {"enabled": True, "model": 3}, {"enabled": True, "model": "two words"}):
            [line] = [l for l in self.recheck_lines(block) if l.startswith("FAIL")]
            self.assertIn("set recheck.model to a model name", line)

    def test_only_a_name_the_agent_tool_takes_passes(self):
        for model in ("sonnet", "claude-opus-5-5[1m]", "opus[1m]"):
            lines = self.recheck_lines({"enabled": True, "model": model})
            self.assertTrue(all(l.startswith("ok") for l in lines), (model, lines))
        for model in ("", "  ", "my model", "a=b", "--x", "-", "[", "a:b", "a@b", "a/b"):
            [line] = [l for l in self.recheck_lines({"enabled": True, "model": model}) if l.startswith("FAIL")]
            self.assertIn("set recheck.model to a model name", line, model)

    def test_lib_config_holds_the_only_model_name_rule(self):
        config = (SOURCE / "factory" / "lib" / "config.py").read_text()
        self.assertEqual(1, len(re.findall(r'^MODEL_NAME = re\.compile\(r".*?"\)', config, re.M)))
        self.assertNotIn("MODEL_NAME =", (SOURCE / "factory" / "bin" / "preflight").read_text())

    def test_enabled_without_the_agent_file_fails(self):
        self.agent.unlink()
        [line] = [l for l in self.recheck_lines({"enabled": True, "model": "opus"}) if l.startswith("FAIL")]
        self.assertIn(".claude/agents/recheck.md is missing", line)

    def test_enabled_with_a_model_and_the_file_passes(self):
        lines = self.recheck_lines({"enabled": True, "model": "opus"})
        self.assertEqual(len(lines), 2, lines)
        self.assertTrue(all(l.startswith("ok") for l in lines), lines)


class OldConflictsBlockTest(Env):
    def preflight(self, **config):
        self.set_config(**config)
        res = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight", "--offline"])
        return res.returncode, res.stdout, res.stderr

    def test_a_conflicts_block_changes_nothing(self):
        before = self.preflight()
        for block in ({"small_lines": 20, "model": "sonnet"}, {"small_lines": 0, "model": "two words"}, 5, None):
            with self.subTest(block=block):
                after = self.preflight(conflicts=block)
                self.assertEqual(after, before)
                self.assertNotIn("conflicts", after[1] + after[2])


if __name__ == "__main__":
    unittest.main()
