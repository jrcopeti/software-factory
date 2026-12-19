"""The job and merge conflict setup the resolve and prose tests share."""
from tests.harness import Env

JOB = "001-add-dark-mode"
BRANCH = "feat/issue-1-add-dark-mode-to"
GREEN = {"status": "COMPLETED", "conclusion": "SUCCESS"}
SEED = {"notes.txt": "a\n", "other.txt": "x\n"}


class ConflictEnv(Env):
    """A job whose branch conflicts with the base; defines no setUp."""

    def push_to_main(self, files):
        wt = self.make_worktree("seed", "test/seed")
        self.commit(wt, files)
        self.git("push", "-q", "origin", "test/seed:main", cwd=wt)
        self.git("worktree", "remove", "--force", wt)
        self.git("branch", "-q", "-D", "test/seed")
        self.git("fetch", "-q", "origin")

    def at_job(self, files, stage="approved"):
        self.add_issue(1, "Add dark mode to the app")
        wt = self.make_worktree(JOB, BRANCH)
        self.commit(wt, files)
        self.git("push", "-q", "-u", "origin", BRANCH, cwd=wt)
        self.write_job(stage=stage, branch=BRANCH, round=1, pr=5, worktree=str(wt),
                       agents={"reviewers": ["code", "adversarial"]}, owners={"prose": [], "build": list(files)})
        (self.job_dir(JOB) / "round-1").mkdir()
        (self.job_dir(JOB) / "decision-1.md").write_text("APPROVE\n\nFine.\n")
        self.set_pr(5, checks=[GREEN])
        return wt

    def tip(self):
        return self.git("rev-parse", BRANCH, cwd=self.origin)

    def at_small_conflict(self, mine="a\nmine\n", theirs="a\ntheirs\n"):
        wt = self.at_job({"notes.txt": mine})
        self.push_to_main({"notes.txt": theirs})
        self.head, self.pushed_tip = self.git("rev-parse", "HEAD", cwd=wt), self.tip()
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 3, res.stderr)
        return wt

    def resolve(self, wt, files, commit=True):
        """What the resolver agent does: merge the base, write the files, commit the merge."""
        merge = self.run_cmd(["git", "merge", "--no-edit", "origin/main"], cwd=wt)
        self.assertNotEqual(merge.returncode, 0)
        for name, text in files.items():
            (wt / name).write_text(text)
        self.git("add", "-A", cwd=wt)
        if commit:
            self.git("commit", "-q", "--no-edit", cwd=wt)

    def at_prose_conflict(self):
        self.set_config(prose_paths=["notes.txt"])
        wt = self.at_small_conflict()
        self.resolve(wt, {"notes.txt": "a\nmine\ntheirs\n"})
        return wt
