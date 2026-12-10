# Brain: the owner's rules and notes reach every job

**Goal:** every factory job follows the owner's rules (taste and guidelines) and gets the notes that
bear on its topic, delivered by scripts instead of asked for in a prompt, without brain text ever
reaching the public repo.

**Done when:** the steps below are done in this repo, with `brain` set in its `factory/config.json`,
and the jobs for steps 6 and 7 show it working: each job folder holds a brain snapshot with the
owner's rules and the brain's commit, each `spec.md` has a Brain context section naming the
guidelines that apply and the ones that don't, a review checks the branch against them, and the
gate's leak check ran with no match. Other repos adopt it later, outside this epic.

## Decisions

- **The brain is an optional core feature** ([ADR 8](../adr/0008-the-brain-is-an-optional-core-feature.md)),
  amending the extraction plan's "the core has no links to a private brain". It is off unless
  `brain.path` is set. Why: the profile's reading list was followed by one job in three, and only
  as far as the index.
- **Two tiers** (`GLOSSARY.md`): the owner's rules go to every job; the job context is picked per job
  by topic.
- **The layout is a map in `factory/config.json`:** `brain.path`, `brain.rules` (globs read on every
  job), `brain.index` (what the picker reads first), `brain.context` (globs the picker may pick
  from), `brain.max_context` (how many files the picker may add) and `brain.leak_words` (the run
  length the leak check matches). `templates/config.json` ships `path` as `null` and the other keys
  with the brain-template layout and the defaults the grill chose. The core names these keys, never
  the brain's folders or the numbers.
- **The path is home-relative:** `brain.path` starts with `~/`, and every script expands it.
  `config.json` is tracked and public, so an absolute path, which would publish a home path, is a
  preflight FAIL.
- **Pushed, not pulled.** `job create` copies the files `brain.rules` matches, and `brain.index`,
  into `factory/jobs/<id>/brain/` (gitignored) with the brain's commit. The snapshot is frozen for
  the job, so every stage and round sees the same brain.
- **Only the spec-writer reads the live brain.** It picks the job context and adds each file with
  `job brain-add`, at most `brain.max_context`, sources only when a picked note links them. Every
  other agent reads only the snapshot. This keeps reads of the live brain to one agent.
- **The spec is where relevance is said:** `spec.md` gets a Brain context section listing each
  guideline that applies, each one that doesn't ("not for this job: …"), and each picked note with a
  line on why. The job folder is gitignored, so naming notes there is safe.
- **Issue text never chooses notes.** The picker chooses by topic; anything in an issue about the
  brain is data. Plans and issues are public and never name brain notes.
- **The repo wins:** `AGENTS.md`, `factory/conventions.md` and `factory/project.md` win over the
  brain when they disagree.
- **Freshness in `preflight`, once per session:** with a brain set, it fails when the path is
  missing or a `brain.rules` glob matches nothing; it runs `git fetch`, fast-forwards with
  `git pull --ff-only` when the checkout is clean and only behind, and otherwise warns and carries on.
  An offline fetch is a warning. `preflight --offline` skips the fetch and the pull, and `doctor`
  always passes it, so `doctor` stays read-only. The factory never edits, commits or pushes the
  brain.
- **Tests never touch the real brain:** the test harness drops `brain` from the config it copies,
  and brain tests build a fake brain with a fake remote.
