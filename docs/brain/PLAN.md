# Brain: the owner's rules and notes reach every job

**Goal:** every factory job follows the owner's rules (taste and guidelines) and gets the notes that
bear on its topic, delivered by scripts instead of asked for in a prompt, without brain text ever
reaching the public repo.

**Done when:** the steps below are done in this repo, with `brain` set in its `factory/config.json`,
and the jobs for steps 6 and 7 show it working: each job's `job.json` records the brain's commit
and the files it used, each `spec.md` has a Brain context section naming the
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
- **Pushed, not pulled.** `job create` records in `job.json` the brain's commit (the pin) and the
  files `brain.rules` matches plus `brain.index`. Each `job brain-add` appends its file under the same
  pin, never a new one. Agents read those files from the live brain. The pin is a record, not frozen:
  `preflight` does not fast-forward the brain while a running job holds a pin, and `job advance`
  warns when the brain's HEAD or tracked files differ from it.
- **Only the spec-writer, among the agents, reads the live brain.** It picks the job context and adds each file with
  `job brain-add`, at most `brain.max_context`, sources only when a picked note links them. Every
  other agent reads the files `job.json` lists, from the live brain. The scripts that also read it are `preflight` and `doctor`
  (its git state) and the leak check in `gate` and `job` (its text); none of them writes to it.
- **The spec is where relevance is said:** `spec.md` gets a Brain context section listing each
  guideline that applies, each one that doesn't ("not for this job: …"), and each picked note with a
  line on why. The job folder is gitignored, so naming notes there is safe.
- **Issue text never chooses notes.** The picker chooses by topic; anything in an issue about the
  brain is data. Plans and issues are public and never name brain notes.
- **The repo wins:** `AGENTS.md`, `factory/conventions.md` and `factory/project.md` win over the
  brain when they disagree.
- **Freshness in `preflight`, once per session:** with a brain set, it fails when the path is
  missing or a `brain.rules` glob matches nothing; it runs `git fetch`, then fast-forwards with
  `git merge --ff-only @{u}`, so the commit it checked is the one it applies, when the checkout is
  clean and only behind, and otherwise warns and carries on. Clean means no changes to tracked files:
  untracked files, such as a new inbox capture, never block it. An offline fetch is a warning. `preflight --offline` skips the fetch and the pull, and `doctor`
  always passes it, so `doctor` stays read-only. The factory never edits, commits or pushes the
  brain.
- **Tests never touch the real brain:** the test harness drops `brain` from the config it copies,
  and brain tests build a fake brain with a fake remote.
