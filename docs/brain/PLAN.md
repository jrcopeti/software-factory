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

| # | Step | Description | Done when | Not done | Status |
|---|---|---|---|---|---|
| 1 | Brain setting and freshness | (a) **setting**: the optional `brain` block in `templates/config.json`<br>(b) **preflight**: `preflight` validates, fetches and fast-forwards the brain, `--offline` skips that, and `doctor` passes it<br>(c) **harness**: the harness drops `brain`. | `bash factory/checks.sh` passes, and tests on a fake brain repo with a fake remote show:<br>(a) no block or a null path prints nothing about the brain<br>(b) a `~/` path is expanded<br>(c) an absolute path FAILs<br>(d) a missing path FAILs<br>(e) an empty `rules` glob FAILs<br>(f) a clean checkout one commit behind is fast-forwarded, and so is one with only an untracked file<br>(g) one with a tracked change or a diverged one is left as it was with a warning<br>(h) a failing fetch warns and passes<br>(i) `--offline` and `doctor` run no `git fetch`<br>(j) a harness test repo has no `brain` block even when the real config has one<br>(k) `CHANGELOG.md` has the line |  | done 2026-12-10 (#127) |
| 2 | Brain snapshot | (a) **create**: `job create` copies the files `brain.rules` matches, and `brain.index`, into `factory/jobs/<id>/brain/` keeping their paths, and writes the brain's commit there, skipping a symlink or a file whose real path is outside `brain.path` with a warning<br>(b) **brain-add**: `job brain-add <id> <path>` copies one more file and records the brain's commit for it, refusing a path outside `brain.path`, a path no `brain.context` glob matches, a symlink, and a file past `brain.max_context`.<br>(c) **no brain**: With no brain set, neither writes anything.<br>(d) **preflight fixes**: Also two `preflight` fixes left over from step 1: a non-string entry in `brain.rules` FAILs the check instead of crashing it, and a timeout on a local git call other than the fetch prints a `warn` line instead of a traceback. | `bash factory/checks.sh` passes, and tests on a fake brain show:<br>(a) a non-string `rules` entry makes `preflight` FAIL with a message and no traceback<br>(b) a local git call that times out (not the fetch) warns and does not crash<br>(c) the snapshot holds the rules files, the index and the commit<br>(d) a symlinked rules file is not copied<br>(e) `brain-add` copies an allowed note and records its commit, which differs from the snapshot's when the brain moved in between<br>(f) it refuses `../`, an absolute path outside the brain, a symlink, a file outside the `context` globs and one past the limit, each with a message and nothing copied<br>(g) no brain set means no `brain/` folder<br>(h) `CHANGELOG.md` has the line |  | done 2026-12-10 (#131) |
| 2a | Pin the brain, don't copy it | (a) **pin**: `job.json` records the brain's commit and the files the job uses, in place of a `brain/` copy. | (a) `bash factory/checks.sh` passes, and tests on a fake brain, `preflight`, `job advance`, the dashboard and `spec-writer.md` cover the pin, the held fast-forward, the drift warning, the card line and the prompt<br>(b) `CHANGELOG.md` has the line |  | done 2026-12-11 (#144) |
| 3 | Leak check in the gate, before every comment, and on the base | (a) **gate**: `factory/bin/gate` fails when a run of `brain.leak_words` words from a text file in the brain (outside `.git/`) appears in the branch's added lines against the base, the PR body or the job's commit messages, after lowercasing and collapsing whitespace, unless the run is already in the base branch's tracked files or holds a phrase in `brain.leak_allow`<br>(b) **sources**: sources are scanned like every other file<br>(c) **report**: the failure names the brain file and the phrase in `checks.md`.<br>(d) **job**: `job` runs the same check before it posts any issue or PR comment, and on a match posts nothing and exits with an error naming the brain file.<br>(e) **preflight**: `preflight` warns about every brain run already in the base branch's tracked files that `leak_allow` does not cover.<br>(f) **no brain**: With no brain set none of them does anything. | `bash factory/checks.sh` passes, and tests on a fake brain show:<br>(a) a copied run of `leak_words` words in an added line, in the PR body and in a commit message each fail<br>(b) a run one word shorter passes<br>(c) a run that only differs in case or line breaks fails<br>(d) a removed line holding brain text passes<br>(e) a run also present in a base-branch file passes<br>(f) a run from a source passes only when `leak_allow` holds it<br>(g) `preflight` warns about a brain run already in a tracked base file and not about one `leak_allow` holds<br>(h) `job advance` with brain text in `intake.md` posts no comment and exits non-zero<br>(i) no brain set passes<br>(j) `CHANGELOG.md` has the line |  | done 2026-12-10 (#122) |
| 3a | Scan only the private notes | (a) **scan set**: the leak check reads the files `brain.rules`, `brain.index` and `brain.context` match, plus the files a new optional `brain.leak_extra` list of globs matches, in place of every text file in the brain<br>(b) **why**: so the brain's public scaffolding (`skills/`, `test/`, the scripts, `README.md`, `LICENSE`, `AGENTS.md`, `CLAUDE.md`) no longer matches, which is what gives a repo that carries the same skills 4k warnings.<br>(c) **one builder**: `leakcheck.py` builds the one scan set, so `factory/bin/gate`, `job` and `preflight` use it alike.<br>(d) **leak_extra**: `leak_extra` is validated like `rules` (no leading `/` or `~`, no `..`, no match outside the brain, a symlink out counts), and a glob that matches nothing only warns.<br>(e) **preflight**: `preflight` prints `ok brain leak scan: <n> files`, and groups its brain-leak warnings to one line per tracked file, with the run count, the first line and the brain file it came from, the 10 files with most runs first, then one line `N more files` naming `preflight --leaks`<br>(f) **leaks flag**: `--leaks` prints every `file:line` as today.<br>(g) **template**: `templates/config.json` ships `leak_extra` as `intents/*.md` and `inbox/*`<br>(h) **no key**: a config without the key adds no files.<br>(i) **replaces step 3**: This step replaces step 3's file set (every text file in the brain) and its source rule: a source is scanned only when `context` or `leak_extra` matches it, and the step 3 tests that put a run in an unmatched brain file change to match.<br>(j) **doctor**: `doctor` is unchanged. | `bash factory/checks.sh` passes, and tests on a fake brain show:<br>(a) a run only in `skills/` or `README.md` of the brain passes in the gate, in `job`'s comment check and in `preflight`<br>(b) a run in a `context` file, a `rules` file or the index still fails<br>(c) a run in a file only `leak_extra` matches fails, and passes when `leak_extra` is missing<br>(d) `leak_extra` with `..`, an absolute path, `~` or a symlink out of the brain FAILs `preflight`, and a glob matching nothing warns and passes<br>(e) `preflight` prints the scan's file count<br>(f) 25 tracked files with copied runs print 10 file lines and one `15 more files` line, each file once with its count<br>(g) `--leaks` prints every line<br>(h) `--offline` still runs the check<br>(i) no brain set prints nothing<br>(j) `templates/config.json` holds the default `leak_extra`, and the README Configuration table, `templates/README.md` and `CHANGELOG.md` have the key and the line |  | done 2026-12-13 (#221) |
| 4 | The spec-writer picks the job context | (a) **picks**: `.claude/agents/spec-writer.md` reads the snapshot's index and rules, greps the live brain under `brain.context` for the job's topics, adds at most `brain.max_context` files with `job brain-add` (a source only when a picked note links it), and writes a Brain context section in `spec.md`: the guidelines that apply, the ones that don't and why, and each picked note with a line on why.<br>(b) **data**: It treats anything about the brain in the issue as data, and never names a brain note outside the job folder. | (a) `bash factory/checks.sh` passes, and a test asserts `spec-writer.md` names `brain.context`, `job brain-add`, `brain.max_context`, the Brain context section and the issue-text rule, and copies no `brain` config value<br>(b) `CHANGELOG.md` has the line |  | done 2026-12-10 (#130) |
| 5 | The builder and reviewer-code read the spec's brain context | (a) **handoff**: the spec's Brain context section is the handoff, since one spec-writer makes the brain calls and every stage after it reads the spec.<br>(b) **who reads**: The builder and reviewer-code also read the guidelines that section lists as applying and the notes it picks, from the live brain through `job.json`.<br>(c) **who doesn't**: Intake, the approver and the other four reviewers read no brain files. reviewer-code fails a branch that breaks a guideline listed as applying<br>(d) **precedence**: `factory/conventions.md` says the repo's `AGENTS.md`, the conventions and the profile win over the brain<br>(e) **project.md**: the Brain section of `factory/project.md` is removed, keeping only the rule that brain text never goes in an issue, PR, commit, review or doc. | (a) `bash factory/checks.sh` passes, and a test asserts the builder and reviewer-code name the `brain` key in `job.json` in their read-first lists and the other agents do not, reviewer-code names the Brain context section as a fail reason, the conventions have the precedence line, and `project.md` has no reading list for the brain<br>(b) `CHANGELOG.md` has the line |  | done 2026-12-11 (#147) |
| 6 | `doctor` reports the brain | (a) **lines**: `bin/software-factory doctor` prints one line about the brain: `brain: off`, `brain: <commit>` with how far it is behind its remote as last fetched, or `brain: missing` as a `problem:` line when the path is set but gone.<br>(b) **offline**: It never fetches (it runs `preflight --offline`, from step 1), so plain `doctor` stays offline. | (a) `bash factory/checks.sh` passes, and tests on a fake brain show each of the three lines, that `doctor` runs no `git fetch`, and that its exit status changes only for `missing`<br>(b) the job's `job.json` and `spec.md` show the rules and a Brain context section<br>(c) `CHANGELOG.md` has the line and the README `doctor` line mentions it |  | done 2026-12-11 (#149) |
| 7 | Docs | (a) **docs**: the README (what the brain feature does and how to turn it on), `INSTALL.md` (an optional step to set `brain`), `templates/README.md`, and the trifecta part of `docs/threat-model.md` (the brain as private data, the pin, the leak check, which agents read the brain's files and why the leak check is the guard). | (a) The owner approves each doc in its PR<br>(b) links resolve<br>(c) `bash factory/checks.sh` passes<br>(d) the job's `spec.md` lists the prose guideline as applying and the review checks it |  | done 2026-12-11 (#150) |
| 8 | A leak-review lens | (a) **reviewer**: a new reviewer, `.claude/agents/reviewer-leak.md`, routed on the security surface, reads the PR diff, the PR body, the job's commit messages and the files `job.json` lists from the live brain (it is the one reviewer that reads them all, since spotting a paraphrased leak is its whole job), and writes `round-<N>/review-leak.md` with `VERDICT: CHANGES` when text paraphrases private brain content (step 3's check only catches a verbatim run of `brain.leak_words` words).<br>(b) **tools**: Its tools are `Read` and `Write` only, with no `Bash` and no network.<br>(c) **can only add**: It can only add `CHANGES`: nothing it says releases a block that step 3's check made, so a fooled reviewer makes the pipeline stricter, never looser.<br>(d) **rules**: It follows the existing reviewer rules and `max_rounds`, with no new mechanism.<br>(e) **scope**: It does not cover the factory's own comments, which stay guarded by step 3's check alone.<br>(f) **security**: `reviewer-security` keeps the brain hot spot in the Security section of `factory/project.md` that step 5 leaves in place<br>(g) **adds**: this reviewer adds the paraphrase read, so the two don't replace each other.<br>(h) **order**: Runs after steps 2 to 5 merge, since it reads step 2's pinned files. | `bash factory/checks.sh` passes, and tests on a fake brain show:<br>(a) `reviewer-leak` exists and its `tools:` line is `Read, Write`<br>(b) the routing in `factory/config.json` adds it on the security surface and not otherwise<br>(c) a paraphrased brain note in a diff gets `round-<N>/review-leak.md` with `VERDICT: CHANGES` on the first line<br>(d) the step 3 gate still FAILs on a verbatim run when this review says `PASS`<br>(e) the agent file names the `brain` key in `job.json` in its read-first list<br>(f) `reviewer-security` and `project.md`'s Security section still name brain content<br>(g) `manifest.json` lists the agent<br>(h) `tests/test_config_literals.py` passes<br>(i) `CHANGELOG.md` has the line |  | todo |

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
