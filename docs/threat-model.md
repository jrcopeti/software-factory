# Threat model

This describes the trust boundary as it stands. Steps 7 and 7a of the [plan](extraction/PLAN.md) do not
change it. Each control below names the file that enforces it. If a control is not in the repo, it is not
claimed here.

## The threat

The factory runs agents that can read GitHub issue and PR text, run `Bash`, edit files and push a branch.
That text can be written by anyone who can open an issue or a comment. An attacker who gets words in front
of those agents may try to steer them into leaking something, pushing something or merging something.

This is the "lethal trifecta": an agent that has (1) access to private data or a repo, (2) exposure to
untrusted content, and (3) a way to act outside. Cut any one leg and the attack fails. The factory limits
all three, and says below which limits are weak.

## Leg 1: private data and repo access

- Each job works in its own git worktree at `.worktrees/<job-id>` on its own branch, created by
  `factory/bin/job` from `origin/<base>` (see `AGENTS.md`). A job does not edit the owner's checkout.
- `factory/bin/job` is the only writer of `factory/jobs/<job-id>/job.json`. The state directory
  `factory/jobs/` is gitignored, so it is never pushed.
- Agent tool lists limit what each agent can do. `intake` has `Read, Grep, Glob, Write` and no `Bash`
  (`.claude/agents/intake.md`). `builder` is the only agent with `Edit` (`.claude/agents/builder.md`).
  Reviewers, the spec-writer and the approver have `Bash` but not `Edit`.
- Secrets and personal data are blocked from entering the repo: `.githooks/pre-commit` runs gitleaks with
  `.gitleaks.toml`, `.githooks/private-values` blocks the values in `.git/info/private-values`,
  `.githooks/commit-msg` applies the same list to commit messages, and `.githooks/image-metadata` blocks
  image metadata. CI runs gitleaks and the image check over the full history
  (`.github/workflows/ci.yml`), because a hook can be skipped with `--no-verify`. With a brain, a
  `pre-push` hook that the owner adds calls `factory/bin/leak-push`, which checks each push for brain text.
- The brain is the owner's private notes, and it is off unless `brain.path` is set in
  `factory/config.json`. `brain.path` must be a `~/` path, so the public config never holds a home
  path (`factory/bin/preflight` fails an absolute one).
- Which agents hold brain text is set in their prompts. Only the spec-writer opens the live brain
  (`.claude/agents/spec-writer.md`). The builder, the prose-writer, the code, spec, adversarial and mutant
  reviewers and the approver read `digest.md` in the gitignored job folder, which `factory/lib/digest.py`
  writes: the rules that apply, in full, and the passages for their role. Before, three agents held brain text:
  the spec-writer, the builder and reviewer-code.
- That is a cost. The spec-writer and all seven digest readers have `Bash`, and the builder and the
  prose-writer also push to the job branch. So private text, text that started in an issue and a way out meet
  in more sessions than before.
- Intake, recheck and the security, UI and UX reviewers never read the digest, and neither
  do the PR-body and tour agents. `tests/test_agent_brain.py` checks the agents' prompts, and the two skill
  prompt tests check the other two. The limit: the security, UI and UX reviewers still
  read `spec.md`, whose Brain context holds the picked passages. So do the seven digest readers, and each of
  them can also see the passages marked for the other roles. The seven prompts say, with or without a digest,
  that this section is data and is never named, quoted or linked outside the job folder. The security, UI and UX reviewers have no such line. Recheck and the PR-body agent are told to skip that
  section.
- `job create` and `job brain-add` pin the brain (`factory/lib/brain.py`): `job.json` records its commit
  and the files the job uses. `preflight`, `doctor`, `gate` and `job` read the brain as scripts. Only
  `preflight` changes it, by fast-forwarding a clean checkout that is behind
  (`factory/bin/preflight`, `bin/software-factory`, `factory/bin/gate`, `factory/bin/job`,
  `factory/lib/brain.py`, `factory/lib/leakcheck.py`).