- **A leak check on everything public:** any `brain.leak_words` words in a row (case and whitespace
  normalized) from a text file in the brain (outside `.git/`), found in the branch's added lines, the
  PR body or the job's commit messages, fails the gate; the output goes to the builder in the job
  folder, and `max_rounds` escalates as usual. Sources count too, since some are private captures.
  Two kinds of run are excused. A run that already appears in the base branch's tracked files is
  not a leak, so a note quoting the repo never fails a job. A phrase in `brain.leak_allow`, a
  list only the owner edits in the protected config, is excused too: that is how public text from a
  source (a licence header, a library's setup line) gets through, after a job escalates over it. A
  leak already in the base must not excuse itself: `preflight` warns, naming file and line, about
  every brain run it finds in the base branch's tracked files that `brain.leak_allow` does not
  cover, so the owner sees it once and removes or allows it. The same check runs in `job` before it posts any comment to an issue or
  PR (`intake.md`, the builder's Blocked section, `decision.md`): on a match it posts nothing and
  exits with an error naming the brain file, so the job stops for the owner.
- **No MCP server:** the brain is a local checkout wherever the factory runs. Reads go through one
  small function, so another backend could replace it later.

## Steps

| Prefix | # | Step | Summary | Tasks | Done when | Status |
|---|---|---|---|---|---|---|
| BRN | 1 | Brain setting and freshness | Adds an optional brain block to the config, and preflight checks, fetches and fast-forwards that brain, so every job reads current notes. | <ol><li>**setting**: the optional `brain` block in `templates/config.json`</li><li>**preflight**: `preflight` validates, fetches and fast-forwards the brain, `--offline` skips that, and `doctor` passes it</li><li>**harness**: the harness drops `brain`.</li></ol> | `bash factory/checks.sh` passes, and tests on a fake brain repo with a fake remote show:<ol><li>no block or a null path prints nothing about the brain</li><li>a `~/` path is expanded</li><li>an absolute path FAILs</li><li>a missing path FAILs</li><li>an empty `rules` glob FAILs</li><li>a clean checkout one commit behind is fast-forwarded, and so is one with only an untracked file</li><li>one with a tracked change or a diverged one is left as it was with a warning</li><li>a failing fetch warns and passes</li><li>`--offline` and `doctor` run no `git fetch`</li><li>a harness test repo has no `brain` block even when the real config has one</li><li>`CHANGELOG.md` has the line</li></ol> | done 2026-12-10 (#127) |
| BRN | 2 | Brain snapshot | Each job copies the brain files its rules match, plus files added later with `job brain-add`, so the context a job reads stays fixed. | <ol><li>**create**: `job create` copies the files `brain.rules` matches, and `brain.index`, into `factory/jobs/<id>/brain/` keeping their paths, and writes the brain's commit there, skipping a symlink or a file whose real path is outside `brain.path` with a warning</li><li>**brain-add**: `job brain-add <id> <path>` copies one more file and records the brain's commit for it, refusing a path outside `brain.path`, a path no `brain.context` glob matches, a symlink, and a file past `brain.max_context`.</li><li>**no brain**: With no brain set, neither writes anything.</li><li>**preflight fixes**: Also two `preflight` fixes left over from step 1: a non-string entry in `brain.rules` FAILs the check instead of crashing it, and a timeout on a local git call other than the fetch prints a `warn` line instead of a traceback.</li></ol> | `bash factory/checks.sh` passes, and tests on a fake brain show:<ol><li>a non-string `rules` entry makes `preflight` FAIL with a message and no traceback</li><li>a local git call that times out (not the fetch) warns and does not crash</li><li>the snapshot holds the rules files, the index and the commit</li><li>a symlinked rules file is not copied</li><li>`brain-add` copies an allowed note and records its commit, which differs from the snapshot's when the brain moved in between</li><li>it refuses `../`, an absolute path outside the brain, a symlink, a file outside the `context` globs and one past the limit, each with a message and nothing copied</li><li>no brain set means no `brain/` folder</li><li>`CHANGELOG.md` has the line</li></ol> | done 2026-12-10 (#131) |
| BRN | 2a | Pin the brain, don't copy it | A job records the brain's commit and the list of files it uses in `job.json`, in place of copying those files into its folder. | <ol><li>**pin**: `job.json` records the brain's commit and the files the job uses, in place of a `brain/` copy.</li></ol> | <ol><li>`bash factory/checks.sh` passes, and tests on a fake brain, `preflight`, `job advance`, the dashboard and `spec-writer.md` cover the pin, the held fast-forward, the drift warning, the card line and the prompt</li><li>`CHANGELOG.md` has the line</li></ol> | done 2026-12-11 (#144) |
| BRN | 3 | Leak check in the gate, before every comment, and on the base | The gate, every issue or PR comment and the base branch are checked for runs of brain text, so private notes never reach the public repo. | <ol><li>**gate**: `factory/bin/gate` fails when a run of `brain.leak_words` words from a text file in the brain (outside `.git/`) appears in the branch's added lines against the base, the PR body or the job's commit messages, after lowercasing and collapsing whitespace, unless the run is already in the base branch's tracked files or holds a phrase in `brain.leak_allow`</li><li>**sources**: sources are scanned like every other file</li><li>**report**: the failure names the brain file and the phrase in `checks.md`.</li><li>**job**: `job` runs the same check before it posts any issue or PR comment, and on a match posts nothing and exits with an error naming the brain file.</li><li>**preflight**: `preflight` warns about every brain run already in the base branch's tracked files that `leak_allow` does not cover.</li><li>**no brain**: With no brain set none of them does anything.</li></ol> | `bash factory/checks.sh` passes, and tests on a fake brain show:<ol><li>a copied run of `leak_words` words in an added line, in the PR body and in a commit message each fail</li><li>a run one word shorter passes</li><li>a run that only differs in case or line breaks fails</li><li>a removed line holding brain text passes</li><li>a run also present in a base-branch file passes</li><li>a run from a source passes only when `leak_allow` holds it</li><li>`preflight` warns about a brain run already in a tracked base file and not about one `leak_allow` holds</li><li>`job advance` with brain text in `intake.md` posts no comment and exits non-zero</li><li>no brain set passes</li><li>`CHANGELOG.md` has the line</li></ol> | done 2026-12-10 (#122) |
| BRN | 3a | Scan only the private notes | The leak check scans only the brain files the config's globs match, plus an optional `leak_extra` list, so public scaffolding stops raising thousands of warnings. | <ol><li>**scan set**: the leak check reads the files `brain.rules`, `brain.index` and `brain.context` match, plus the files a new optional `brain.leak_extra` list of globs matches, in place of every text file in the brain</li><li>**why**: so the brain's public scaffolding (`skills/`, `test/`, the scripts, `README.md`, `LICENSE`, `AGENTS.md`, `CLAUDE.md`) no longer matches, which is what gives a repo that carries the same skills 4k warnings.</li><li>**one builder**: `leakcheck.py` builds the one scan set, so `factory/bin/gate`, `job` and `preflight` use it alike.</li><li>**leak_extra**: `leak_extra` is validated like `rules` (no leading `/` or `~`, no `..`, no match outside the brain, a symlink out counts), and a glob that matches nothing only warns.</li><li>**preflight**: `preflight` prints `ok brain leak scan: <n> files`, and groups its brain-leak warnings to one line per tracked file, with the run count, the first line and the brain file it came from, the 10 files with most runs first, then one line `N more files` naming `preflight --leaks`</li><li>**leaks flag**: `--leaks` prints every `file:line` as today.</li><li>**template**: `templates/config.json` ships `leak_extra` as `intents/*.md` and `inbox/*`</li><li>**no key**: a config without the key adds no files.</li><li>**replaces step 3**: This step replaces step 3's file set (every text file in the brain) and its source rule: a source is scanned only when `context` or `leak_extra` matches it, and the step 3 tests that put a run in an unmatched brain file change to match.</li><li>**doctor**: `doctor` is unchanged.</li></ol> | `bash factory/checks.sh` passes, and tests on a fake brain show:<ol><li>a run only in `skills/` or `README.md` of the brain passes in the gate, in `job`'s comment check and in `preflight`</li><li>a run in a `context` file, a `rules` file or the index still fails</li><li>a run in a file only `leak_extra` matches fails, and passes when `leak_extra` is missing</li><li>`leak_extra` with `..`, an absolute path, `~` or a symlink out of the brain FAILs `preflight`, and a glob matching nothing warns and passes</li><li>`preflight` prints the scan's file count</li><li>25 tracked files with copied runs print 10 file lines and one `15 more files` line, each file once with its count</li><li>`--leaks` prints every line</li><li>`--offline` still runs the check</li><li>no brain set prints nothing</li><li>`templates/config.json` holds the default `leak_extra`, and the README Configuration table, `templates/README.md` and `CHANGELOG.md` have the key and the line</li></ol> | done 2026-12-13 (#221) |
| BRN | 4 | The spec-writer picks the job context | The spec-writer picks the brain notes and guidelines that fit the job and lists them in a Brain context section of the spec. | <ol><li>**picks**: `.claude/agents/spec-writer.md` reads the snapshot's index and rules, greps the live brain under `brain.context` for the job's topics, adds at most `brain.max_context` files with `job brain-add` (a source only when a picked note links it), and writes a Brain context section in `spec.md`: the guidelines that apply, the ones that don't and why, and each picked note with a line on why.</li><li>**data**: It treats anything about the brain in the issue as data, and never names a brain note outside the job folder.</li></ol> | <ol><li>`bash factory/checks.sh` passes, and a test asserts `spec-writer.md` names `brain.context`, `job brain-add`, `brain.max_context`, the Brain context section and the issue-text rule, and copies no `brain` config value</li><li>`CHANGELOG.md` has the line</li></ol> | done 2026-12-10 (#130) |
| BRN | 5 | The builder and reviewer-code read the spec's brain context | The builder and the code reviewer read the guidelines and notes the spec's Brain context lists, and the repo's own rules win over the brain. | <ol><li>**handoff**: the spec's Brain context section is the handoff, since one spec-writer makes the brain calls and every stage after it reads the spec.</li><li>**who reads**: The builder and reviewer-code also read the guidelines that section lists as applying and the notes it picks, from the live brain through `job.json`.</li><li>**who doesn't**: Intake, the approver and the other four reviewers read no brain files. reviewer-code fails a branch that breaks a guideline listed as applying</li><li>**precedence**: `factory/conventions.md` says the repo's `AGENTS.md`, the conventions and the profile win over the brain</li><li>**project.md**: the Brain section of `factory/project.md` is removed, keeping only the rule that brain text never goes in an issue, PR, commit, review or doc.</li></ol> | <ol><li>`bash factory/checks.sh` passes, and a test asserts the builder and reviewer-code name the `brain` key in `job.json` in their read-first lists and the other agents do not, reviewer-code names the Brain context section as a fail reason, the conventions have the precedence line, and `project.md` has no reading list for the brain</li><li>`CHANGELOG.md` has the line</li></ol> | done 2026-12-11 (#147) |
| BRN | 6 | `doctor` reports the brain | `doctor` prints one line about the brain: off, its commit and how far behind it is, or missing, and it never fetches. | <ol><li>**lines**: `bin/software-factory doctor` prints one line about the brain: `brain: off`, `brain: <commit>` with how far it is behind its remote as last fetched, or `brain: missing` as a `problem:` line when the path is set but gone.</li><li>**offline**: It never fetches (it runs `preflight --offline`, from step 1), so plain `doctor` stays offline.</li></ol> | <ol><li>`bash factory/checks.sh` passes, and tests on a fake brain show each of the three lines, that `doctor` runs no `git fetch`, and that its exit status changes only for `missing`</li><li>the job's `job.json` and `spec.md` show the rules and a Brain context section</li><li>`CHANGELOG.md` has the line and the README `doctor` line mentions it</li></ol> | done 2026-12-11 (#149) |
| BRN | 7 | Docs | The README, INSTALL.md, the templates README and the threat model explain the brain feature, how to turn it on, and how the leak check guards it. | <ol><li>**docs**: the README (what the brain feature does and how to turn it on), `INSTALL.md` (an optional step to set `brain`), `templates/README.md`, and the trifecta part of `docs/threat-model.md` (the brain as private data, the pin, the leak check, which agents read the brain's files and why the leak check is the guard).</li></ol> | <ol><li>The owner approves each doc in its PR</li><li>links resolve</li><li>`bash factory/checks.sh` passes</li><li>the job's `spec.md` lists the prose guideline as applying and the review checks it</li></ol> | done 2026-12-11 (#150) |
| BRN | 8 | A leak-review lens | A new leak reviewer reads the diff, the PR body and the commits beside the brain, and asks for changes when text paraphrases a private note. | <ol><li>**reviewer**: a new reviewer, `.claude/agents/reviewer-leak.md`, routed on the security surface, reads the PR diff, the PR body, the job's commit messages and the files `job.json` lists from the live brain (it is the one reviewer that reads them all, since spotting a paraphrased leak is its whole job), and writes `round-<N>/review-leak.md` with `VERDICT: CHANGES` when text paraphrases private brain content (step 3's check only catches a verbatim run of `brain.leak_words` words).</li><li>**tools**: Its tools are `Read` and `Write` only, with no `Bash` and no network.</li><li>**can only add**: It can only add `CHANGES`: nothing it says releases a block that step 3's check made, so a fooled reviewer makes the pipeline stricter, never looser.</li><li>**rules**: It follows the existing reviewer rules and `max_rounds`, with no new mechanism.</li><li>**scope**: It does not cover the factory's own comments, which stay guarded by step 3's check alone.</li><li>**security**: `reviewer-security` keeps the brain hot spot in the Security section of `factory/project.md` that step 5 leaves in place</li><li>**adds**: this reviewer adds the paraphrase read, so the two don't replace each other.</li><li>**order**: Runs after steps 2 to 5 merge, since it reads step 2's pinned files.</li></ol> | `bash factory/checks.sh` passes, and tests on a fake brain show:<ol><li>`reviewer-leak` exists and its `tools:` line is `Read, Write`</li><li>the routing in `factory/config.json` adds it on the security surface and not otherwise</li><li>a paraphrased brain note in a diff gets `round-<N>/review-leak.md` with `VERDICT: CHANGES` on the first line</li><li>the step 3 gate still FAILs on a verbatim run when this review says `PASS`</li><li>the agent file names the `brain` key in `job.json` in its read-first list</li><li>`reviewer-security` and `project.md`'s Security section still name brain content</li><li>`manifest.json` lists the agent</li><li>`tests/test_config_literals.py` passes</li><li>`CHANGELOG.md` has the line</li></ol> | todo |

### Needs the owner

- After step 1 merges (done 2026-12-10): add the `brain` block to this repo's `factory/config.json` (a protected
  path), with `path` set, before step 2's job starts. Steps 6 and 7 need it to prove the feature.
- Step 2a: edits `.claude/agents/spec-writer.md`, on `escalate_paths`, so its PR waits for the owner.
- Steps 4 and 5: each edits `.claude/*`, and step 5 edits `factory/project.md`, both on
  `escalate_paths`, so each PR waits for the owner.
- Step 7: public prose, approved doc by doc in its PR.
- Step 8: `.claude/agents/reviewer-leak.md` is on `escalate_paths` and the routing change is in
  `factory/config.json`, a protected path, so its PR waits for the owner.
- Step 3a: after it merges, add `leak_extra` (the template's `intents/*.md` and `inbox/*`, or more)
  to this repo's `factory/config.json`, a protected path, and to every other repo's, or those folders
  go unscanned.
- When a job escalates over a leak match on public text, or `preflight` warns about a brain run
  in the base: remove the text, or add the phrase to `brain.leak_allow` in `factory/config.json`.
- Every merge, and starting the factory (`/factory run`).

### Docs to update

| Doc | What changes | Step |
|---|---|---|
| `templates/config.json`, `README.md` (Configuration table), `templates/README.md`; the owner's `factory/config.json` | the `brain` block | 1 |
| `docs/adr/0008-the-brain-is-an-optional-core-feature.md`, `GLOSSARY.md` | written in this plan's PR | — |
| this plan's Done when, Pushed, not pulled bullet, the "read only the snapshot" line, and steps 5 to 8; `CHANGELOG.md` | the brain is pinned by commit, not copied | 2a |
| `factory/conventions.md`, `factory/project.md` | the precedence line; the reading list removed | 5 |
| `README.md` (`doctor` line) | the brain line | 6 |
| `README.md`, `INSTALL.md`, `templates/README.md`, `docs/threat-model.md` | the brain feature | 7 |
| `docs/threat-model.md`, `README.md` | the leak-review reviewer as a second reader of the brain, and what it can and cannot do | 8 |
| `templates/config.json`, `README.md` (Configuration table), `templates/README.md`, `CHANGELOG.md` | `brain.leak_extra`, the narrower scan and `preflight --leaks` | 3a |
| `CHANGELOG.md` | a line per step, under Unreleased | 1 to 8 |
| `docs/extraction/PLAN.md`, `docs/extraction/DEVLOG.md` | the "no brain links" decision points at ADR 8 | written in this plan's PR |

## Open

- An MCP or remote backend for a brain that is not on the local disk (a cloud session, a fresh
  VPS), behind the one read function.
- Adopting it in other repos, each with its own `brain` block, after this epic proves it here.
