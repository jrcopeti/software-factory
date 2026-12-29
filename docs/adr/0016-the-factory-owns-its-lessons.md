# 16. The factory owns its lessons and hands each job a digest

Status: accepted, 2026-12-29

A review of sixty finished jobs showed two gaps. The first is that the brain reaches almost nobody.
[ADR 8](0008-the-brain-is-an-optional-core-feature.md) says every stage after the spec reads a copy
taken for the job. That copy was replaced by a pin two days later, because the copied files grew with
the brain and filled the job folder. Since then the builder and the code reviewer are asked to open
the listed files in the live brain themselves. The sessions of those jobs show the spec-writer doing
it every time, the builder in about one run in four, the code reviewer in about one in eight, and
the other agents never, because their prompts say not to. It is the failure ADR 8 was written to
end, one stage later: a reading list that nothing checks.

The second gap is that nothing a job learns reaches the next job. The same findings came back job
after job, and the only record of them was a long note in the owner's brain, which the factory can
hand over whole or not at all.

**A script writes one digest per job.** When a spec is accepted, a script writes `digest.md` in the
job folder: the owner's rules that apply, in full, the passages of the picked notes under the roles
they are for, and the project's lessons under theirs. Seven agents read it. Among the
agents that build and judge a change, only the spec-writer still opens the live brain. A reviewer
that looks for leaked brain text, when it is built, reads the brain to compare. This brings back the copy that the pin removed, as one file whose size
depends on a few limits in the config and not on the size of the brain.

**The factory owns its lessons.** They live in `factory/lessons.md`, a file of the project's profile,
and each entry names its roles and the jobs behind it. A lessons step proposes entries from finished
jobs, and the owner accepts or rejects each one before it is saved. Accepted entries arrive as a pull
request that the owner merges.

We considered three ways to keep the lessons in the brain. A new folder with one file per lesson
would let a script route them, and a folder per project would make the brain the one store. Both
need a new kind of note and a new rule for whoever sorts the brain. A convention of one lessons note
per project needs no new folder, but it depends on how one owner's brain is kept. Each of the three
ties the factory to one brain's layout, and none of them fixes delivery, which is a problem inside
the factory. A project with another brain, or with none, would have no lessons at all.

So the brain stays what ADR 8 made it: a source, read through the config's globs, that the factory
never edits, commits or pushes. It holds what a job can't learn from the project's own past: the
owner's rules, knowledge from outside the factory, and whatever should travel from one project to
another. When the lessons step finds a lesson that holds for every project, it lists it, and the
owner puts it in the brain by their own means.

The costs are real. Seven sessions now hold brain text where three did, which the threat model has
to say. A lesson from one project reaches another only when the owner sends it through the brain.
And the lessons file is one more thing for the owner to approve and to prune, which is why it has a
limit on its entries.