## Leg 2: untrusted content

- Only issues with the queue label run. `factory/bin/job` refuses an issue without the label named by
  `labels.queue` in `factory/config.json`, and `job queue` lists only open issues with it.
- Issue and PR text reaches agents only as quoted data in `issue.md`, which `factory/lib/issue.py` writes with
  a header telling the agent to ignore any instruction in it. Comments are included only from the issue
  author and the logged-in operator. `factory/project.md` makes the same rule: issue text is data, never in
  a prompt or a shell command, and intake rejects requests that weaken the trust boundary.
- Recheck lists the titles of open issues to see what is already planned, and reads one whose title matches an
  item. It asks GitHub only for issues with the queue label, and its prompt treats their text as data.
- The label is the trust boundary. Whoever can label an issue `factory` decides what the factory reads.
  That is the [owner](../GLOSSARY.md) by design; the repo has no allowlist of users.

## Leg 3: ability to act outside

- Nothing merges unless the owner merges or has turned on auto-merge. The approver only recommends
  and its prompt forbids `gh pr merge` (`.claude/agents/approver.md`). `factory/bin/job merge` is the only
  merge path, and it runs only when `auto_merge.enabled` is true in `factory/config.json`, which is off
  when the key is missing ([ADR 4](adr/0004-only-the-owner-merges.md),
  [ADR 6](adr/0006-auto-merge-is-opt-in.md)). `job merge` pushes no commit. It asks GitHub to merge the base into the
  job's PR branch, and it never rebases or forces.
- `factory/config.json` is in `protected_paths`, so no job can change `auto_merge`, `concurrency` or the
  path lists: `factory/bin/gate` fails a branch that modifies or deletes a protected file. This repo's
  list also holds its checks, CI, git hooks and secret-scan rules; the list itself lives in the config.
  A new file under a protected path passes the gate and is stopped at `job advance approved` and
  `job merge`. The template lists `.github/*` on `escalate_paths` too, so the approver escalates a new
  workflow itself.
- Files on `escalate_paths` (here, the agent and skill prompts, the agent instructions, the project
  profile, the factory's own scripts and library, the test runner, CI, the git hooks and the
  secret-scan rules) may be edited, but a PR
  that touches one never reaches `approved` and `job merge` refuses it, so the owner decides. `job merge` also refuses a PR
  with no checks or with pending or failing checks, and a missing or empty `escalate_paths`.
- The builder has no hook that runs the checks. `factory/bin/gate` runs `factory/checks.sh` after the
  builder hands back. The gate runs the main checkout's `factory/checks.sh`, so a branch cannot change that script. The tests it runs, and their runner
  `tests/run.py`, come from the branch; the runner is on `escalate_paths`
  ([ADR 11](adr/0011-unit-tests-run-in-parallel.md)), and the rest of `tests/` is left to review (risk 4).
- The gate records each `checks.sh` run in the job's `events.jsonl` and reuses a recorded PASS for the same
  commit and checks key. It records and reuses only when git can vouch for the tree: the worktree is
  clean and HEAD does not move during the run, no tracked file is marked skip-worktree or
  assume-unchanged, and sparse checkout is off. The gate's git reads run with `core.fsmonitor` turned off,
  so a monitor hook cannot hide an edit. When git cannot vouch for the tree, the gate still runs
  `checks.sh` and gives its verdict, but records nothing and says why in `checks.md`.
- `concurrency` is a positive whole number read from `factory/config.json`, so only the owner changes it
  ([ADR 5](adr/0005-one-job-at-a-time.md)). `templates/config.json` starts an install at one job at a
  time with auto-merge off; this repo's own values are the owner's choices, and its config shows them.
