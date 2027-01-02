"""The job setup and the route-table helpers the stage tests share."""
import json
import os
import re

from tests.harness import TRANSITIONS, Env

JOB = "001-add-dark-mode"
BRANCH = "feat/issue-1-add-dark-mode-to"
ROUTED = {"reviewers": {"code": "sonnet", "adversarial": "sonnet"}}
PR = {"number": 5, "url": "https://example.invalid/pull/5"}
OWNERS = {"prose": [], "build": ["app.py"]}
READ_ONLY_GH = (["pr", "list"], ["pr", "view"], ["issue", "view"])
NO_OWNERS = f"{JOB} has no owners in job.json: it was specced before step 34, so reject it and file the issue again"
PROSE_OWNERS = {"prose": ["README.md"], "build": ["app.py"]}
PROSE_ONLY = {"prose": ["README.md"], "build": []}
GATE = f"factory/bin/gate {JOB}"
WHERE_I_RAN = f"\n## Where I ran\n- Worktree: .worktrees/{JOB}-adversarial\n- Ran: python3 -m unittest → OK\n"
ADVERSARIAL_PASS = "VERDICT: PASS\n" + WHERE_I_RAN
# The command builder.md gives for a conflicted prose or close-out file.
TAKE_BASE_VERSION = 'git show "<merged base>:<base path>" > "<path>"'