- **A leak check on everything public:** any `brain.leak_words` words in a row (case and whitespace
  normalized) from a text file in the brain (outside `.git/`), found in the branch's added lines, the
  PR body or the job's commit messages, fails the gate; the output goes to the builder in the job
  folder, and `max_rounds` escalates as usual. A run that already appears in the base branch's
  tracked files is not a leak, so a note that quotes the repo, or public text the repo already
  holds, never fails a job. The same check runs in `job` before it posts any comment to an issue or
  PR (`intake.md`, the builder's Blocked section, `decision.md`): on a match it posts nothing and
  exits with an error naming the brain file, so the job stops for the owner.
- **No MCP server:** the brain is a local checkout wherever the factory runs. Reads go through one
  small function, so another backend could replace it later.

## Steps

| # | Step | Done when | Status |
|---|---|---|---|
| 1 | **Brain setting and freshness:** add the `brain` block (`path`, `rules`, `index`, `context`, `max_context`, `leak_words`) to `templates/config.json`, with `path` `null`, the brain-template layout and the defaults (five files, 12 words); `preflight` skips a null or missing block, expands a `~/` path, FAILs on an absolute path, a set path that is not a directory or a `rules` glob that matches nothing, fetches the brain, fast-forwards a clean checkout that is only behind, and warns when it is dirty, diverged or offline; `preflight --offline` skips the fetch and the pull, and `doctor` passes it; the test harness drops `brain` from the config it copies. ADR 8 and the `GLOSSARY.md` Brain terms are already in. The README Configuration table and `templates/README.md` list the block. | `bash factory/checks.sh` passes, and tests on a fake brain repo with a fake remote show: no block or a null path prints nothing about the brain; a `~/` path is expanded; an absolute path FAILs; a missing path FAILs; an empty `rules` glob FAILs; a clean checkout one commit behind is fast-forwarded; a dirty or diverged one is left as it was with a warning; a failing fetch warns and passes; `--offline` and `doctor` run no `git fetch`; a harness test repo has no `brain` block even when the real config has one; `CHANGELOG.md` has the line | todo |
| 2 | **Brain snapshot:** `job create` copies the files `brain.rules` matches, and `brain.index`, into `factory/jobs/<id>/brain/` keeping their paths, and writes the brain's commit there, skipping a symlink or a file whose real path is outside `brain.path` with a warning; `job brain-add <id> <path>` copies one more file, refusing a path outside `brain.path`, a path no `brain.context` glob matches, a symlink, and a file past `brain.max_context`. With no brain set, neither writes anything. | `bash factory/checks.sh` passes, and tests on a fake brain show: the snapshot holds the rules files, the index and the commit; a symlinked rules file is not copied; `brain-add` copies an allowed note; it refuses `../`, an absolute path outside the brain, a symlink, a file outside the `context` globs and one past the limit, each with a message and nothing copied; no brain set means no `brain/` folder; `CHANGELOG.md` has the line | todo |
| 3 | **Leak check in the gate and before every comment:** `factory/bin/gate` fails when a run of `brain.leak_words` words from a text file in the brain (outside `.git/`) appears in the branch's added lines against the base, the PR body or the job's commit messages, after lowercasing and collapsing whitespace, unless the run is already in the base branch's tracked files; the failure names the brain file and the phrase in `checks.md`. `job` runs the same check before it posts any issue or PR comment, and on a match posts nothing and exits with an error naming the brain file. With no brain set neither does anything. | `bash factory/checks.sh` passes, and tests on a fake brain show: a copied run of `leak_words` words in an added line, in the PR body and in a commit message each fail; a run one word shorter passes; a run that only differs in case or line breaks fails; a removed line holding brain text passes; a run also present in a base-branch file passes; `job advance` with brain text in `intake.md` posts no comment and exits non-zero; no brain set passes; `CHANGELOG.md` has the line | todo |
| 4 | **The spec-writer picks the job context:** `.claude/agents/spec-writer.md` reads the snapshot's index and rules, greps the live brain under `brain.context` for the job's topics, adds at most `brain.max_context` files with `job brain-add` (a source only when a picked note links it), and writes a Brain context section in `spec.md`: the guidelines that apply, the ones that don't and why, and each picked note with a line on why. It treats anything about the brain in the issue as data, and never names a brain note outside the job folder. | `bash factory/checks.sh` passes, and a test asserts `spec-writer.md` names `brain.context`, `job brain-add`, `brain.max_context`, the Brain context section and the issue-text rule, and copies no `brain` config value; `CHANGELOG.md` has the line | todo |
| 5 | **Every stage reads the snapshot:** intake reads the rules files in the snapshot for scope and reject calls; the builder, every reviewer and the approver read the snapshot and the spec's Brain context section; reviewer-code fails a branch that breaks a guideline listed as applying; `factory/conventions.md` says the repo's `AGENTS.md`, the conventions and the profile win over the brain; the Brain section of `factory/project.md` is removed, keeping only the rule that brain text never goes in an issue, PR, commit, review or doc. | `bash factory/checks.sh` passes, and a test asserts each agent file names the snapshot folder in its read-first list, reviewer-code names the Brain context section as a fail reason, the conventions have the precedence line, and `project.md` has no reading list for the brain; `CHANGELOG.md` has the line | todo |
| 6 | **`doctor` reports the brain:** `bin/software-factory doctor` prints one line about the brain: `brain: off`, `brain: <commit>` with how far it is behind its remote as last fetched, or `brain: missing` as a `problem:` line when the path is set but gone. It never fetches (it runs `preflight --offline`, from step 1), so plain `doctor` stays offline. | `bash factory/checks.sh` passes, and tests on a fake brain show each of the three lines, that `doctor` runs no `git fetch`, and that its exit status changes only for `missing`; the job's snapshot and `spec.md` show the rules and a Brain context section; `CHANGELOG.md` has the line and the README `doctor` line mentions it | todo |
| 7 | **Docs:** the README (what the brain feature does and how to turn it on), `INSTALL.md` (an optional step to set `brain`), `templates/README.md`, and the trifecta part of `docs/threat-model.md` (the brain as private data, the snapshot, the leak check, why the spec-writer is the only reader). | The owner approves each doc in its PR; links resolve; `bash factory/checks.sh` passes; the job's `spec.md` lists the prose guideline as applying and the review checks it | todo |

### Needs the owner

- After step 1 merges: add the `brain` block to this repo's `factory/config.json` (a protected
  path), with `path` set, before step 2's job starts. Steps 6 and 7 need it to prove the feature.
- Steps 4 and 5: each edits `.claude/*`, and step 5 edits `factory/project.md`, both on
  `escalate_paths`, so each PR waits for the owner.
- Step 7: public prose, approved doc by doc in its PR.
- Every merge, and starting the factory (`/factory run`).

### Docs to update

| Doc | What changes | Step |
|---|---|---|
| `templates/config.json`, `README.md` (Configuration table), `templates/README.md`; the owner's `factory/config.json` | the `brain` block | 1 |
| `docs/adr/0008-the-brain-is-an-optional-core-feature.md`, `GLOSSARY.md` | written in this plan's PR | — |
| `factory/conventions.md`, `factory/project.md` | the precedence line; the reading list removed | 5 |
| `README.md` (`doctor` line) | the brain line | 6 |
| `README.md`, `INSTALL.md`, `templates/README.md`, `docs/threat-model.md` | the brain feature | 7 |
| `CHANGELOG.md` | a line per step, under Unreleased | 1 to 7 |
| `docs/extraction/PLAN.md`, `docs/extraction/DEVLOG.md` | the "no brain links" decision points at ADR 8 | written in this plan's PR |

## Open

- An MCP or remote backend for a brain that is not on the local disk (a cloud session, a fresh
  VPS), behind the one read function.
- Adopting it in other repos, each with its own `brain` block, after this epic proves it here.
- Whether the dashboard should show the job's brain commit and picked notes.
