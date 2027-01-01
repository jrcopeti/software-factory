# 18. The base reaches a job's branch by a clean merge or in a round

Status: accepted, 2026-12-29

amended_by: the close-out plan, 2027-01-01. The first version said the builder merges the base when it
conflicts. Now `job` commits that merge with git's conflict markers left in, and the builder resolves
the markers by editing. A conflict git can't mark goes to the owner.

Until now one command brought the base into a job's branch. `job sync-base` merged the base in the
job's worktree, resolved conflicts in three files by script, handed a small conflict in any other
file to a resolver agent, ran the gate on the merge, pushed it, and put the branch back when any of
that failed. It ran before the owner's feedback and inside `job merge`, whenever the branch was
behind, conflict or not.

Each of those merges put a commit on the branch outside any round. The factory then had to decide,
for every mix of the job's stage, the gate's result and the push's result, whether that commit was
safe. It kept the answer in `job.json`: a flag for a round no reviewer saw, the record of a small
conflict, the list of bases a resolver had tried. Every step that fixed one mix left the next one for
a reviewer to find.

[ADR 17](0017-jobs-dont-write-shared-records.md) takes the shared records out of job pull requests.
After it, a conflict with the base is rare and always means that two changes touch the same code.
That makes a simpler rule possible.

**A merge of the base that git makes without a conflict is not new work.** A script may make it when
a round starts, and GitHub may make it on the pull request. Nobody reviews it. A script can prove a
commit is one: it is a merge whose second parent is on the base and whose content is exactly what
git gives for its two parents.

**A conflict is work, and it is done in a round.** `job` merges the base and commits the merge with
git's conflict markers left in. The round starts on that commit, the conflict merge, and the builder
resolves the markers by editing the files. The round's gate and its reviewers judge the result like
any other change. An approved job whose branch conflicts gets such a round without the owner asking.

**Only `job` brings the base into a branch.** An agent may start the command and never runs the
merge. The first version of this decision let the builder merge a base that conflicts. The first job
built that way showed the cost: a merge commit can keep the branch's side of a file, or drop a change
the base made elsewhere, and the files then look the same at both ends of the round, so no reviewer
is picked for them. When the script makes the merge, whatever the builder does to the base's code is
an ordinary edit after the round's first commit, and the rule that refuses a builder's merge needs no
exception.

**A pull request merges only when its branch holds the newest base and its checks are green there.**
`job merge` asks GitHub to update a branch that is behind and merges once the checks pass. The
repo's ruleset can require the same of a merge the owner makes by hand.

**Whether a reviewer saw the code is read from the commits.** The newest commit counts as reviewed
when it is the commit the round's gate passed, or when only clean merges of the base lie on top of
that commit. Nothing about it is saved.

So `job sync-base`, the script that resolved the three files, the resolver agent and
`job resolve-check` are removed, with the state they kept.

We considered keeping the resolver agent for small conflicts. It costs less per conflict than a
round. It also works outside a round, so it needs its own judge and its own record, which is the
growth this decision ends.

The costs are these. A real conflict now costs a round with the builder and reviewers, where a
small one used to cost one cheap agent. The branch's history keeps a commit with conflict markers in
it. A conflict git can't mark, in a binary file or a file one side deleted or renamed, waits for the
owner's hands. A file both sides added is marked, so the builder resolves it. A clean merge that breaks behaviour is caught by the checks
and by no reviewer, as it was for the merges the script resolved. And the factory no longer runs its
own gate on a base merge before it merges: the checks on the pull request stand in for it, so a
project whose pull requests have no required check has less protection than before.