class NextEnv(Env):
    """A job with a pushed branch and an open PR, set up in any stage."""

    def setUp(self):
        super().setUp()
        self.set_config(prose_paths=["README.md"])
        self.add_issue(1, "Add dark mode to the app")
        self.fixtures["pr_list"] = [PR]
        self.save_fixtures()
        self.set_pr(5)
        self.d = self.job_dir(JOB)

    # ---- states

    def at(self, stage, **fields):
        """A job in stage with a worktree whose one commit is pushed and an open PR."""
        self.wt = self.make_worktree(JOB, BRANCH)
        self.commit(self.wt, {"app.py": "x = 1\n"})
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        job = {"stage": stage, "branch": BRANCH, "round": 1, "worktree": str(self.wt), "agents": ROUTED,
               "round_head": self.git("rev-parse", "origin/main"), "owners": OWNERS, **fields}
        self.write_job(**job)
        if job["round"]:
            self.write_records()
        for n in range(1, job["round"] + 1):
            (self.d / f"round-{n}").mkdir(exist_ok=True)

    def head(self):
        return self.git("rev-parse", "HEAD", cwd=self.wt)

    def write(self, name, text):
        (self.d / name).write_text(text)

    def checks(self, gate, n=1):
        self.write(f"round-{n}/checks.md", f"GATE: {gate}\nCOMMIT: {self.head()}\n")
        self.write(f"round-{n}/checks.log", "app.py: test failed\n")

    def past_max_fix_passes(self):
        """A job in gate whose fix passes are used up, with a failed gate on a new commit."""
        self.set_config(max_fix_passes=1)
        self.at("gate", pr=5, fix={"head": self.git("rev-parse", "origin/main"), "passes": 1, "rerun": []})
        self.checks("FAIL")

    def to_prose(self):
        self.at("build", owners={"prose": ["README.md"], "build": ["app.py"]})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assertEqual(self.job("advance", JOB, "prose").returncode, 0)

    def review(self, r, text):
        self.write(f"round-1/review-{r}.md", text)

    def drop_owners(self):
        state = self.job_state()
        state.pop("owners")
        self.write_job(**state)

    def ok(self, *args, stdin=None):
        res = self.job(*args, stdin=stdin)
        self.assertEqual(res.returncode, 0, res.stderr)

    def prose_round_two(self, prose_md):
        """A job in prose round 1 with an open PR and this prose.md."""
        self.to_prose()
        self.write_job(**{**self.job_state(), "pr": 5})
        self.write("prose.md", prose_md)

    def base_commit(self, files):
        """A commit on origin/main, fetched into the worktree, from the seed worktree (made on first use)."""
        seed = self.repo / ".worktrees" / "seed"
        if not seed.exists():
            self.make_worktree("seed", "test/seed")
        self.commit(seed, files)
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.git("fetch", "-q", "origin", cwd=self.wt)

    def push(self, files):
        """A commit on the worktree, pushed."""
        self.commit(self.wt, files)
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)

    def on_conflict_merge(self, **fields):
        """Feedback starts round 2 of a needs-human job on the conflict merge of the base commits made since."""
        self.write_job(**{**self.job_state(), "stage": "needs-human", **fields})
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual(self.job_state()["round_head"], self.head())
        self.assertEqual(self.git("rev-parse", "HEAD^2", cwd=self.wt), self.git("rev-parse", "origin/main"))
        self.read_merged_base()

    def read_merged_base(self):
        """Keep the commit the builder's prompt says `job` merged."""
        self.merged_base = re.search(r"`job` merged (\w+) of origin/main", self.job("next", JOB).stdout)[1]

    def base_renames_a_marked_file(self, old, new, **fields):
        """Round 3 after a builder blocked with markers left in old: the base renamed old to new, and the clean merge of
        that moved the markers to new. Returns origin's head of the branch from before the conflict merge."""
        lines = [f"line {i} = {i}\n" for i in range(12)]
        seed = self.make_worktree("seed", "test/seed")
        self.commit(seed, {old: "".join(lines)})
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.at("build", pr=5, **fields)
        self.push({old: "".join(["ours = 1\n", *lines[1:]])})
        pushed, based = self.head(), "".join(["base = 1\n", *lines[1:]])
        self.base_commit({old: based})
        self.on_conflict_merge()
        self.assertIn(f"left conflict markers in {old}:", self.job("next", JOB).stdout)
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nwhich line?\n")
        self.ok("advance", JOB)
        self.base_commit({old: None, new: based})
        self.ok("feedback", JOB, stdin="Keep ours.\n")
        self.assertIn("<<<<<<< HEAD\n", (self.wt / new).read_text())
        self.merged_base = self.git("rev-parse", "HEAD^2", cwd=self.wt)[:7]
        return pushed

    def take_base_version(self, path, base_path=None):
        """Run the command builder.md gives for a conflicted prose or close-out file, and commit and push it."""
        command = TAKE_BASE_VERSION
        for name, value in (("<merged base>", self.merged_base), ("<base path>", base_path or path), ("<path>", path)):
            command = command.replace(name, value)
        res = self.run_cmd(["sh", "-c", command], cwd=self.wt)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.push({})

    def assert_fails(self, text):
        """next exits non-zero with text in its error and prints no route."""
        res = self.job("next", JOB)
        self.assertNotEqual(res.returncode, 0, res.stdout)
        self.assertIn(text, res.stderr)
        self.assertNotIn("stage:", res.stdout)

    # ---- the check

    def snapshot(self):
        files = {p.relative_to(self.d): p.read_bytes() for p in self.d.rglob("*") if p.is_file()}
        refs = self.git("for-each-ref", "--format=%(refname) %(objectname)", cwd=self.origin)
        return self.job_bytes(), files, refs, len(self.gh_calls())

    def assert_next(self, stage, run, prompt, advance=True):
        """next prints these lines and changes nothing; advance accepts the named stage when it is a move."""
        old = self.job_state()["stage"]
        job_json, files, refs, calls = self.snapshot()
        res = self.job("next", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stdout.splitlines(), [f"stage: {stage}", f"run: {run}", f"prompt: {prompt}"])
        after = self.snapshot()
        self.assertEqual(after[0], job_json, "next changed job.json")
        self.assertEqual(after[1], files, "next wrote a file in the job folder")
        self.assertEqual(after[2], refs, "next moved an origin ref")
        for call in self.gh_calls()[calls:]:
            self.assertIn(call[:2], READ_ONLY_GH, f"next made a gh call that isn't read-only: {call}")
        if advance and stage != old:
            res = self.job("advance", JOB, stage)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(self.job_state()["stage"], stage)

    def spec(self, brief="## Docs brief\nnone\n"):
        self.at("spec", round=0)
        self.write("spec.md", "# Spec\n\n## Files\napp.py\n\n" + brief
                   + "\n## Acceptance criteria\n1. [build] app.py works. Verify: run it\n")

    def changes(self, n):
        self.at("review", pr=5, round=n)
        self.write(f"round-{n}/review-code.md", "VERDICT: CHANGES\n\n## Findings\n1. [build] fix it\n")
        self.write(f"round-{n}/review-adversarial.md", ADVERSARIAL_PASS)

    def small_conflict(self, **fields):
        """An approved job whose recorded small conflict starts at the worktree's real HEAD."""
        self.set_config(conflicts={"small_lines": 20, "model": "resolver-model"})
        self.at("approved", pr=5)
        sc = {"base": "a" * 40, "head": self.head(), "files": ["app.py"], "lines": 2, "small_lines": 20, **fields}
        self.write_job(**{**self.job_state(), "small_conflict": sc})