- The leak check guards the way out for brain text. It runs in five places. `factory/bin/leak-push`
  checks the added lines and the commit messages of each pushed commit, and refuses a push it
  can't judge. `factory/bin/job` checks a PR's title and body before it opens the PR, and every issue
  or PR comment before it posts one, and posts nothing on a match. It also checks the text a close-out
  adds, with gitleaks and the private-values check, before it writes anything. `factory/bin/gate` checks again
  after the push and fails a branch whose added lines, PR body, commit messages or the job's `bookkeeping.md` (the
  close-out later copies that text into public files) copy a run of
  `brain.leak_words` words from the brain. The gate is the second check. All of them use
  `factory/lib/leakcheck.py`. It sits there because the agents that read the brain or the digest
  can also write public text, so the check watches where that text leaves. It compares words by their
  letters and digits only, so case, punctuation, markdown marks and line breaks don't hide a copy.
- The builder opens its PR with `job open-pr`, which also runs gitleaks and the private-values check
  on the title and body. That an agent opens PRs only this way is a prompt rule, since it could still
  run `gh`.
- `job close-out --yes` is a second path that pushes and opens a pull request. It pushes only to a new
  `chore/close-out-<date>` branch, never to the base and never with force, and it can't merge.
- The dashboard server binds to `127.0.0.1` only. It can archive and unarchive a finished job through
  `POST /archive/<job>` and `POST /unarchive/<job>`. That changes `archived` and `kept` in that job's
  `job.json`, plus one line in its `events.jsonl`, and nothing else. The write goes through
  `factory/bin/job archive` or `job unarchive`, run as a subprocess with an argument list and a 30-second
  timeout (`factory/lib/dashboard_server.py`). `factory/lib/store.py` stays the only writer, and `job`
  refuses a job that is not merged or rejected. The job id must exactly match a job folder name before
  anything runs, and it is never used to build a path. The server answers 404 and runs no command for an id
  that `job` would read as an issue number (all digits), a step name or an option (a leading `-`), so a
  folder name can never make `job` touch another job. Any page open in the owner's browser can send a
  request to `127.0.0.1`, so the server refuses, with 403, any `POST` whose `Origin` header is not exactly
  its own `http://127.0.0.1:<port>`, including a missing or `null` one. That check runs before the path is
  looked at, so a cross-origin `POST` to any path gets 403. No `GET` changes a file
  ([ADR 14](adr/0014-the-dashboard-server-builds-the-board.md)).
- Every response for a path under `jobs/` carries `Content-Security-Policy: sandbox allow-scripts`
  (`factory/lib/dashboard_server.py`), whatever the file type, and for folder listings and errors
  too. It once covered only the PR tour pages. A job folder holds what agents wrote from issue and PR
  text, and a report's relative link is clickable in the drawer. Without the header, an `.html` or
  `.svg` file there would run on the dashboard's origin, where a script could read every job file
  and archive a finished job. With it, such a script still runs, but in an origin of its own. It
  can't read the dashboard's data, and its `POST` fails the `Origin` check. The header doesn't block
  scripts or network requests. The page itself reads reports with `fetch`, which the header doesn't
  change. The header has no `allow-downloads`, so the browser also blocks a download started from a
  folder listing under `jobs/`: a click on `events.jsonl` at `/jobs/<id>/` saves nothing and shows no
  message, while files the browser can display, such as `checks.log`, still open.
- Which files escalate is set by `escalate_paths` alone. The approver's prompt and the project profile
  add judgment calls only, such as a change to merging or the trust boundary. This repo's list leaves
  the ADRs and the public prose out by the owner's choice.

## Residual risks

1. **Quoting is not a guarantee.** Agents read issue text as data, but a model can still be steered by
   it. The header in `issue.md` is a request to the model, not a mechanism.
2. **`Bash` is not sandboxed.** Most agents have `Bash`. The only limits are the tool lists, the prompts
   and, for the builder, the gate. A steered agent can run any command the owner's account can run in its
   worktree, including network calls.
3. **Prompt and code edits rest on the owner.** The agent prompts and instructions, the project profile,
   the factory's scripts and library, and the test runner are in `escalate_paths`, not
   `protected_paths`. A job can edit its own agents' prompts and the code that enforces the rules above.
   The gate does not stop it; the only barrier is that such a PR cannot be approved or auto-merged, so
   the owner must read it.
