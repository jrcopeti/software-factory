# Public prose: devlog

## 2026-12-24: Epic planned (PBP-1 to PBP-6)

The owner asked for a new epic for the README work, with the prefix `PBP`. Steps 33, 33a, 33b and
33c of the extraction plan were written on 13 December and never built. Since then the factory got
the dashboard redesign, the archive, token counts, the mutant reviewer and recheck, so the rows are
rewritten here, and the old ones are deleted and their issues (#234 to #237) closed.

What the grill found first:

- The root README is 226 lines, and about 40 of them are very long lines of dashboard detail.
- `docs/assets/workflow.png` shows neither recheck nor the mutant reviewer.
- `factory/jobs/` is gitignored and holds 164 jobs, nearly all merged, so a live board never has a
  card in every column. Four jobs ran all seven reviewers; one is job 159.
- `.claude/agents/builder.md` no longer names the README's Configuration table, so moving the table
  touches no file on `escalate_paths`.
- The test of that table is `tests/test_config_readme.py`. The old row called it
  `test_readme_config.py`.
- #236 and #237 carry the queue label.

The grill settled these:

- **Six steps.** The old four, plus a dashboard guide (without it the README's dashboard detail has
  no home) and the diagram as its own step.
- **The README's sections and order,** as the plan's Decisions list them. The owner's list, plus
  four the grill proposed: Follow one issue, What it costs, Troubleshooting, and the count of merged
  PRs in Why use it. A comparison with other tools and a FAQ were left out.
- **Configuration in the README is prose with a link.** The first proposal kept a table of five
  keys. The owner wanted no keys there at all.
- **No length cap.** The first proposal was a 250-line limit. The owner said the problem is the
  stacked blocks of detail, not the length, so the test checks paragraph length and section order.
- **Screenshots use real data.** The first proposal drew them from the test fixtures. The owner
  wanted real prefixes, ids and every reviewer, so the plan commits Demo jobs: real job folders,
  some set back to a state they were really in. The term is in `GLOSSARY.md`.
- **The run picture is redrawn** from a real run's lines, for the same reason.
- **The owner draws the diagram** with `diagram-viz`, outside the factory. The first proposal had
  the builder draw it.
- **No ADR.** Nothing here is hard to reverse.

The review of the plan added these before the PR:

- PBP-5 and PBP-6 are filed without the queue label, and no step starts before DSB-14a merges.
- A set-back demo job leaves out the files and fields written after the move it shows. Its final
  cost and tokens stay, and its start time is shifted against a fixed clock, since neither can be
  read back. The `brain` and `worktree` fields are dropped from every copy.
- The README's sixteen `##` headings are named exactly, and the shape test also checks line length.

## 2026-12-24: PBP-4, the workflow diagram

The owner picked the diagram from three layouts drawn with `diagram-viz`: a two-row flow, a list of
stages in one box, and the round drawn as a loop. The loop won, with the left side split into two
groups, What to build (planning, the issue queue) and Scope (intake, spec).

- `docs/assets/workflow.png` is the new picture and `workflow.html` beside it is its source. The
  old `workflow.html`, `pipeline.png` and `pipeline.html` are gone.
- The fix pass and the new round are two separate arrows back to build, and the review box names
  each lens, mutant included. UX and UI share one chip to fit the row.
- The frame is the skill's 1280×720, so the parked states and `sync-base` sit in one row under the
  round with no arrows to them. The README's alt text and the bullets under the image say who
  parks where.
- Every box has a coloured border, taken from the dashboard's dark colour tokens in
  `factory/dashboard/dashboard.css` and not from the `diagram-viz` palette. A state keeps its
  dashboard colour: `needs-info`, `needs-human`, merged, and the gate in the FAIL colour.
  `rejected` is orange, the owner's pick, the same as review. With eleven colours many pairs fail the
  skill's `check_palette.py` for colour-blind readers, so every box keeps its name in text.
- The PNG had no metadata to strip: `exiftool` found no writable tags and `.githooks/image-metadata`
  passes.

## 2026-12-24: PBP-1, the config reference moves to templates (#513)

The configuration table and its intro move from the root README to a `## Configuration` section of
`templates/README.md`, right before `## factory/config.json`. The root README keeps the heading, one
short paragraph and a link.

- `tests/test_config_readme.py` reads the table from `templates/README.md`, and the table's 38 entries
  in `tests/config_literals.allow` name that file. The entry for the README's first sentence stays.
- New `tests/test_repo_links.py` checks every Markdown file `prose_paths` matches. It reads inline
  links, images, reference definitions and HTML `src` and `href`, and skips code and `http` links.
  It found no dead link in the prose as it was.
- The step's tests can't all pass between the build and the prose stage, because the builder changes
  the tests and the prose-writer then moves the table. The builder checked them in a copy with the
  table moved by hand.
- The adversarial review found that the link test missed an unquoted HTML `src` or `href` and read links
  inside HTML comments. It now checks the first and skips the second.
- `INSTALL.md` said item 16 of `templates/README.md` covers the brain keys, but it is item 17. Fixed in this
  PR at the owner's request, outside the job: it now names the `brain` item, so a new item can't make it stale.

## 2026-12-24: PBP-2, the dashboard guide

The dashboard and archive paragraphs leave the root README for a new guide, `docs/dashboard.md`, with
six sections: Starting it, The board, The drawer, Problems, The archive, Themes and font. The README
keeps the `factory/bin/dashboard` block and one short paragraph with a link. The contributor hooks
paragraph goes too, since `AGENTS.md` covers the hook setup.

- `tests/test_config_literals.py` scans `docs/dashboard.md`, so the guide names config keys and
  never copies their values.
- The builder checked each README fact against `factory/lib/board.py`, `factory/lib/dashboard_server.py`,
  `factory/dashboard/*.js`, `factory/bin/job` and `factory/lib/commands.py`. No fact was dropped.
- Two corrections went to the prose-writer: the Build column also holds jobs in `gate`, and the
  dashboard's port comes from a hash of the main worktree's path, not from the `ports` key.
- New facts passed with `brief-add`: the stages each column holds and its who line, the repo name in
  the top bar, when each link in the link row shows, the card's risk, run time, brain line, badge and
  round rows and owner hint, how the drawer opens and closes and what its header holds, the status
  line's problem text, the clamp on `dashboard.pr_state_cache_seconds`, the archive commands'
  refusals, the server's Origin check, when the currency button shows, and the theme on a Back restore.
- `AGENTS.md` names `core.hooksPath` but not the `gitleaks` and `exiftool` installs the README
  paragraph had. A later change could add them.
- The mutant review found that nothing failed when `docs/dashboard.md` left `GLOBS`. A test now
  checks that the scan reads the guide.

## 2026-12-24: PBP-3, the agents and skills guide

A new reference guide, `docs/agents.md`, covers each stage and its agent, the skills, every file in a
job folder, every `job` command and the other scripts, and how the tests are laid out. The prose-writer
wrote it from the spec's brief and the builder's facts.

- New `tests/test_repo_agents_doc.py` reads four lists from the sources: the files in `.claude/agents/`,
  the folders in `.claude/skills/`, the subcommands in the usage text of `factory/bin/job`, and the
  job-folder entries in the `## Files` block of the factory skill. It fails when the guide's code spans
  miss one, so a new agent, skill, command or job file needs a line in the guide.
- `tests/test_config_literals.py` scans `docs/agents.md`, with a test that the scan reads it.
- The builder found that `job merge` also merges the base first and can exit with a SMALL-CONFLICT line
  for the conflict-resolver, which its usage line doesn't say, and that the orchestrator runs
  `job summary` at the end of a run as well as the owner. Both went to the prose-writer.
- The mutant review found that nothing proved a missing skill or job-folder file is reported, only a
  missing agent or `job archive`. Two cases now remove the `factory` skill and `spec.md` from a full page.

## 2026-12-24: PBP-3a added, the guide names every model key

The recheck after PBP-3 found that `docs/agents.md` never names `models.plan-epic` or
`models.add-step`, though both are keys under `models` in `factory/config.json`, and that no test
checks the guide's model keys. PBP-3a closes the gap as a follow-up to PBP 3.

- The `plan-epic` and `add-step` rows of the skills table name the key that sets each skill's model,
  never the value. The prose-writer writes them, since `docs/agents.md` is in `prose_paths`.
- `tests/test_repo_agents_doc.py` gets a "model keys" kind. It reads every key under `models` and
  every config section with a `model` field (`conflicts`, `pr_tour`, `pr_body`, `recheck` today) from
  `factory/config.json`, with no hard-coded list, so a new agent or a new model setting needs a line
  in the guide.
- The issue gets the queue label. It needs no config edit and no protected path.

## 2026-12-24: PBP-3a, the guide names every model key

The agents guide now names every model key in `factory/config.json`, and its test checks that it does.

- The `plan-epic` and `add-step` rows of the skills table in `docs/agents.md` name `models.plan-epic`
  and `models.add-step`, the keys that set each skill's model. The prose-writer wrote them.
- `tests/test_repo_agents_doc.py` has a fifth reader, `model_keys()`. It returns `models.<key>` for
  every key under `models` and `<section>.model` for every top-level section with a `model` field,
  all read from the config. Eleven keys today. A "model keys" kind in `missing()` reports each one the
  guide's code spans leave out.
- A new case removes `models.add-step` from a full page and expects exactly that key reported.
- The mutant review found that the reader could skip a `models.*` key or every `<section>.model` key
  and the tests would stay green. A new case removes each key from a full page in turn, the seven
  under `models` read from the config and the four section keys named, and expects that key reported.

## 2026-12-24: PBP-5, the root README in sixteen short sections

The root README is rewritten into the sixteen `##` sections the Decisions list, from Why use it to
More, in short blocks that link to `docs/agents.md`, `docs/dashboard.md` and
`templates/README.md#configuration`. The prose-writer writes it and the `docs/agents.md` preflight
line from the brief, since both files are in `prose_paths`.

- The preflight fast-forward detail leaves README step 4 for the `factory/bin/preflight` line of
  `docs/agents.md`.
- New `tests/test_repo_readme.py` holds the README to the section order, paragraphs of at most six
  source lines, lines of at most 100 characters (table rows, code and lines with a link or image
  aside) and a Contents link to every other section. Its cases change the real README text and check
  only the problem they add.
- The fence and heading-anchor code moves from `tests/test_repo_links.py` to a new helper module,
  `tests/markdown_text.py`, which both tests import.
- The builder passed these facts with `job brief-add`: 320 merged PRs in this repo, and over the 161
  merged jobs a lowest cost of $0.53, a median of $2.82 and a highest of $26.98. Follow one issue
  tells job 170 (PBP-2, issue #506, PR #515): two rounds, the second for one surviving mutant, $4.76.
- Proposal (follow-up): the same shape test could later cover `INSTALL.md` and
  `docs/threat-model.md`, matching the plan's open item.
- Round 1 reviews: the adversarial reviewer showed that an extra `##` heading indented by up to three
  spaces, or with a tab after `##`, got past the section and Contents checks. `problems()` now reads
  headings the way GitHub does. The mutant reviewer found no case for a six-line paragraph, a long
  HTML `<img>` or `<a>` line, or a table ending a paragraph, and each now has one. The stdin form of
  `job feedback` in Troubleshooting and the preflight sub-list's wording went to the prose-writer.
- Round 2 reviews: a Contents entry inside an HTML comment or a code span still counted as a link.
  The Contents check now drops comments and code spans first, as the link test does. New cases
  check that a link outside Contents doesn't count, that a heading with closing `#`s is the same
  section, and that a line indented four spaces is not a heading.

## 2026-12-24: PBP-5a added, README follow-ups from recheck

The recheck on PBP-5 (#509, PR #521) left four follow-ups. PBP-5a fixes them in one step, as a
follow-up to PBP 5.

- The done rows for PBP 2, 3, 3a and 5 cite their issue, where `factory/conventions.md` asks for the
  PR. The step fixes every such row, not only PBP 5's, so the plan follows the convention everywhere.
- Each `install.sh …` mention in the README links to the `INSTALL.md` step that holds the full
  command, rather than writing it inline, so README lines stay under 100 characters and the command
  lives in one place.
- Follow one issue says "waiting on you" and "You merged it" about the owner's merge of PR #515, and
  counts the 57 minutes "from the label" when they run from the job's start. The step names the owner
  and fixes the count.
- The renamed and moved heading cases in `tests/test_repo_readme.py` assert exact problem lists
  through `added()`, so a mutant that compares `sorted(sections)` fails.
- It is a new step and not feedback on #521, at the owner's call. It is filed with `--no-factory 5a`, and
  the owner labels it once #521 merges. It escalates like PBP 5, because it changes `README.md`.

## 2026-12-24: PBP-5a done, README follow-ups from recheck (#523, PR #526)

- The done rows for PBP 2, 3, 3a and 5 now cite their PRs, looked up with `gh`: #515, #517, #520 and
  #521. PBP 1 already cited PR #513 and PBP 4 cites no number, so both stay as they were.
- The renamed and moved heading cases in `tests/test_repo_readme.py` compare `added()` with the exact
  problem list. The renamed case also expects `Contents has no link to #commandz`. Changing the
  section check to compare `sorted(sections)` makes the moved case fail.
- The README's `install.sh …` links and the Follow one issue wording go through the prose stage.
- Checks: `tests.test_repo_readme` passes. The gate and the reviews run after this entry.

## 2026-12-24: PBP-6, README screenshots from this repo's own jobs (#528)

The README's pictures are now drawn from twelve demo jobs in `docs/assets/screens/jobs/`, copied
from this repo's own job folders, by `docs/assets/screens/capture.py`.

- The jobs: 163 (IMP-3) shows `needs-info`, 173 (PBP-5) `spec`, 168 (DSB-14a) `build` with its third
  round running, 171 (PBP-3) `gate`, 162 (IMP-2) `review` in round 5, 160 (DSB-13) `approve`, 170
  (PBP-2) `needs-human` and 172 (PBP-3a) `approved`. 159 (DSB-11, the drawer job), 161 (DSB-14), 155
  (MUT-7a) and 114 (PRW-18, a real rejection) are kept whole. That is five prefixes and a card in
  every column, with recent jobs that carry tokens.
- Each set-back job ends at a real `advance` line of its `events.jsonl` and keeps only the reports
  written at or before it. Its `job.json` takes that move's stage and round, with no end time, no
  merge fields and no later-round fields. It keeps its final cost and tokens. `capture.py` shifts its
  `started` in the temp copy so the card shows the real time from the start to the cut.
- The scrub goes three steps past the plan row: each `spec.md` loses its `## Brain context` section,
  each `checks` event loses its `key` field (gitleaks flags it), and the browser runs in UTC so no
  time zone shows. `job.json` also loses `brain` and `worktree`, and home paths become `~`.
- The board is wider than 1440px at its least column width, so the board shots are taken at the
  board's full width and scaled down to 1440px.
- `job summary` reads cost from Claude Code transcripts, which the demo jobs don't carry, so the run
  page's summary shows `$0.00`.
- `tests/test_repo_screens.py` checks the demo folders: report files only, the scrub, stage and
  round against the last move, no round past the job's, no end or merge fields before Done, and each
  set-back card's elapsed time.
- Proposals (follow-up): compare the dashboard's CSS hash with one `capture.py` records, so a stale
  screenshot fails a check, and test the README legends' length against `CALLOUTS` once the README
  is written in the same round as the test.
- Round 1 reviews: `capture.py` now runs in a browser session named for its process, so two runs no
  longer close each other's browser, and it draws every shot in its temp folder before it replaces
  the committed ones. Callouts 1, 4 and 5 on the board moved or shrank so they cover nothing. The
  test now finds a `## Brain context` heading with more on its line, a brain file named by its path,
  a Linux home path, a round that differs from the last move, and a rejected job's start. The
  dashboard plan's retake notes point at `capture.py` now that `docs/assets/dashboard.png` is gone.
- Round 2 reviews: the brain-file check now covers every brain folder of notes, nested paths
  included, a `## Brain context` heading counts in any report, and a home path in `job.json` or
  `events.jsonl` has its own case. Board callout 4 moved below the MERGE IT flag, where it covers
  nothing.

## 2026-12-26: PBP-6, the owner's feedback: one job in the repo, four pictures (#528)

The owner found the PR too big, at 244 files, 228 of them demo-job files. It now keeps the pictures
and one job.

- Only `159-DSB-11-archive-and-unarchive` stays under `docs/assets/screens/jobs/`, scrubbed as
  before. The other eleven folders are gone from the branch.
- `capture.py` takes the owner's job folder as `--jobs` and fails without it. It copies, scrubs and
  sets back the same twelve jobs, with the same cuts, in its temp folder only. The cuts it makes match
  the files the branch held before, file for file.
- The temp copies keep `job.json`'s `brain` field, so the cards show their "brain @ <commit>" line.
  The committed 159 still has none.
- The images are named for what they show: `dashboard.png`, `dashboard-callouts.png` (was
  `board.png`), `drawer.png` and `card.png` (was `needs-human.png`). `dashboard.png`,
  `dashboard-callouts.png` and `drawer.png` show the new wordmark logo, merged in from main.
  `card.png` shows only the card, so it has no logo.
- The drawer is in the dark theme. The close-up card is 159, set back to its `approve -> approved`
  move in the temp copy, with all seven reviewers' chips and the MERGE IT flag. The merge re-ran
  round 3's checks after that move, so the close-up keeps all of 159's reports.
- `run.html` and `run.png` are gone. They were a layout, not a capture of a real session.
- `tests/test_repo_screens.py` checks the one committed job and the four images, and runs
  `capture.py`'s copy, scrub and cut on a temp folder built from 159.
- Round 5's reviews found that `capture.py` scrubbed home paths in the JSON text, which broke the
  file when an escaped quote or newline followed a path. It now scrubs the values before writing them.
  The test gained a case for each scrub and cut rule that a planted bug got past.
- The plan's Decisions now say that the PBP 6 row's demo jobs and scrub tasks are out of date, and
  that there is no picture of the factory running.
- After round 6 the owner approved rewording those two tasks, so the row now says what `capture.py`
  does. Round 6's mutant review found three gaps in the scrub's tests, now covered: a path before an
  escape in `events.jsonl`, two paths in one string, and a path used as a key.

## 2026-12-28: PBP-7 added, tests for the README legends and a failed capture

- **Why:** job 175's recheck left two follow-ups, both missing tests. The owner had them checked
  against the code and asked for a step.
- **Taken:** the legend count against `CALLOUTS`, a failed run that must leave the committed
  pictures alone, and a `--jobs` folder that holds only some of the board's jobs.
- **Left out:** tests of `build_root`'s chip answers and of what `fake_gh.py` refuses. A wrong chip
  shows in the picture the owner looks at after every redraw.
- **Calls made:** the step changes no picture, no README line and not `capture.py`, so it touches
  no escalate path and needs nothing from the owner.
- **The plan PR's review found two gaps, fixed in the row:** the check for the failed-run test now
  names a planted bug that reaches the byte comparison, and the diff check reads the branch's own
  changes.
- **A second review found one more gap, fixed in the row:** the failed-run test must get past
  `main()`'s argument and missing-job exits, or it never reaches the stubbed `capture`.

## 2026-12-28: PBP-8 to PBP-11 added, the docs after the owner's read

- **Why:** the owner read the README and the two guides and marked what was wrong: too much about
  this repo's own merges, a What it is too thin to teach anything, a Follow one issue that confused,
  callouts for one card on the board picture, and a Sync-base section in one block.
- **Grill, two rounds.** The steps join this plan and are not a new epic.
- **Decided:** this repo is named once, in the README's opening, and only Follow one issue names a
  real job. That job is 159, whose folder is committed, and no longer 170.
- **Decided:** What it costs goes. The owner's reason: the figures depend on the models picked.
- **Decided:** first lines keep their capitals (`APPROVE`, `ESCALATE`, `GATE: FAIL`), in the docs and
  in the diagram, because that is what the agents and the gate write. The owner first asked for
  lower case and changed that on hearing why.
- **Decided:** the board picture numbers only board elements. A new `card-callouts.png` numbers one
  card, the brain line and the links included, and the dashboard guide shows it. The README keeps
  the plain card.
- **Decided:** the agents guide gets one picture per board column, and its commands are grouped by
  what they do, because the orchestrator runs most of the commands listed under the owner.
- **Decided:** the README's `job archive` row gives the full `factory/bin/job archive`, since `job`
  alone is not on PATH.
- **Decided:** the diagram's stops move to the top as plain text under "Might stop at". sync-base
  and the resolver leave that row. The owner draws it with `/diagram-viz`, outside the factory.
- **Calls made by the planner:** the dashboard guide's pictures ride with PBP-9 and get no step of
  their own; the Owner and Done column pictures go at Merge in the agents guide.
- **Glossary:** Demo jobs now says the docs' screenshots, not the README's. No ADR: nothing here is
  hard to reverse.
- **The plan PR's review found two gaps, fixed in the rows.** Job 159 was approved and merged by the
  factory, two days before `README.md` became an escalate path, so PBP-10's story now says that and
  what would happen today. The close-up card is a copy over the board, so PBP-9's card selectors
  start at the copy, and the meta line and the brain line are told apart.
- **A third finding needed no change:** the owner's bracketed notes stay unstaged in the working
  tree and are not part of the plan PR.

## 2026-12-29: PBP-7 done, tests for the README legends and a failed capture (#540, PR #568)

- **Built:** three tests in `tests/test_repo_screens.py`. None needs `agent-browser` or `exiftool`.
- **Legends:** each picture in `CALLOUTS` has as many numbered lines under it in `README.md` as it
  has callouts. The counts matched already, 8 for `dashboard-callouts` and 5 for `drawer`.
- **Failed run:** `main()` runs on stand-in pictures with a `capture` that writes the first shot and
  raises. Every stand-in keeps its bytes, and the exception is the stub's own.
- **Some jobs:** `--jobs` on a folder with only job 159 names the other eleven jobs and not 159.
- **Planted bugs, each undone:** deleting the last line of the drawer's legend failed the legends test (4
  against 5), and so did a sixth `drawer` callout (5 against 6). Moving the copy loop into the
  `finally` block failed the failed-run test on its byte comparison, with `dashboard.png` overwritten.
- **Round 1's mutant review** found four gaps in what covers `main()`, so three more tests joined: a
  whole run replaces every picture with its stripped shot, a `--jobs` folder that lacks one job is
  refused, and so is a run without `agent-browser` or `exiftool` on PATH.
- **Checks:** `tests.test_repo_screens` passes, also with neither tool on PATH. The gate and the
  reviews run after this entry.