class RouteEnv(NextEnv):
    """The helpers of the route table tests."""

    def events(self):
        path = self.d / "events.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def assert_route(self, stage, run):
        """next names stage and run; each other target is refused with job.json unchanged and no event;
        `advance <id>` takes stage and logs exactly one event for it."""
        old = self.job_state()["stage"]
        self.assert_refused(stage, run, TRANSITIONS[old] - {stage})
        before = self.events()
        self.ok("advance", JOB)
        state = self.job_state()
        self.assertEqual(state["stage"], stage)
        new = self.events()[len(before):]
        self.assertEqual(len(new), 1, new)
        self.assertEqual(set(new[0]), {"at", "kind", "from", "to", "round"})
        self.assertEqual([new[0][k] for k in ("kind", "from", "to", "round")], ["advance", old, stage, state["round"]])
        self.assertRegex(new[0]["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d+Z$")

    def assert_refused(self, stage, run, targets):
        """next names stage and run, and advance refuses each of targets with job.json unchanged and no event."""
        lines = self.job("next", JOB).stdout.splitlines()
        self.assertEqual(lines[:2], [f"stage: {stage}", f"run: {run}"])
        for other in sorted(targets):
            with self.subTest(refused=other):
                before, events = self.job_bytes(), self.events()
                res = self.job("advance", JOB, other)
                self.assertNotEqual(res.returncode, 0, f"next picks {stage}, but advance took {other}")
                self.assertIn(f"stage: {stage}", res.stderr)
                self.assertEqual(self.job_bytes(), before)
                self.assertEqual(self.events(), events)

    def reviewed(self, code, n=1, owners=PROSE_OWNERS):
        """A review round n where review-code.md says code and review-adversarial.md passes, and the prose-writer
        last ran in round 1 when the job has prose files."""
        prose = {"prose": {"head": "0" * 40, "files": owners["prose"], "mode": "brief", "round": 1, "briefed": 0}}
        self.at("review", pr=5, round=n, owners=owners, **(prose if owners["prose"] else {}))
        self.write(f"round-{n}/review-code.md", code)
        self.write(f"round-{n}/review-adversarial.md", ADVERSARIAL_PASS)

    def ready_build(self, n):
        """The builder's round n: a pushed commit and a READY build.md."""
        self.push({"app.py": f"x = {n}0\n"})
        self.write("build.md", "STATUS: READY\n\n# Build\n")

    def stages(self):
        return [e["to"] for e in self.events()]

    def feedback_round(self, prose_ran=True):
        """Round 1 blocked at build, after the prose-writer ran in it or before, the owner's feedback, and a READY
        build in round 2."""
        self.at("build", pr=5, owners=PROSE_OWNERS)
        if prose_ran:
            self.write_job(**{**self.job_state(), "prose": {"head": self.head(), "files": ["README.md"],
                                                            "mode": "brief", "round": 1, "briefed": 0}})
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nwhich colour?\n")
        self.ok("advance", JOB)
        self.ok("feedback", JOB, stdin="Use dark grey.\n")
        self.ready_build(2)

    def assert_unblocked_only_by_feedback(self, n):
        """A needs-human job with feedback-1.md older than its move there: advance build is refused, job feedback works."""
        self.write("feedback-1.md", "# Feedback 1\n\nold\n")
        old = self.events()[-1]["at"]
        os.utime(self.d / "feedback-1.md", (0, 0))
        before = self.job_bytes()
        res = self.job("advance", JOB, "build")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn(f"job feedback {JOB}", res.stderr)
        self.assertEqual(self.job_bytes(), before)
        self.assertEqual(self.events()[-1]["at"], old)
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assert_next("build", "builder", f"<header> Build round {n + 1}. The user gave feedback: read "
                                             f"feedback-2.md and address it, push, and update build.md for round {n + 1}.")

    def assert_feedback_runs_the_approver_again(self, stage, decision):
        """A job in stage with this decision-1.md, sent back with feedback: the decision stays where it is and the
        approver runs after the next round passes review."""
        self.at(stage, pr=5)
        self.write("decision-1.md", decision)
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual(self.job_state()["round"], 2)
        self.assertEqual((self.d / "decision-1.md").read_text(), decision)
        self.assertFalse((self.d / "decision.md").exists())
        self.ready_build(2)
        self.ok("advance", JOB)
        self.checks("PASS", 2)
        self.ok("advance", JOB)
        self.write("round-2/review-code.md", "VERDICT: PASS\n")
        self.write("round-2/review-adversarial.md", ADVERSARIAL_PASS)
        self.ok("advance", JOB)
        self.assertEqual(self.stages(), ["build", "gate", "review", "approve"])
        self.assert_next("approve", "approver", "<header> PR: #5. Final round: 2.")

    def assert_a_failed_feedback_keeps_the_decision(self, stage, decision):
        """A job in stage whose feedback move fails on gh keeps decision-1.md, so job feedback can be retried."""
        self.at(stage, pr=5)
        self.write("decision-1.md", decision)
        self.fixtures["fail"] = [["issue", "edit"]]
        self.save_fixtures()
        res = self.job("feedback", JOB, stdin="Go on.\n")
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.job_state()["stage"], stage)
        self.assertEqual((self.d / "decision-1.md").read_text(), decision)
        self.assertFalse((self.d / "decision.md").exists())
        self.assertEqual(list(self.d.glob("feedback-*.md")), [])
        self.fixtures["fail"] = []
        self.save_fixtures()
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual(self.job_state()["stage"], "build")
        self.assertEqual((self.d / "decision-1.md").read_text(), decision)
        self.assertFalse((self.d / "decision.md").exists())

    def refuse_feedback_on_save(self):
        """Runs job feedback with an events.jsonl that can't be appended, so save refuses the move."""
        events = self.d / "events.jsonl"
        events.write_text("")
        os.chmod(events, 0o444)
        try:
            res = self.job("feedback", JOB, stdin="Go on.\n")
        finally:
            os.chmod(events, 0o644)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("could not log the move to events.jsonl", res.stderr)
        self.assertEqual(self.job_state()["stage"], "approved")
        self.assertEqual(list(self.d.glob("feedback-*.md")), [])


