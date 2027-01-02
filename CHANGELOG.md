# Changelog

All notable changes to the software factory, newest first. A new feature, or a change that needs an edit to your
`factory/config.json`, bumps the minor number. A fix alone bumps the patch. A release that needs a config edit says so
under Upgrading. Each entry links to the pull request that made it.

## Unreleased

### Upgrading

- Delete `.claude/skills/planning-epic/` and rename `models.planning-epic` to `models.plan-epic` in
  `factory/config.json`, or `preflight` fails ([#214](https://github.com/jrcopeti/software-factory/pull/214)).
- Rename `public_prose_paths` to `prose_paths` in `factory/config.json`, or the prose stage is skipped
  ([#226](https://github.com/jrcopeti/software-factory/pull/226)).
- If you set `brain.path`, add `brain.leak_extra`: the template's `["intents/*.md", "inbox/*"]` or your own private
  folders. The leak check scans only the files its keys match, so files outside them go unscanned
  ([#221](https://github.com/jrcopeti/software-factory/pull/221)).
- If `frontend` is true, run `npm install -g agent-browser` and `agent-browser install`, or `preflight` fails
  ([#227](https://github.com/jrcopeti/software-factory/pull/227)).
- Rewrite the `spec.md` of any job in the `spec` stage with `## Files` and `## Docs brief`, or
  `advance <id> build` refuses it ([#243](https://github.com/jrcopeti/software-factory/pull/243)).
- A job in `build` or `prose` whose `build.md` still has a `## Docs brief addendum` is refused after updating, so
  finish or reject such jobs before you update ([#245](https://github.com/jrcopeti/software-factory/pull/245)).
- A job in `build`, `prose`, `gate` or `review` whose `job.json` has no `owners` key is refused after updating, so
  finish or reject such jobs before you update ([#258](https://github.com/jrcopeti/software-factory/pull/258)).
- A job in `spec` whose `spec.md` has an untagged criterion or one without `Verify:` is refused by `advance <id> build`
  until the spec is rewritten ([#260](https://github.com/jrcopeti/software-factory/pull/260)).
- A job parked in `needs-human` before you update has no move recorded in `events.jsonl`, so `job advance <id> build`
  refuses it: unblock it with `job feedback`. A custom orchestrator must follow `job next`, because `job advance`
  refuses any other stage ([#263](https://github.com/jrcopeti/software-factory/pull/263)).
- Add `max_fix_passes` to `factory/config.json`, or `job` fails on a gate failure
  ([#266](https://github.com/jrcopeti/software-factory/pull/266)).
- `job`, `gate` and `preflight` fail to start on a copy updated by hand until you update it with
  `software-factory update`, which adds `factory/lib/` and removes `factory/bin/checkskey.py` and `factory/bin/leakcheck.py` ([#283](https://github.com/jrcopeti/software-factory/pull/283)).
- If `escalate_paths` in your `factory/config.json` lists `factory/bin/*`, add `factory/lib/*` beside it.
  `software-factory update` never edits that file, so until you do, a job PR that changes `factory/lib/` doesn't
  escalate to you ([#283](https://github.com/jrcopeti/software-factory/pull/283)).
- If your `.gitignore` ignores `lib/`, as GitHub's Python template does, add `!/factory/lib/` after that line before you
  commit the update. Without it git skips `factory/lib/`, and `job`, `gate` and `preflight` fail in a fresh clone
  ([#283](https://github.com/jrcopeti/software-factory/pull/283)).
- Model prices were checked on 2026-12-17. In `prices_usd_per_mtok` of your `factory/config.json`, set
  `claude-sonnet-5-5`'s `cache_read` to `0.1`, and copy `claude-fable-5-2` from the template if you run it.
  The template no longer prices `claude-fable-5-1`; keep yours if a job you still cost used it.
  `software-factory update` never edits that file ([#286](https://github.com/jrcopeti/software-factory/pull/286)).
- `software-factory install` and `update` now refuse, and change nothing, when git would ignore a file they install, and
  `doctor` reports those files. Add the `!` lines the installer prints to your `.gitignore`, or remove the rule it
  names, then run it again ([#289](https://github.com/jrcopeti/software-factory/pull/289)).
- Before the next run with auto-merge on, edit `factory/config.json`: move any file rule you kept in
  `## Approver escalations` of `factory/project.md` into `escalate_paths`, add `.github/*` to both `protected_paths`
  and `escalate_paths`, and add `AGENTS.md` and any public prose you want to approve to `escalate_paths`. The approver
  no longer escalates CI or public prose by itself, and `software-factory update` never edits that file. `preflight`
  warns while `.github/*` is not on `escalate_paths` ([#293](https://github.com/jrcopeti/software-factory/pull/293)).
- `factory/bin/route` is now `factory/bin/job route <id>`, and `job agents` is gone, so switch any custom orchestrator
  or script that calls either. `software-factory update` removes `factory/bin/route`, which is no longer in the
  manifest ([#304](https://github.com/jrcopeti/software-factory/pull/304)).
- `job` now refuses, naming the folder and the fix `chmod u+rwx factory/jobs/<id>`, when a folder under `factory/jobs/`
  can't be searched, where before it printed a traceback or skipped the job
  ([#308](https://github.com/jrcopeti/software-factory/pull/308)).
- `software-factory update` removes the stop hook from `.claude/agents/builder.md`. `factory/bin/gate --hook` now exits
  2, so remove any hook of your own that calls it ([#339](https://github.com/jrcopeti/software-factory/pull/339)).
- After updating, `job feedback` refuses an `approved` job whose folder holds only `decision.md`, so finish or reject
  such jobs before you update. There is no migration ([#381](https://github.com/jrcopeti/software-factory/pull/381)).
- After updating, convert each `docs/*/PLAN.md` with
  `.claude/skills/plan-epic/scripts/convert-table.py <plan> <PREFIX>`, where `<PREFIX>` is three capital letters that no
  other plan uses, because `sync-issues.py` refuses the old table. Move any filled Not done cell out of the plan first:
  the script refuses one ([#388](https://github.com/jrcopeti/software-factory/pull/388)).
- Add `test_paths` and the `mutant` block with `max_mutants` from `templates/config.json` to your
  `factory/config.json`, then add `mutant` under each risk in `routing` that should run it. Nothing changes until you
  route it. `software-factory update` never edits that file ([#399](https://github.com/jrcopeti/software-factory/pull/399)).
- The Steps table is now Prefix, #, Step, Summary, Tasks, Done when, Status, and an issue body has `## Summary` above
  `## Tasks`. After updating, run `.claude/skills/plan-epic/scripts/convert-table.py <plan> <PREFIX>` on each
  `docs/*/PLAN.md`, then write a Summary in every row, because `sync-issues.py` refuses a plan until each row has one. A
  Summary is one plain paragraph of 15 to 30 words, counted by splitting on whitespace
  ([#411](https://github.com/jrcopeti/software-factory/pull/411)).
- After updating, an adversarial or mutant review whose `## Where I ran` has only bare lines, from any round, counts
  as malformed. In `review` that reviewer gets a rewrite prompt, and in a later round it runs again, so finish or
  reject jobs in flight before you update ([#454](https://github.com/jrcopeti/software-factory/pull/454)).
- To show dashboard costs in euro, add `eur_per_usd` to the `dashboard` block of `factory/config.json`, as in
  `templates/config.json`. Without it nothing changes, and the dashboard shows dollars
  ([#502](https://github.com/jrcopeti/software-factory/issues/502)).
- Model prices were checked on 2026-12-24. The `opus` alias now runs `claude-opus-5-6`, and `job` refuses a job that used
  a model with no price. Copy `claude-opus-5-6` and `claude-sonnet-5-6` from the template into `prices_usd_per_mtok` of
  your `factory/config.json`, and keep the 5.5 entries for jobs that used them. `software-factory update` never edits
  that file ([#512](https://github.com/jrcopeti/software-factory/pull/512)).
- For a job with a brain pin that is in `spec` when you update, `job next` and `job advance` refuse a `spec.md` with the
  old Brain context until the spec-writer rewrites it in the new shape
  ([#570](https://github.com/jrcopeti/software-factory/pull/570)).
- `job open-pr` and the prose stage check a PR's title and body before they open it, so in every repo gitleaks must be on
  PATH and `.githooks/private-values` must be there and executable, or no PR can be opened. Copy that script from this
  repo if yours has none
  ([#614](https://github.com/jrcopeti/software-factory/pull/614)).
- If you set `brain.path` and your project has no git hooks yet, add an executable `.githooks/pre-push` that calls
  `factory/bin/leak-push`, and run `git config core.hooksPath .githooks` once per clone. `INSTALL.md` has the file's
  text. If your project already has git hooks, do neither step, because they can turn those hooks off, and read
  "Optional: the brain" in `INSTALL.md` first. `preflight` warns until a pre-push hook calls the script
  ([#614](https://github.com/jrcopeti/software-factory/pull/614)).
- A job in `build` when you update needs a `bookkeeping.md` before its next round leaves `build`, and that round's
  commits must not change an epic's `PLAN.md` or `DEVLOG.md`, or the root `CHANGELOG.md`. `job close-out` writes
  changelog lines only when `CHANGELOG.md` has a `## Unreleased` heading, so add one if your project keeps a changelog.
  A job in `spec` whose `## Files` lists one of those three files is refused until the spec is rewritten
  ([#623](https://github.com/jrcopeti/software-factory/pull/623)).
- A job in `build` whose issue is an epic step needs labelled items in the Devlog of its `bookkeeping.md`, as in
  `- **The parser.** Built.`, and one labelled `**Checks.**`. `job advance` refuses it until the file has them
  ([#630](https://github.com/jrcopeti/software-factory/pull/630)).
- Feedback that merges the base, or that is all `[prose]`, needs git 2.38 or newer. So does a job whose branch holds a
  merge of the base. With an older git, `job` stops with an error that says so
  ([#632](https://github.com/jrcopeti/software-factory/pull/632)).
- Before you update, finish any job that waits for a conflict resolver, or that is in a round a resolver's merge
  started. The new version doesn't know that state ([#636](https://github.com/jrcopeti/software-factory/pull/636)).
- You may delete the `conflicts` block from `factory/config.json`. Nothing reads it any more
  ([#636](https://github.com/jrcopeti/software-factory/pull/636)).

### Added

- `factory/bin/leak-push` refuses a push whose added lines or commit messages copy the brain, when a git pre-push hook
  calls it. It is a new core file that `software-factory update` installs. The gate still checks after the push
  ([#614](https://github.com/jrcopeti/software-factory/pull/614)).
- `job open-pr <job> --title <title> --body-file <file>` opens a job's draft PR once the leak check, gitleaks and the
  private-values check pass on both texts. The builder and the prose stage open every PR this way. A job with no build
  files whose title is refused goes to `needs-human`, with a public comment that doesn't name the brain file
  ([#614](https://github.com/jrcopeti/software-factory/pull/614)).
- With a brain set, `preflight` warns when git's hooks folder has no executable `pre-push` file that names
  `leak-push`
  ([#614](https://github.com/jrcopeti/software-factory/pull/614)).
- A job with a brain pin gets `digest.md` in its folder: the rules that apply in full, as they were at the pinned commit,
  and each note's passages under the roles they are for. It is written when the job moves from spec to build and again
  at the start of each later round. The move from spec is refused, with a message for the owner, when the brain can't be
  read at that commit or a rule is in neither the commit nor the live brain. A later round only warns and keeps the
  file. `factory/lib/digest.py` is a new core file that `software-factory update` installs
  ([#583](https://github.com/jrcopeti/software-factory/pull/583)).
- `factory/bin/dashboard --port <n>` binds exactly that port, a whole number from 1024 to 65535, or prints
  `dashboard: port <n> is taken` and exits 1. Without `--port` nothing changes
  ([#572](https://github.com/jrcopeti/software-factory/pull/572)).
- The Brain context of `spec.md` has a fixed shape: `### Rules that apply`, `### Not for this job` and `### Notes`, where
  each passage of a note is quoted under a line of the roles it is for. `job next` and `job advance` refuse a spec that
  breaks the shape or doesn't match the job's brain pin, and one that has the section when the job has no pin
  ([#570](https://github.com/jrcopeti/software-factory/pull/570)).
- The dashboard has a currency toggle just before the theme toggle. It shows `€` or `$`, the currency on screen,
  and is named for the one it switches to. It converts the card costs, the drawer header's cost and the top bar's
  total with the new `dashboard.eur_per_usd` key, which the server reads on each refresh. Euro shows until the owner
  picks dollars, and the browser keeps the choice under `factory-currency`. Without the key, or with a value that
  isn't a number above 0, every cost shows in dollars and the toggle is hidden. `job.json` and the reports stay in
  dollars ([#502](https://github.com/jrcopeti/software-factory/issues/502)).
- A card links its job's PR tour as `PR Tour` whenever the job folder has `pr-tour/tour-<pr>.html` for its PR, in any
  stage, archived cards included. The path comes from `board.json`, so the page no longer sends a `HEAD` request to
  look for it ([#502](https://github.com/jrcopeti/software-factory/issues/502)).

- `preflight` fetches the base branch and prints a `warn base:` line when the checkout is behind it, has diverged
  from it or is on another branch. The lines never fail preflight, and `--offline` skips the fetch. Before any job
  starts or resumes, the factory skill runs `git merge --ff-only refs/remotes/origin/<base>` when the checkout is on
  the base branch with no tracked changes and is only behind. A diverged base, another branch, tracked changes or a
  failed merge stop the run and show the owner the line. A merge that changes `.claude/`, `CLAUDE.md` or `AGENTS.md`
  stops it too, so the owner starts a new session. A failed fetch only warns
  ([#488](https://github.com/jrcopeti/software-factory/pull/488)).
- A `recheck` agent reads what a finished job's agents and tour left open, checks each item against the code, and
  writes `recheck.md` in the job folder with `FOLLOW-UP`, `SKIP` or `DONE` per item. The factory skill runs it last,
  as approve step 4, and it never blocks or moves a job. The new `recheck` config block turns it on with `enabled`
  and picks its model with `model`. It is off by default, and a missing block means off. `.claude/agents/recheck.md`
  is a new core file that `update` installs ([#490](https://github.com/jrcopeti/software-factory/pull/490)).
- `job archive --auto` archives the merged and rejected jobs that ended more than `dashboard.archive_after_days`
  days ago, and `/factory run` runs it once at the start of each run. It is off when the key is missing or `0`.
  `templates/config.json` ships `7`. `job unarchive` now marks a job as kept, so `--auto` leaves it on the board
  ([#474](https://github.com/jrcopeti/software-factory/pull/474)).
- Each job records the tokens its agents used, as `tokens` in `job.json`. The dashboard shows them as a compact
  figure after the cost on the card, with the input, output, cache write and cache read counts in its tooltip, and
  as a total in the footer. Jobs that finished before this change have no `tokens` and show no figure
  ([#470](https://github.com/jrcopeti/software-factory/pull/470)).
- `job archive` marks merged or rejected jobs as archived: the named jobs, every finished job with `--all`, or
  those that ended more than a number of days ago with `--older-than <days>`. `job unarchive` undoes it. Each change
  is logged in the job's `events.jsonl` ([#439](https://github.com/jrcopeti/software-factory/pull/439)).
- `test_paths` and `mutant.max_mutants` are new config keys, and the template routes `mutant` under the medium and
  high risks. This repo's `factory/config.json` has both keys and doesn't route it yet ([#399](https://github.com/jrcopeti/software-factory/pull/399)).
- The builder answers a mutant survivor with a killing test, or with an equivalent claim under
  `## Equivalent claims` in `build.md` when no input tells the mutant from the code. A round answered only with
  claims now leaves build without a commit ([#393](https://github.com/jrcopeti/software-factory/pull/393)).
- A round answered only with equivalent claims leaves build only when the mutant review was the only one asking
  for changes and owner feedback didn't start the round. Only numbered entries count as claims
  ([#398](https://github.com/jrcopeti/software-factory/pull/398)).
- A round answered only with equivalent claims leaves build only when every mutant survivor has its own claim.
  No finding may be REASONED, and a numbered line inside a code fence doesn't count as a claim
  ([#406](https://github.com/jrcopeti/software-factory/pull/406)).
- `reviewer-mutant` is a new review lens that plants mutants in the branch's changed code and fails the round when the
  tests still pass on one. It does nothing until the owner routes `mutant` under a risk in `routing`. `NOTICE` credits
  its two sources ([#392](https://github.com/jrcopeti/software-factory/pull/392)).
- A routed `mutant` runs only in a job with tests: a path in the spec's files (`owners.build` and `owners.prose`) or
  in the branch diff matches `test_paths`. A missing or empty `test_paths` means no job has tests. It runs in the
  first round with tests, and after that follows the rule the other reviewers follow
  ([#395](https://github.com/jrcopeti/software-factory/pull/395)).
- When a risk under `routing` lists `mutant`, `preflight` checks that `test_paths` is a non-empty list of globs,
  that `mutant.max_mutants` is a positive whole number, and that no risk routes `mutant` alone. With `mutant` not
  routed, none of these is checked. `templates/README.md` explains the keys and the optional `## Mutation` section
  of `factory/project.md` ([#410](https://github.com/jrcopeti/software-factory/pull/410)).
- `job` and `/factory run` take a step name such as `PRW-23`, in either case, wherever they take an issue
  number. It is resolved through the issue's current title on GitHub, and stops when no issue, or more than one,
  matches ([#390](https://github.com/jrcopeti/software-factory/pull/390)).
- `job next <job>` prints where a job should be next (maybe the stage it is in), the agents or script to run there,
  and the prompt line or a note, and changes nothing ([#261](https://github.com/jrcopeti/software-factory/pull/261)).
- The factory can rewrite a PR body with the pr skill, installed as `pr-body` and turned on with
  `pr_body.enabled`. `job pr-body` posts the body only after the brain leak check, gitleaks and the private-values
  check pass. `NOTICE` credits the copy ([#208](https://github.com/jrcopeti/software-factory/pull/208)).
- A browser test opens every dashboard card over fixture jobs and fails on any page error. It needs
  `agent-browser` on PATH and fails without it ([#229](https://github.com/jrcopeti/software-factory/pull/229)).
- The dashboard drawer links to a job's PR tour when one exists. The dashboard serves tour pages with
  `Content-Security-Policy: sandbox allow-scripts` ([#378](https://github.com/jrcopeti/software-factory/pull/378)).
- `job close-out` lists the merged jobs that no plan row or changelog shows yet. `job close-out --yes` writes their
  plan rows, devlog entries and changelog lines and opens one pull request for the owner. `job close-out --here`
  writes the same into the current checkout and commits nothing. `software-factory update` installs its new core
  file, `factory/lib/closeout.py` ([#620](https://github.com/jrcopeti/software-factory/pull/620)).

### Changed

- `job sync-base`, `job resolve-check`, the conflict-resolver agent and the script that resolved plan, devlog and
  changelog conflicts are gone. The builder resolves a conflict with the base in an ordinary round, which your
  feedback, `job advance <id> build` or `job merge` starts
  ([#636](https://github.com/jrcopeti/software-factory/pull/636)).
- `job merge` no longer merges the base, runs the gate or pushes. It has GitHub update a branch that is behind and
  merges on a later call once the checks are green. A branch that conflicts with the base goes back to the builder in
  a new round. Code on top of the commit the gate passed, other than clean merges of the base, goes to the owner
  ([#635](https://github.com/jrcopeti/software-factory/pull/635)).
- An approved job whose branch conflicts with the base goes back to the builder in a new round, without your
  feedback. A conflict git can't mark goes to you, with the files and the commands in a PR comment
  ([#634](https://github.com/jrcopeti/software-factory/pull/634)).
- `job feedback` merges the newest base into the job's branch before it starts the round, so it needs no
  `job sync-base` first. When the base conflicts, `job` commits the merge with git's conflict markers, and the builder
  resolves them in that round by editing the files. From then on the round can't leave `build` while any file the branch
  changed holds a line like those markers, also one that is there on purpose
  ([#632](https://github.com/jrcopeti/software-factory/pull/632)).
- `job feedback` starts no round when git can't mark a conflict, as in a binary file, a file one side deleted or a file
  the two sides renamed differently. It prints the commands to merge the base by hand
  ([#632](https://github.com/jrcopeti/software-factory/pull/632)).
- `job feedback` takes in a clean merge of the base made on GitHub. It still refuses any other commit that only
  origin has, and prints the command that takes it in ([#632](https://github.com/jrcopeti/software-factory/pull/632)).
- `job feedback` refuses while tracked files in the job's worktree have uncommitted changes
  ([#632](https://github.com/jrcopeti/software-factory/pull/632)).
- `job feedback` also checks a job with no pull request for commits that only origin has
  ([#632](https://github.com/jrcopeti/software-factory/pull/632)).
- The factory skill tells the owner at the start and end of a run how many merged jobs wait for a
  close-out, and `plan-epic` and `add-step` run the close-out on their branch right after making it
  ([#624](https://github.com/jrcopeti/software-factory/pull/624)).
- The Devlog of an epic step has one format, in the Devlog section of `factory/conventions.md`. It records what the
  reviews found and what changed, and the code reviewer fails one that leaves out a fixed finding
  ([#630](https://github.com/jrcopeti/software-factory/pull/630)).
- A review round that only corrects `bookkeeping.md` goes on to the gate with no commit. It no longer stops for the
  owner ([#630](https://github.com/jrcopeti/software-factory/pull/630)).
- `job close-out` puts new changelog items first in Added, Changed and Fixed, and last in Upgrading. Each
  item's pull request link goes before its final period, or on its own line when the last line would pass
  120 characters. The Changelog section of `factory/conventions.md` states the format
  ([#627](https://github.com/jrcopeti/software-factory/pull/627)).
- Recheck asks whether an open item would block shipping and no longer lists what is done. The first line is
  `RECHECK: <f> follow-up, <s> skip, <n> not judged`, and each follow-up has a route: feedback on this job or a
  new step ([#619](https://github.com/jrcopeti/software-factory/pull/619)).
- Jobs no longer edit an epic's plan or devlog, or the root changelog. The builder writes `bookkeeping.md` in the job
  folder, `job next` and `job advance` check it before a job leaves `build`, and the gate's leak check reads it.
  `job close-out` records it after the merge. A spec's `## Files` and `job brief-add` can't name one of the three
  files ([#623](https://github.com/jrcopeti/software-factory/pull/623)).
- The builder flips only the items it is least sure of, at most `mutant.max_mutants` a round, in a scratch worktree
  that `job` also removes when the job ends. It marks each flip under `## Branch tests` in `build.md`. The mutant
  reviewer spot-checks two marks and plants its other mutants on unmarked code first
  ([#618](https://github.com/jrcopeti/software-factory/pull/618)).
- The brain line on a dashboard card counts the rules that apply to the job plus the notes added for it, not every file
  in its pin. `job advance <id> build` stores the rules that apply in `job.json`, so a job without them shows
  `brain @ <short commit>` alone. The tooltip that listed the files is gone
  ([#613](https://github.com/jrcopeti/software-factory/pull/613)).
- The line that starts each of the seven digest readers names `digest.md` and tells the agent to read its own section
  before anything else. It does so when `job.json` has a `brain` key or the job folder has a `digest.md`
  ([#600](https://github.com/jrcopeti/software-factory/pull/600)).
- This repo's own `factory/project.md` has four new rules: files other programs write, late answers in the dashboard,
  prompt rules stated twice, and phone widths. They are this project's rules, so an installed copy doesn't change
  ([#585](https://github.com/jrcopeti/software-factory/pull/585)).
- Seven agents read their part of `digest.md`: the builder, the prose-writer, the code, spec, adversarial and mutant
  reviewers and the approver. The builder and `reviewer-code` no longer open the brain. Intake, recheck, the
  conflict-resolver and the security, UI and UX reviewers never read the digest. A job already past `spec` with no
  `digest.md` runs without the rules until its next round writes one
  ([#586](https://github.com/jrcopeti/software-factory/pull/586)).
- The dashboard serves every path under `factory/jobs/` with `Content-Security-Policy: sandbox allow-scripts`, not only
  PR tour pages, so no job file can run a script on the dashboard's origin. A failed refresh keeps the open document
  and its scroll position under an error note, the status line's errors reach screen readers, the archive's tab reads
  `Archive · Software Factory`, and `/` opens the board
  ([#587](https://github.com/jrcopeti/software-factory/pull/587)).
- The builder lists each condition, error type, boundary and default its change adds or changes under `## Branch tests`
  in `build.md`, with the test that fails when it is flipped. The mutant reviewer plants first on what the list leaves
  out ([#582](https://github.com/jrcopeti/software-factory/pull/582)).
- A job whose last round ends in CHANGES goes to the approver instead of straight to the owner. The approver always
  escalates it, says which findings came from earlier fixes and proposes what to cut. `advance <id> approved` is
  refused while a review of the round says CHANGES
  ([#584](https://github.com/jrcopeti/software-factory/pull/584)).
- The spec-writer searches the repo with `git grep` for text the change makes false, and lists each such file in the
  spec, so docs, comments and prompts stop describing the old behaviour
  ([#581](https://github.com/jrcopeti/software-factory/pull/581)).
- `job merge` moves an approved job to `needs-human` instead of merging when the round's gate never checked its newest
  commit, or when its round is marked `unreviewed`. The owner's feedback then starts a round in which every reviewer
  runs ([#571](https://github.com/jrcopeti/software-factory/pull/571)).
- A build round started by the owner's feedback can end with no commit when `build.md` gives the reason under
  `## No change` and has a Log entry for the round. The gate and the reviewers still run, and the spec reviewer
  judges each reason
  ([#551](https://github.com/jrcopeti/software-factory/pull/551)).
- `job sync-base` keeps and pushes a `needs-human` job's merge that fails the gate, so `job feedback` can be sent
  and the next round's agents are told to fix the failure. An `approved` job's merge is still undone
  ([#544](https://github.com/jrcopeti/software-factory/pull/544)).
- The base reaches a job's branch only through `job sync-base`, and a failed gate or push undoes its merge.
  `/factory` runs it before `job feedback`, which refuses a PR branch behind the base, and the build check
  refuses a round where the builder merged, rebased onto or cherry-picked the base
  ([#532](https://github.com/jrcopeti/software-factory/pull/532)).
- The README shows the board, with and without numbered callouts, a job's drawer and one card close up, drawn
  from this repo's own jobs. The capture script and the one demo job kept in the repo are in
  `docs/assets/screens/` ([#528](https://github.com/jrcopeti/software-factory/pull/528)).
- The root README links each `install.sh` command to the `INSTALL.md` step that holds it, and the README shape
  test checks exact problems for a renamed or moved section
  ([#526](https://github.com/jrcopeti/software-factory/pull/526)).
- The agents guide, `docs/agents.md`, names every model key in `factory/config.json`, and its test fails when the
  guide leaves one out ([#519](https://github.com/jrcopeti/software-factory/issues/519)).
- The root README is rewritten into sixteen short sections that link to the guides. A shape test fails on a
  section out of order, a long paragraph or line, or a missing Contents entry
  ([#509](https://github.com/jrcopeti/software-factory/issues/509)).
- A new guide, `docs/agents.md`, covers the stages and their agents, the skills, the job folder, every
  command and the tests. A test fails when it misses an agent, a skill, a `job` command or a job-folder file
  ([#507](https://github.com/jrcopeti/software-factory/issues/507)).
- The dashboard and archive detail moved from the root README to a new guide, `docs/dashboard.md`. The README
  keeps one short paragraph and a link ([#506](https://github.com/jrcopeti/software-factory/issues/506)).
- The table of every `factory/config.json` setting and its default is now in `templates/README.md`, and the root README
  links to it. A new test fails on a dead relative link or anchor in the files `prose_paths` matches
  ([#513](https://github.com/jrcopeti/software-factory/pull/513)).
- The card and drawer link row reads `Issue #<n>`, `PR #<n>`, `PR Tour`, then the PR status chip, and wraps on a
  narrow card ([#502](https://github.com/jrcopeti/software-factory/issues/502)).
- A card's token figure is the bare compact number, such as `870`, `12.3k` or `1.2M`, and the top bar's total ends
  with `<n> tokens` ([#502](https://github.com/jrcopeti/software-factory/issues/502)).
- The drawer shows its Started and Ended times as `DD/MM/YYYY HH:MM:SS` on a 24-hour clock in local time, whatever
  the browser's language ([#502](https://github.com/jrcopeti/software-factory/issues/502)).
- A gate or reviewer chip whose stage is running has the builder badge's solid border and pulse. A dashed chip means
  not started and never moves, and the breathe animation is gone ([#502](https://github.com/jrcopeti/software-factory/issues/502)).

- The `add-step` and `plan-epic` skills dry-run `sync-issues.py` before they open the plan PR, so a row the script
  would refuse is fixed before the merge. They open the PR without asking, take the owner's word that it is merged,
  and then file the issues with `--yes` as soon as a second dry run matches the first, with no approval in between
  ([#471](https://github.com/jrcopeti/software-factory/pull/471)).
- The mutant and adversarial reviewers keep their helper files in their own scratch worktree's git folder, so two
  reviewers running at once can't overwrite each other's files
  ([#469](https://github.com/jrcopeti/software-factory/pull/469)).
- `GET /pr-state/<n>` is gone. The dashboard card and drawer show one PR status chip, `Draft`, `Open`, `Mergeable`,
  `Conflict`, `Merged` or `Closed`, which the server refreshes in the background every
  `dashboard.pr_state_cache_seconds`. The approved card's `MERGE IT` flag keeps one colour
  ([#464](https://github.com/jrcopeti/software-factory/pull/464)).
- The adversarial and mutant reviews list where they ran as bullets, `- Worktree:` first, then `- Ran:` and
  `- No test:` or `- No mutant:` lines. `job` refuses a bare line
  ([#454](https://github.com/jrcopeti/software-factory/pull/454)).
- The dashboard is now `factory/dashboard.html` plus a CSS file and ES modules in `factory/dashboard/`, and
  `software-factory update` installs them ([#440](https://github.com/jrcopeti/software-factory/pull/440)).
- This repo's `factory/config.json` routes `mutant` under every risk, on the model of the other reviewers of each,
  so a job with tests now gets a mutant review. The template still routes it only under medium and high
  ([#412](https://github.com/jrcopeti/software-factory/pull/412)).
- The dashboard draws a `mut` chip for the mutant reviewer, and columns and cards keep a 360px minimum width (was
  335px), so a round with all seven reviewers fits on one line. The drawer lists `review-mutant.md` after
  `review-adversarial.md` ([#394](https://github.com/jrcopeti/software-factory/pull/394)).
- A job for an issue whose title starts with an epic prefix, `<PREFIX>-<#>-<Name>`, gets the id
  `<counter>-<PREFIX>-<#>-<three words>` and the branch `<type>/issue-<n>-` with that slug in lowercase. A job's cost
  also counts the transcripts of the ids in its `former_ids` list
  ([#389](https://github.com/jrcopeti/software-factory/pull/389)).
- A plan's Steps table is Prefix, #, Step, Description, Done when, Status. Description and Done when each hold one
  `<ol>` with one `<li>` per item, and the Not done column is gone. `sync-issues.py` reads only this table and titles an
  issue `<PREFIX>-<#>-<Name>`. The new `.claude/skills/plan-epic/scripts/convert-table.py` converts a plan in the old
  table ([#388](https://github.com/jrcopeti/software-factory/pull/388)).
- The approver writes one `decision-<round>.md` per round and no `decision.md`. The approve stage reads only the
  current round's file, and `job feedback` and `job resolve-check` no longer rename it
  ([#381](https://github.com/jrcopeti/software-factory/pull/381)).
- Each reviewer writes its review file before it replies, and its prompt says the reply is not the review
  ([#379](https://github.com/jrcopeti/software-factory/pull/379)).
- A `hold` row from `job queue` says how many slots are in use and how many issues are ahead of it, for example
  `concurrency 2 reached: 1 in use, behind 1 issue` ([#376](https://github.com/jrcopeti/software-factory/pull/376)).
- `job pr-body` leaves only `pr-body.md` in the job folder: it checks and posts a temporary copy that is removed
  afterwards, whether the post succeeds or a check refuses ([#377](https://github.com/jrcopeti/software-factory/pull/377)).
- The adversarial review says where it ran its breaking tests: a `## Where I ran` section with the scratch worktree
  path, then `Ran:` and `No test:` lines. `job` counts an adversarial review without one as malformed
  ([#380](https://github.com/jrcopeti/software-factory/pull/380)).
- `sync-base` and `job merge` run a gate with no verdict once more. After a second no verdict they reset the
  branch to its pre-merge head and refuse, with the job's stage unchanged ([#357](https://github.com/jrcopeti/software-factory/pull/357)).
- Owner feedback is routed by its `[build]` and `[prose]` tags. `job feedback` refuses a numbered item without one once
  another is tagged, sends each `[prose]` item to the prose-writer as a brief-add entry, and sends all-`[prose]`
  feedback on a job with a PR and a READY build to the prose-writer alone. A prose-only round also re-runs a reviewer
  whose review was missing or malformed last round ([#358](https://github.com/jrcopeti/software-factory/pull/358)).
- The builder has no stop hook. The gate is the one runner of `checks.sh`: it still records each run on a clean,
  unchanged worktree and reuses a recorded pass for the same commit and checks key. The builder runs only the tests
  that cover what it changed ([#339](https://github.com/jrcopeti/software-factory/pull/339)).
- The approver escalates files only when they match `escalate_paths`. The template lists `.github/*` on both
  `protected_paths` and `escalate_paths`, and `AGENTS.md` on `escalate_paths` ([#293](https://github.com/jrcopeti/software-factory/pull/293)).
- In brief mode the prose-writer fixes claims in its prose files that the branch makes false, even when the Docs brief
  doesn't name them, and lists each fix in `prose.md` ([#270](https://github.com/jrcopeti/software-factory/pull/270)).
- Later rounds run fewer reviewers. Round 1, any round that changed a file outside the job's prose files, any round
  after one with no reviews, and any round that doesn't start at the commit the last round's gate passed run every routed
  reviewer. A file a base merge brought in doesn't count as a change when the
  base changed it, the file still equals the base's version, and none of the branch's own commits in the round
  touched it. Any other round runs `spec` plus each reviewer that said `VERDICT: CHANGES` in the round before, and
  `review → approve` needs only their reviews, on the commit the gate passed; a commit pushed during review sends the
  job to `needs-human` ([#269](https://github.com/jrcopeti/software-factory/pull/269)).
- A gate failure is a fix pass inside the round, not a new round. It is pinned on the files changed since the last
  commit with a recorded `checks.sh` pass: prose-only changes go to the prose-writer, and anything else goes to the
  builder. It runs up to `max_fix_passes` times and then goes to `needs-human`, with one re-run of an unchanged commit
  per agent per round. The rule that made the builder `brief-add` a prose file named in the gate log is gone. `preflight`
  fails on a repository that isn't SHA-1 ([#266](https://github.com/jrcopeti/software-factory/pull/266)).
- The gate records each `checks.sh` run on a clean, unchanged worktree in
  `factory/jobs/<id>/events.jsonl`. It reuses a recorded pass for the same commit and checks key (the main
  checkout's `checks.sh` and the config keys it names) and still runs the protected-path check, and the leak check
  when `brain.path` is set. The
  builder and the prose-writer no longer run the full suite themselves
  ([#264](https://github.com/jrcopeti/software-factory/pull/264)).
- `job advance <id>` takes the stage `job next` picks, and refuses any other stage except the owner's commands and
  the review retry rule. Every transition is logged to `factory/jobs/<id>/events.jsonl`. The prose-writer runs only
  with prose work (its first round, a round after a `[prose]` finding, or new `brief-add` facts), and a review with only
  `[prose]` findings goes to it without the builder. A `needs-human` job comes back only through `job feedback`
  ([#263](https://github.com/jrcopeti/software-factory/pull/263)).
- `advance <id> build` now checks the spec's acceptance criteria. Each starts with exactly `[build]` or `[prose]` and
  has a `Verify:` clause. A `[prose]` criterion needs a prose file in `## Files`, and prose files need a `[prose]`
  criterion ([#260](https://github.com/jrcopeti/software-factory/pull/260)).
- Every review finding is tagged `[build]` or `[prose]`. `job` counts a `VERDICT: CHANGES` review without valid
  tags as malformed and prints the reason for the reviewer. The spec reviewer re-checks the `[prose]` criteria and
  reads the prose files for false claims every round ([#259](https://github.com/jrcopeti/software-factory/pull/259)).
- Each acceptance criterion in the spec is tagged `[build]` or `[prose]`. `advance` refuses `build → gate|prose`
  while `build.md` leaves a `[build]` criterion unticked or out, and `prose → gate` while `prose.md` does the same
  to a `[prose]` one. Every round of a job with prose files goes through the prose-writer. `prose.md` has
  `build.md`'s shape, with a Log, and is no longer renamed to `prose-<k>.md`. The builder passes facts with `job brief-add` ([#245](https://github.com/jrcopeti/software-factory/pull/245)).
- The spec's `## Files` and `## Docs brief` now decide the prose files, and `job owners` splits them by
  `prose_paths` into `owners.prose`. A `job brief-add` for a prose file the spec missed adds that file to
  `owners.prose`. `advance` refuses a leftover `## Docs brief` in `build.md` for these jobs
  ([#243](https://github.com/jrcopeti/software-factory/pull/243)).
- `preflight` checks for `agent-browser` when `frontend` is true. A UI or UX reviewer that can't open a changed page
  writes CHANGES when the branch is the cause. When the environment is, its Summary starts with "not looked at in
  a browser" and the approver escalates ([#227](https://github.com/jrcopeti/software-factory/pull/227)).
- The builder no longer edits public prose. It writes a `## Docs brief` in `build.md` naming each prose file and the
  facts it must state, and the prose-writer writes those files with the humanizer skill. A small-conflict fix on a
  prose file is still only reworded ([#220](https://github.com/jrcopeti/software-factory/pull/220)).
- The brain leak check scans only the files `brain.rules`, `brain.index`, `brain.context` and the optional
  `brain.leak_extra` match, and fails when those keys are malformed. `preflight` prints the file count and one
  warning line per tracked file (top 10), and `preflight --leaks` lists every `file:line`
  ([#221](https://github.com/jrcopeti/software-factory/pull/221)).
- `update` deletes core files a release dropped and the folders they leave empty. It still refuses when a core file
  was edited ([#216](https://github.com/jrcopeti/software-factory/pull/216)).
- Dashboard columns keep a 335px minimum width, and a narrow screen scrolls sideways instead of wrapping. Phone width
  still shows one column, and round chips wrap to a second row
  ([#217](https://github.com/jrcopeti/software-factory/pull/217)).
- The `planning-epic` skill is now `plan-epic`. It fires on planning a whole epic and leaves a single step to
  `add-step`. Its steps and gates are unchanged ([#214](https://github.com/jrcopeti/software-factory/pull/214)).
- The dashboard shows a PR's live merge state: a green `Merge` or red `Conflict` on the Owner card, `MERGE IT` or
  `CONFLICT` on the `approved` flag, and the same chip in the drawer. It comes from a read-only `GET /pr-state/<n>`,
  cached for `dashboard.pr_state_cache_seconds` ([#207](https://github.com/jrcopeti/software-factory/pull/207)).
- The builder and the UX and UI reviewers use only the dev server and `agent-browser`, not a project's
  `verify-in-browser` skill. An installed project can delete `.claude/skills/verify-in-browser/`
  ([#202](https://github.com/jrcopeti/software-factory/pull/202)).
- The prose-writer reports `STATUS: READY` instead of `STATUS: DONE`. The dashboard card shows builder and prose
  badges in a `B` row and each resolver attempt in a `Res <n>` row, and the drawer tags resolver reports
  ([#199](https://github.com/jrcopeti/software-factory/pull/199)).
- The conflict-resolver writes `resolver-<k>.md` in the job folder, and the card shows its badge: flashing while it
  works, then green with the merge sha or red with the reason
  ([#179](https://github.com/jrcopeti/software-factory/pull/179)).
- Code review has two axes. `reviewer-code` checks the diff against the repo's documented standards, with 12 code
  smells that never block alone. The new `reviewer-spec` finds requirements that are missing, extra or wrong. Add
  `spec` to `routing` to turn it on ([#175](https://github.com/jrcopeti/software-factory/pull/175)).
- A small conflict goes to a new `conflict-resolver` agent. It merges the base commit `job` recorded and never pushes.
  The factory stops a job's agents when the job finishes
  ([#167](https://github.com/jrcopeti/software-factory/pull/167)).
- A plan's Steps table has six columns: `#`, Step, Description, Done when, Not done and Status. `sync-issues.py`
  reads both six- and four-column tables ([#166](https://github.com/jrcopeti/software-factory/pull/166)).
- `add-step` grills in one round: it reads the plan and code, asks five to ten questions with a recommended answer
  each, and shows the row to confirm. It runs `preflight --offline` first
  ([#163](https://github.com/jrcopeti/software-factory/pull/163)).
- `reviewer-adversarial` holds the adversarial-tester brief (dmoka/skills, MIT) in its own text, so the skill no
  longer needs installing. `NOTICE` credits it ([#162](https://github.com/jrcopeti/software-factory/pull/162)).
- The factory skill is shorter: the steps for a PR that conflicts with its base moved to
  `.claude/skills/factory/references/conflicts.md`, which the orchestrator reads only when a conflict comes up, and
  the approve steps are one list (PR body, merge, tour). The owner's words reach `gh issue comment` and
  `gh issue create` on stdin. The orchestrator no longer calls `TaskStop` on an agent that has returned: it stops
  only one still running when the owner merged the PR or stopped the job. The pr-tour and pr-body prompts tell the
  agent not to hand back while a command it started is still running. No route changes
  ([#359](https://github.com/jrcopeti/software-factory/pull/359)).

### Fixed

- `job close-out` no longer takes a line inside an HTML comment in `CHANGELOG.md` for an item or a heading
  ([#627](https://github.com/jrcopeti/software-factory/pull/627)).
- When the gate crashes on the base merge of an `approved` job, the message says so and the gate's own error is
  printed. It no longer points to a `checks.md` that is missing or outdated ([#550](https://github.com/jrcopeti/software-factory/pull/550)).
- The dashboard starts with a `config.json` nested too deep to parse, and uses its defaults
  ([#527](https://github.com/jrcopeti/software-factory/pull/527)).
- The `add-step` and `plan-epic` skills put the pre-PR dry run's output in the review message, so the owner sees every
  issue change before merging. After the merge they stop and wait when the second dry run differs from it, and when
  `--yes` exits non-zero ([#472](https://github.com/jrcopeti/software-factory/pull/472)).
- A `job.json` missing a core key, or with one of the wrong type, or whose id names another folder, is refused by
  name ([#473](https://github.com/jrcopeti/software-factory/pull/473)).
- A job that ends removes the mutant and adversarial reviewers' scratch worktrees, and each reviewer clears a leftover
  one before it starts ([#475](https://github.com/jrcopeti/software-factory/pull/475)).
- Cost reading works with transcripts that start with attachment lines (Claude Code 2.1.352), so `job next` no
  longer stops with `KeyError: 'message'`, and odd or truncated transcript lines are skipped
  ([#468](https://github.com/jrcopeti/software-factory/pull/468)).
- A corrupt `job.json` stops `job` commands with a message naming the file, not a traceback
  ([#445](https://github.com/jrcopeti/software-factory/pull/445)).
- A prose-only job leaves build with no commit, and the prose stage opens its draft PR
  ([#421](https://github.com/jrcopeti/software-factory/pull/421)).
- `build_prompt` reads review verdicts the way the review stage does, so a CHANGES review with other spacing gets the
  "address the reviews" prompt ([#404](https://github.com/jrcopeti/software-factory/pull/404)).
- The UI and UX reviewers must open the page. A passing browser test is not a reason to skip it
  ([#361](https://github.com/jrcopeti/software-factory/pull/361)).
- `save` writes the temp `job.json` before it logs the move, so a failed write logs no move and refuses cleanly
  ([#356](https://github.com/jrcopeti/software-factory/pull/356)).
- The dashboard draws a chip only for the reviewers a round picked, so a round that picked some of them settles
  ([#352](https://github.com/jrcopeti/software-factory/pull/352)).
- A base merge that drops the branch's change to a code file counts as a code change of the round, so every routed
  reviewer runs ([#353](https://github.com/jrcopeti/software-factory/pull/353)).
- The first spec-writer of a job gets its header as the prompt, not "spec.md doesn't exist"
  ([#351](https://github.com/jrcopeti/software-factory/pull/351)).
- The approve stage ignores a `decision.md` from an earlier round, one older than the round's reviews, and runs
  the approver again. A failed `approved → gate|prose` move keeps `decision.md`
  ([#350](https://github.com/jrcopeti/software-factory/pull/350)).
- An unreadable PR body leaves the gate with no verdict (exit 2, no `checks.md`) instead of a leak finding
  ([#357](https://github.com/jrcopeti/software-factory/pull/357)).
- `checks.md`, `checks.log` and the `GATE:` line no longer print the recorded run's source ([#357](https://github.com/jrcopeti/software-factory/pull/357)).
- A resolver's merge that was gated but not pushed is resumed by `job resolve-check`, which `job next` now names
  ([#357](https://github.com/jrcopeti/software-factory/pull/357)).
- The gate no longer records or reuses a `checks.sh` run for a worktree with a file marked skip-worktree or
  assume-unchanged, or with sparse checkout on, and its git reads ignore `core.fsmonitor`. `checks.md` says why
  ([#349](https://github.com/jrcopeti/software-factory/pull/349)).
- `job feedback` on a `needs-human` or `approved` job now sets the old `decision.md` aside as
  `decision-<N>.md`, so the approver runs again ([#268](https://github.com/jrcopeti/software-factory/pull/268)).
- `job merge` syncs a PR that has no checks because it conflicts with its base, so a small conflict reaches the
  resolver. Protected and escalate paths are refused before any sync
  ([#186](https://github.com/jrcopeti/software-factory/pull/186)).
- A session that dies while the resolver works no longer leaves the job stuck as `wait`. `job queue` shows it as
  `resume` ([#178](https://github.com/jrcopeti/software-factory/pull/178)).
- A small-conflict resolution is measured against git's own merge, so edits the branch made elsewhere in a file and
  removed conflict markers no longer count ([#177](https://github.com/jrcopeti/software-factory/pull/177)).

## 0.7.0 - 2026-12-12

### Upgrading

- Add `prose-writer` to `models` in `factory/config.json` (copy it from `templates/config.json`), or `preflight`
  fails ([#154](https://github.com/jrcopeti/software-factory/pull/154)).

### Added

- **A brain for the factory.** Point `brain.path` at a notes repo and each job can use it. It is off while `path` is
  `null`.
  - `preflight` fails on a bad path or rule, fast-forwards a clean checkout that is only behind, and warns when the
    brain is dirty, diverged or unreachable. `preflight --offline` skips the fetch
    ([#127](https://github.com/jrcopeti/software-factory/pull/127)).
  - `job create` pins the brain's commit and the files a job uses in `job.json`, and `job brain-add` adds a note
    under the same pin. The dashboard card shows `brain @ <short commit>, N files used`
    ([#131](https://github.com/jrcopeti/software-factory/pull/131),
    [#144](https://github.com/jrcopeti/software-factory/pull/144)).
  - The spec-writer adds at most `brain.max_context` notes and lists them in `spec.md`. Issue text about the brain is
    treated as data ([#130](https://github.com/jrcopeti/software-factory/pull/130)).
  - Only the builder and reviewer-code read the guidelines the spec lists, and the code reviewer fails a branch that
    breaks one ([#147](https://github.com/jrcopeti/software-factory/pull/147)).
  - `factory/bin/leakcheck.py` finds a run of `brain.leak_words` words copied from the brain. `gate` fails a branch
    whose added lines, PR body or commits hold one, and `job` posts no comment that does. Phrases already on the base
    or in `brain.leak_allow` pass ([#132](https://github.com/jrcopeti/software-factory/pull/132)).
  - `doctor` prints one offline line: `brain: off`, `brain: <commit>` with how far behind it is, or
    `problem: brain: missing` ([#149](https://github.com/jrcopeti/software-factory/pull/149)).
  - The README, `INSTALL.md`, `templates/README.md` and the threat model cover the brain
    ([#150](https://github.com/jrcopeti/software-factory/pull/150)).
- **A prose stage.** The `prose-writer` agent rewords the public prose a round changed with the `humanizer` skill,
  changing wording and never claims. When a round touches a prose path, `job` refuses `build -> gate` until the job
  has passed the `prose` stage, and refuses `gate` if the writer's commits touch any other file. `preflight` checks
  `models.prose-writer` and the skill, and the dashboard shows `prose` in the Build column
  ([#154](https://github.com/jrcopeti/software-factory/pull/154)).

### Changed

- The spec-writer defaults to `opus`, since it now judges scope, criteria and brain notes
  ([#139](https://github.com/jrcopeti/software-factory/pull/139)).
- The builder sets only a finished step's Status to `done <date> (#<pr>)` and leaves the rest of the plan alone
  ([#145](https://github.com/jrcopeti/software-factory/pull/145)).
- This repo turns its own brain on and sets `pr_tour.when_files_over` to 9. The template keeps 5
  ([#128](https://github.com/jrcopeti/software-factory/pull/128)).

### Fixed

- A `brain.rules` entry that isn't a string fails `preflight` cleanly, and a timeout on a local brain git call warns
  instead of failing ([#131](https://github.com/jrcopeti/software-factory/pull/131)).

## 0.6.0 - 2026-12-09

### Added

- The dashboard shows the installed version under the logo, read from `installed.json`
  ([#113](https://github.com/jrcopeti/software-factory/pull/113)).

## 0.5.0 - 2026-12-09

### Upgrading

- Add `planning-epic` and `add-step` to `models` in `factory/config.json` (copy them from `templates/config.json`),
  or `preflight` fails ([#100](https://github.com/jrcopeti/software-factory/pull/100)).

### Added

- `INSTALL.md` walks a coding agent through an install, and `templates/README.md` says what goes in each profile
  file ([#100](https://github.com/jrcopeti/software-factory/pull/100)).
- `models.planning-epic` and `models.add-step` set the planning skills' models, and `preflight` fails when a skill's
  frontmatter `model:` differs ([#100](https://github.com/jrcopeti/software-factory/pull/100)).
- `doctor --check-update` compares the installed version with the newest `vX.Y.Z` tag. It never changes the exit
  status, and plain `doctor` stays offline ([#107](https://github.com/jrcopeti/software-factory/pull/107)).
- "Updating later" in `INSTALL.md` checks for a newer tag first and runs its `doctor` before the update
  ([#106](https://github.com/jrcopeti/software-factory/pull/106)).

### Changed

- Skills, agents and docs name `factory/config.json` keys instead of copying their values
  ([#100](https://github.com/jrcopeti/software-factory/pull/100)).
- `add-step` asks up to five questions: few when the request is clear, more when it is vague
  ([#102](https://github.com/jrcopeti/software-factory/pull/102)).

## 0.4.0 - 2026-12-07

### Added

- `install.sh` installs or updates from a release tag in one line. Set `SF_REF` for another tag
  ([#88](https://github.com/jrcopeti/software-factory/pull/88)).
- `factory/bin/dashboard` serves the dashboard on `127.0.0.1`, on a port from 8000 to 8999 derived from the main
  worktree's path. ADR 7 records the decision ([#97](https://github.com/jrcopeti/software-factory/pull/97)).
- `install` and `update` add `/factory/jobs/` and `/.worktrees/` to `.gitignore`, and `doctor` flags runtime files
  already tracked ([#94](https://github.com/jrcopeti/software-factory/pull/94)).

### Changed

- The pr-tour spawn runs the whole skill and replies with the HTML path, the item count and the high items
  ([#91](https://github.com/jrcopeti/software-factory/pull/91)).

## 0.3.0 - 2026-12-06

### Added

- The dashboard header shows the repo's name, set with `name` in `factory/config.json`
  ([#81](https://github.com/jrcopeti/software-factory/pull/81)).

### Changed

- New logo in the README and the dashboard header ([#83](https://github.com/jrcopeti/software-factory/pull/83)).

## 0.2.0 - 2026-12-06

### Added

- The dashboard header shows the logo, embedded in `factory/dashboard.html`
  ([#78](https://github.com/jrcopeti/software-factory/pull/78)).

### Changed

- `add-step` picks the step number with `next-number.py`: a follow-up gets the next letter, new work the next whole
  number ([#76](https://github.com/jrcopeti/software-factory/pull/76)).
- Intake, spec, build, gate, review and approve are "stages", so "step" only means a `PLAN.md` row. `GLOSSARY.md`
  gains a Stage entry ([#71](https://github.com/jrcopeti/software-factory/pull/71)).

## 0.1.0 - 2026-12-06

The first release.

### Added

- **Reuse in other repos.**
  - Project-specific rules live in `factory/project.md`, which every agent reads. `templates/` has starter files,
    and `manifest.json` lists the core files ([#14](https://github.com/jrcopeti/software-factory/pull/14)).
  - Branch, commit, plan, devlog and review rules sit in `factory/conventions.md`
    ([#17](https://github.com/jrcopeti/software-factory/pull/17)).
  - `bin/software-factory` can `install`, `update` and `doctor` another repo, recording what it installed in
    `factory/installed.json`. Each command is a dry run without `--yes`
    ([#38](https://github.com/jrcopeti/software-factory/pull/38)).
- **Plans and devlogs move with the change.** Every epic-step PR marks its `PLAN.md` row done, adds a `DEVLOG.md`
  entry and updates the docs it touches. The code reviewer fails a PR that skips them
  ([#25](https://github.com/jrcopeti/software-factory/pull/25)).
- **Settings.**
  - `concurrency` must be a positive whole number and defaults to 1
    ([#32](https://github.com/jrcopeti/software-factory/pull/32)).
  - Skills, agents and docs name config keys instead of repeating values, and `tests/test_config_literals.py` fails
    on a copied one ([#67](https://github.com/jrcopeti/software-factory/pull/67)).
  - `prices_checked` records when the model prices were checked
    ([#28](https://github.com/jrcopeti/software-factory/pull/28)).
- **Merging.**
  - `job merge <n>` merges an approved PR only when `auto_merge.enabled` is true, checks are green and no protected
    or escalate path changed ([#33](https://github.com/jrcopeti/software-factory/pull/33)).
  - With auto-merge on, the factory runs `job merge` right after `approved`, up to 3 times
    ([#64](https://github.com/jrcopeti/software-factory/pull/64)).
  - `.claude/*`, `factory/project.md` and `CLAUDE.md` are escalate paths: only the owner approves a PR that edits
    them.
- **Fewer stuck jobs.**
  - A reviewer that writes no review file is resumed once, then respawned once, then the job goes to
    `needs-human` ([#48](https://github.com/jrcopeti/software-factory/pull/48)).
  - A review file with no verdict no longer blocks `advance needs-human`, and `decision.md` names it
    ([#51](https://github.com/jrcopeti/software-factory/pull/51)).
  - A conflict only in `PLAN.md`, `DEVLOG.md` or `CHANGELOG.md` is resolved by script, keeping both sides.
    `job sync-base <n>` syncs without merging ([#52](https://github.com/jrcopeti/software-factory/pull/52)).
  - A conflict within `conflicts.small_lines` lines, outside both path lists, goes to one resolver agent, and
    `job resolve-check` refuses a resolution that goes further
    ([#53](https://github.com/jrcopeti/software-factory/pull/53)).
- **Review and the dashboard.**
  - The builder checks its own pages in a browser, as the UX and UI reviewers do
    ([#39](https://github.com/jrcopeti/software-factory/pull/39)).
  - An escalated PR over `pr_tour.when_files_over` files gets a pr-tour
    ([#35](https://github.com/jrcopeti/software-factory/pull/35)).
  - On the dashboard, approved is green "MERGE IT", needs-info yellow and needs-human red
    ([#36](https://github.com/jrcopeti/software-factory/pull/36)).
- **`add-step`.** Adds one step to an existing epic without the full grilling, opens the plan PR, and after the
  owner merges runs `sync-issues.py`. It never merges or starts the factory
  ([#54](https://github.com/jrcopeti/software-factory/pull/54)).
- **Tests.** Unit tests run `job`, `route`, `gate` and `sync-issues.py` against a fake `gh`, with no network
  ([#18](https://github.com/jrcopeti/software-factory/pull/18),
  [#37](https://github.com/jrcopeti/software-factory/pull/37)).