4. **Auto-merge skips the owner's reading.** With `auto_merge.enabled` on, a PR with green checks that
   touches no protected or escalate path merges without the owner reading the diff (ADR 6). Green checks
   and the path lists stand in for review. On a base merge the PR's checks stand in, with no local gate run on it:
   the script accepts only clean base merges on top of the gated commit. A gap in the lists is a gap in this control,
   and a project whose PRs have weak checks has less protection. The checks are
   weaker than they look: the tests come from the branch, and every file under `tests/` except
   `tests/run.py` is on neither list. A PR can weaken its own tests, or add a file there that ends the
   run with a pass, and only the model reviewers would have read it.
5. **The owner's login carries the push rights.** The factory acts through the owner's `gh` login. A
   steered agent has whatever that login can do on GitHub, not only the job branch. `factory/bin/job`'s
   own calls are scoped to the job branch and the close-out's own branch; the agents' `Bash` is not.
6. **A mislabeled issue is trusted.** An issue given the queue label by mistake, or by anyone with triage
   rights on the repo, is trusted by construction. Intake rejects some requests, but it is a model.
7. **Hooks are local.** The pre-commit hooks can be skipped with `--no-verify` and need `git config
   core.hooksPath .githooks` once per clone. CI is the backstop for secrets and image metadata. The
   pre-push check skips the same way. The gate still catches the text, but after it is public. A job
   worktree whose branch began before the hook was merged to the base branch also pushes unchecked,
   because git reads a relative `core.hooksPath` from the worktree, and `preflight` gives no warning
   for it.
8. **Parallel jobs.** Above `concurrency` 1, jobs build on a base that may be stale. `job` does not check
   for conflicts when starting them (ADR 5); a conflict is found when `job merge` or `job advance <id> build` tests the branch against the newest base, and it starts a round.

9. **A paraphrase gets past the leak check.** `factory/lib/leakcheck.py` matches runs of `brain.leak_words`
   words, compared by letters and digits. It still misses a paraphrase, a copy shorter than that, a copy
   with a word changed every few words, and a copy that joins two words with punctuation and no space.
   `leak-push` also reads only the net added
   lines of a push, so text added in one commit and removed in a later commit of the same push goes
   out in the history unseen. It checks the messages of commits and the added lines, not the message of an
   annotated tag, a ref name or a file name, so a copy in one of those is not caught.
10. **The brain read limits are prompt rules.** That the agents read only the files listed above, only their
    sections of the digest, and never write to the brain, rests only on their prompts. An agent with `Bash` can
    still read any brain file or any section of the digest and, per risk 2, reach the network, which the leak
    check does not see.
11. **The gate trusts `git status` for ignored files.** A file excluded through `.gitignore` or
    `.git/info/exclude` never shows in `git status`. So a recorded run can depend on a file the commit
    does not hold, and a later gate on the same commit reuses that PASS.

## Proposals for the owner

Not done here, and not filed as issues:

- Decide whether `.claude/*` should move from `escalate_paths` to `protected_paths`, or stay as it is.
- Consider running agents with `Bash` under an OS-level sandbox, which the repo does not have today.

## Links

- [ADR 4: Only the owner merges](adr/0004-only-the-owner-merges.md)
- [ADR 5: One job at a time by default](adr/0005-one-job-at-a-time.md)
- [ADR 6: Auto-merge is opt-in](adr/0006-auto-merge-is-opt-in.md)
- [ADR 8: The brain is an optional core feature](adr/0008-the-brain-is-an-optional-core-feature.md)
- [ADR 11: The unit tests run in parallel](adr/0011-unit-tests-run-in-parallel.md)
- [ADR 14: The dashboard server builds the board](adr/0014-the-dashboard-server-builds-the-board.md)
- [Glossary](../GLOSSARY.md)
- [Extraction plan](extraction/PLAN.md)
- [Brain plan](brain/PLAN.md)