class BehindTheBaseEnv(RouteEnv):
    """A waiting job whose base moved on."""

    def conflict(self):
        """The prompt's sentence on a conflict merge in app.py."""
        return (f" `job` merged {self.on_origin('main')[:7]} of origin/main and left conflict markers in app.py: "
                "resolve them by editing the files before the round's other work, and never run a merge.")

    def parked(self, stage="needs-human", base={"other.py": "y = 1\n"}, **fields):
        """A waiting job whose base moved on by a commit of these files, with origin/main stale in the checkout."""
        self.at(stage, owners=PROSE_OWNERS, **fields)
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        old = self.git("rev-parse", "origin/main")
        self.base_commit(base)
        self.git("update-ref", "refs/remotes/origin/main", old)

    def on_origin(self, ref=BRANCH):
        return self.run_cmd(["git", "rev-parse", "-q", "--verify", f"refs/heads/{ref}"], cwd=self.origin).stdout.strip()

    def assert_no_merge_left(self):
        res = self.run_cmd(["git", "rev-parse", "-q", "--verify", "MERGE_HEAD"], cwd=self.wt)
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.git("status", "--porcelain", "--untracked-files=no", cwd=self.wt), "")

    def seeded(self, files):
        """The seed worktree, with these files pushed to main before the branch starts."""
        seed = self.make_worktree("seed", "test/seed")
        self.commit(seed, files)
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        return seed
