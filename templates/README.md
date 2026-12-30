# Profile templates

These three files are the starting point for a project's **profile**: the part of the factory
that describes your project. The core (agents, skills, scripts) is the same in every project and
`update` replaces it. The profile is yours, and `update` never touches it.

| Template | Installed as | Who reads it |
|---|---|---|
| `project.md` | `factory/project.md` | every agent, next to `AGENTS.md` |
| `config.json` | `factory/config.json` | the factory skill, the scripts in `factory/bin/` and the agents |
| `checks.sh` | `factory/checks.sh` | the gate, on every build round |

`install` copies each one into the target only when the target doesn't have it yet.
[INSTALL.md](../INSTALL.md) walks an agent through the whole install, and this README is written for
you or for the agent that does it for you.

- `project.md` holds the project's own rules, which every agent reads next to `AGENTS.md`. Edit it
  before the first run, and when the project's rules, risks or users change.
- `config.json` holds every setting the factory has. Edit it before the first run, and when you want
  to change a setting. Only the owner edits it after the first commit.
- `checks.sh` holds the project's tests, lint and build, which the gate runs. Edit it before the
  first run, and when the commands that prove a branch is good change.
- This README is the guide to the other three and the reference for every setting. You read it and
  don't edit it. It is not copied into your repo, so read it from the release you installed.

Fill in all three before the first `/factory run`. When you're done, `doctor` must print
`preflight: ready` and `doctor: ok`.

## factory/project.md

The project's own rules. Agents read it on every job, so each line costs tokens and attention.
Keep it short and specific. Keep all six headings, because agents look for them by name. Under a
heading that doesn't apply, write `None.`

- **Project.** What the project is and what it is for, in a few lines. Intake judges every issue
  against this, so say what is out of scope too.
- **Reject rules.** Requests intake must refuse, such as "anything that adds a paid dependency",
  or "changes to the public API without a version bump".
- **Security.** The places where the project is most exposed: auth, payments, user input that
  reaches a query or a shell, secrets. The security reviewer checks each item on every PR that
  touches the security surface.
- **UX.** Who the users are and what to check for them. The UX reviewer runs only when
  `frontend` is true in `config.json`.
- **UI.** Where the design tokens live (the theme file, CSS variables) and what the rendered
  output is. The UI reviewer runs only when `frontend` is true.
- **Approver escalations.** The kinds of change the approver must always hand to you, beyond the
  judgment calls it already makes (money, access and identity, a change affecting the pipeline, a
  possible leak of a secret or personal data, migrations, new dependencies) and any file matching
  `escalate_paths`. Write kinds of change here, never a file or folder: a file goes on
  `escalate_paths` in `config.json`.

A project that has a mutation-testing tool set up may add an optional `## Mutation` section that
names the tool's command. It is not one of the six required headings. With it, the mutant
reviewer runs that command on the changed files. Without it, the reviewer plants mutants by hand.

Don't put settings here. A model, a label, a path or a limit goes in `config.json`, and the
profile names the key if it needs to.

## factory/checks.sh

The project's tests, lint and build, as one script. The gate runs your **main checkout's** copy
inside each job's worktree, so a branch can't change the checks it is judged by. The gate runs
it after the builder hands back and records the result, and reuses a recorded pass for the same
commit, so it runs once per commit. Change `checks.sh` in the main checkout and the next gate
runs it again.

- Exit 0 only when the branch is good enough to review. Exit non-zero on any failure.
- Keep `set -euo pipefail`. Make it non-interactive and deterministic: no watch modes, no prompts.
- Never rewrite files: no `--fix`, no formatter in write mode. Check mode only.
- Keep it fast. It runs at least once per round, and a job can have `max_rounds` rounds. A gate
  failure can run it again in up to `max_fix_passes` fix passes in the same round.
- Take the commands from the project's own docs and CI: `AGENTS.md` or `CLAUDE.md`, the package
  scripts, the `Makefile`, `pyproject.toml`, `.github/workflows/`. Use what CI runs.
- If a fresh worktree needs dependencies installed first, write that setup in `AGENTS.md`. The
  builder runs it in round 1. Install nothing in `checks.sh` itself.
- It must pass on the base branch today. Run `bash factory/checks.sh` from the repo root before
  the first job. A gate that fails on the base fails every job.

## Configuration

`factory/config.json` holds the settings. Only you edit it, and the gate fails a branch that changes
it. These are the defaults the installer copies from `templates/config.json`.

| Setting | Default | What it does |
|---|---|---|
| `name` | empty | The `owner/name` shown on the dashboard; empty uses the repo of the jobs' issues |
| `concurrency` | `1` | Jobs that run at the same time |
| `auto_merge.enabled` | `false` | The factory merges approved PRs itself ([ADR 6](../docs/adr/0006-auto-merge-is-opt-in.md)) |
| `max_rounds` | `3` | Build rounds per job before it goes to `needs-human` |
| `max_fix_passes` | `2` | Fix passes after a gate failure within one round before the job goes to `needs-human` |
| `conflicts.small_lines` | `20` | Optional `conflicts` block: largest conflict (in lines) `job sync-base` hands to a resolver agent |
| `conflicts.model` | `sonnet` | Model for that resolver |
| `base_branch` | `main` | The branch PRs target |
| `prose_paths` | empty | Globs, relative to the repo root, of public prose files such as the README; the builder never edits them, and the prose-writer writes the files in `owners.prose` (the spec's Docs brief plus any the builder adds with `job brief-add`) before the gate; a missing key means an empty list |
| `test_paths` | `tests/*`, `test/*`, `*/tests/*`, `*/test/*`, `spec/*`, `*/spec/*`, `__tests__/*`, `*/__tests__/*`, `*Tests/*`, `test_*`, `*/test_*`, `*_test.*`, `*.test.*`, `*.spec.*`, `*_spec.*`, `*Test.*` | Globs of test files, matched as `protected_paths` is, so `*` also matches `/`; a routed `mutant` reviewer runs only in a job whose spec's files or branch diff match one, and a missing or empty list means no job has tests |
| `frontend` | `false` | Adds the UX and UI reviewers and gives agents ports to open pages |
| `labels` | `factory`, `factory:needs-info`, `factory:needs-human`, `factory:approved` | The `queue`, `needs_info`, `needs_human` and `approved` labels |
| `branch_types` | `feat`, `fix`, `docs`, `chore`, `refactor`, `test`, `ci` | Types allowed in branch names |
| `models` | `intake`, `spec-writer` and `approver`: `opus`; `plan-epic` and `add-step`: `fable`; `builder` and `prose-writer`: `sonnet` | Model per agent, and for the two planning skills |
| `pr_tour.when_files_over` | `5` | A PR for the owner with more files than this gets a pr-tour |
| `pr_tour.model` | `sonnet` | Model for the pr-tour |
| `dashboard.pr_state_cache_seconds` | `60` | How often the dashboard asks `gh` for each open PR's status, from 30 to 300 seconds |
| `dashboard.eur_per_usd` | `0.92` | Euros per US dollar, for the dashboard's currency toggle; a missing key shows dollars and no toggle |
| `dashboard.archive_after_days` | `7` | Days after a merged or rejected job ended before `/factory run` archives it; `0` or a missing key turns auto-archive off |
| `pr_body.enabled` | `false` | When `true`, the PR body is rewritten with the pr skill before the owner sees the PR |
| `pr_body.model` | `sonnet` | Model for the agent that writes the PR body |
| `recheck.enabled` | `false` | When `true`, the recheck step runs |
| `recheck.model` | `opus` | Model for the recheck agent |
| `routing` | `code`, `spec` and `adversarial` reviewers on `sonnet` for low, medium and high risk, plus `mutant` on `sonnet` for medium and high | Reviewers and models per risk |
| `surface_reviewers` | `ui`: `ux` and `ui`; `security`: `security`; all `sonnet` | Extra reviewers for the surfaces a PR touches |
| `mutant.max_mutants` | `10` | Most new mutants the mutant reviewer plants in one round, and the most items the builder flips in one round; replanted survivors and judged claims don't count |
| `protected_paths` | `factory/checks.sh`, `factory/config.json`, `.github/*` | Paths no job may change, or the gate fails |
| `escalate_paths` | `.claude/*`, `factory/project.md`, `CLAUDE.md`, `factory/bin/*`, `factory/lib/*`, `docs/adr/*`, `GLOSSARY.md`, `README.md`, `docs/threat-model.md`, `.github/*`, `AGENTS.md` | A PR that touches one goes to you |
| `ports.base`, `ports.step` | `5100`, `10` | Port for a job's builder is `base + step * job number` |
| `prices_usd_per_mtok` | a price per model | Per million tokens, used for job costs |
| `prices_checked` | `2026-12-24` | When the prices above were last checked against Anthropic's published pricing |
| `brain` | `path` `null`; `rules`: `taste.md`, `guidelines/*.md`; `index`: `index.md`; `context`: `notes/*.md`, `sources/*.md`, `decisions/*.md`, `projects/*.md`; `leak_extra`: `intents/*.md`, `inbox/*`; `max_context`: `5`; `leak_words`: `12`; `leak_allow`: `[]` | Optional, off while `path` is `null`: a `~/` path to your private brain, which `preflight` checks, fetches and fast-forwards (read-only otherwise). The leak check scans only the files `rules`, `index`, `context` and `leak_extra` match |

## factory/config.json

Every setting the factory has. Skills, agents and docs name these keys and read the values from
this file, so this is the one place to change one.

After your first commit, **only you edit it**. It is on `protected_paths`, so the gate fails any
job branch that changes it. A job that needs a change to it says so in its PR, for you to make.

Go through the keys in this order:

1. **`name`**: your repo as `owner/name`, shown on the dashboard. You can leave it empty.
2. **`concurrency`**: how many jobs run at once. Start with one. Parallel jobs branch from a base
   that may be stale and meet at merge time ([ADR 5](../docs/adr/0005-one-job-at-a-time.md)).
3. **`auto_merge.enabled`**: leave it off until you trust the factory on this repo. With it on,
   `job merge` merges an approved PR with green checks that touches neither path list
   ([ADR 6](../docs/adr/0006-auto-merge-is-opt-in.md)). Your repo needs CI checks on PRs for that.
4. **`max_rounds`**: build rounds per job before it comes to you.
5. **`max_fix_passes`**: how many fix passes a gate failure gets within one round before the
   job comes to you.
6. **`conflicts.small_lines`** and **`conflicts.model`**: the largest merge conflict (in lines) one
   resolver agent may fix, and the model that resolver runs on. The `conflicts` block is optional.
7. **`base_branch`**: the branch PRs target and jobs branch from. Use the repo's default branch:
   `gh repo view --json defaultBranchRef --jq .defaultBranchRef.name`.
8. **`frontend`**: `true` only when the project renders pages people use. It adds the UX and UI
   reviewers and gives agents ports. It also needs `agent-browser` on PATH
   (`npm install -g agent-browser`, then `agent-browser install`), and `preflight` fails without it.
9. **`labels`**: the four label names. The queue label is the trust boundary: only issues with it
   run, so only people you trust should be able to add it. Each label must exist on GitHub, or
   `preflight` fails. Create them from the config:

   ```sh
   have="$(gh label list --limit 500 --json name --jq '.[].name')"
   python3 -c 'import json; print("\n".join(json.load(open("factory/config.json"))["labels"].values()))' |
     while read -r label; do grep -qxF -- "$label" <<<"$have" || gh label create "$label"; done
   ```

10. **`branch_types`**: the Conventional Commits types a job branch may have. Intake picks one per
    issue, and `job` refuses any other.
11. **`models`, `pr_tour`, `recheck`, `routing`, `surface_reviewers`**: the model for each agent, as a model
    alias the Agent tool accepts. `models` also holds `plan-epic` and `add-step`, the planning
    skills that run in your own session. `pr_tour.model` is the model for the reading tour, and
    `pr_tour.when_files_over` is how many files a PR needs before it gets one. `recheck.enabled`
    turns the recheck agent on, and the template ships it off. `recheck.model` is the model it runs on.
    A missing `recheck` block means off. With `recheck.enabled` true, `preflight` fails when
    `recheck.model` is not a model name or `.claude/agents/recheck.md` doesn't exist. `routing` has one entry
    per risk level intake can give, and `surface_reviewers` one per surface. Each reviewer named in
    them must have a `.claude/agents/reviewer-<name>.md`. Read the next section before you change a model.
    `routing` may also list the `mutant` reviewer under a risk. [The mutant reviewer](#the-mutant-reviewer)
    below explains how.
12. **`protected_paths`**: files no job may change. Keep `factory/checks.sh` and
    `factory/config.json` on it. Add your CI, git hooks and secret-scan rules. Don't add code or
    tests the factory is meant to change: a job that must touch one can only stop. The template
    lists `.github/*` here. The gate fails a job that modifies or deletes a CI file, but it lets a
    new file under a protected path through, so `.github/*` is on `escalate_paths` too (item 13).
13. **`escalate_paths`**: files a job may change, but whose PR always goes to you and never merges
    by itself: the agent and skill prompts, `factory/project.md`, `CLAUDE.md`, and any doc you want
    to approve line by line. `job merge` refuses to run while this list is empty. This list is the
    only place that says which files escalate: for files, the approver reads it and nothing else.
    The template also lists `AGENTS.md` and `.github/*`. With `.github/*` here, the approver hands a
    new workflow file to you itself, instead of approving it and being refused at
    `job advance approved`. `preflight` prints a warning, never a failure, while this list has no
    `.github/*` entry or the key is missing. The approver doesn't escalate public prose by itself,
    so put any prose you want to approve in each PR on this list.
14. **`ports`**: only used with `frontend` on. A job's builder gets `base + step * job number`,
    and its UX and UI reviewers the next two ports. Move `base` if that range is busy on your
    machine.
15. **`prices_usd_per_mtok`**: the price per million tokens of each model id the agents run on,
    used for each job's cost. Every model id that shows up in a job needs a row, or
    `factory/bin/job` stops with `no price for model` when it updates the job. Check the prices against Anthropic's published
    pricing when you install.
16. **`prices_checked`**: the date you last checked those prices, as `YYYY-MM-DD`. Nothing reads it:
    it tells you when to check again.
17. **`brain`**: optional, off while `path` is `null`. Apart from `preflight` fast-forwarding a clean
    checkout, the factory never writes to the brain.
    - `path` is where your private second brain is cloned. It must start with `~/`, because this
      file is public and an absolute path fails `preflight`. `preflight` checks it, fetches it and
      fast-forwards a clean checkout that is behind. `doctor` prints its state, `job create` pins
      its commit, and the leak check scans only the files `rules`, `index`, `context` and
      `leak_extra` match.
    - `rules` is a list of globs for the owner's rules, and `index` is the file that lists the
      notes. `job create` records the files they match in the job's `job.json`. The spec-writer
      reads them. The builder, the prose-writer, the code, spec, adversarial and mutant reviewers and the approver get
      the rules the spec says apply through `digest.md`. Intake, recheck, the conflict-resolver and the security,
      UI and UX reviewers never read that file.
    - `context` is a list of globs. The spec-writer may pick notes from them with `job brain-add`. `digest.md` gives
      each of the seven agents that read it only the passages the spec-writer marked for its role. Every picked
      passage is also in `spec.md` under Brain context, so any agent that reads `spec.md` whole can see them
      all: the seven, the conflict-resolver and the security, UI and UX reviewers. See the
      [threat model](../docs/threat-model.md).
    - `leak_extra` is an optional list of globs for private folders the jobs don't read, such as
      `intents/` and `inbox/`. Only the leak check scans the files they match. `preflight` checks
      each glob like a `rules` glob, except that one matching nothing only warns. Without the key,
      the check scans no extra files.
    - `max_context` is how many notes `job brain-add` allows per job.
    - `leak_words` is how many words in a row, copied from the brain, the leak check treats as a
      leak. The check runs in `gate`, in `job` before it opens a PR, posts a PR body or posts a comment, in
      `factory/bin/leak-push` before a push, and in `preflight`, which prints how many files it scanned and groups its warnings to one line per
      file. `preflight --leaks` lists every line.
    - The pre-push hook that runs `leak-push` is the owner's to add. `preflight` warns while it is
      missing. `git push --no-verify` and a clone with no `core.hooksPath` skip it. See
      [INSTALL.md](../INSTALL.md) for how to add it.
    - `leak_allow` lists phrases the leak check lets through. Only the owner edits it.
18. **`dashboard`**: how the dashboard and `/factory run` treat finished jobs.
    - `pr_state_cache_seconds` is how often the dashboard asks `gh` for PR status.
    - `eur_per_usd` is the euros per US dollar that the dashboard uses to show costs in euro, with a
      toggle back to dollars. Leave it out, or set something that isn't a number above 0, and the
      dashboard shows dollars with no toggle. Costs in `job.json` and the reports stay in dollars.
    - `archive_after_days` is how many days after a job is merged or rejected `/factory run`
      archives it with `job archive --auto`. A missing key or `0` turns auto-archive off, so an
      existing install sees no change until you set it. A job you unarchive is kept on the board.
      `preflight` fails on a value that isn't a whole number from 0 up, and `job archive --auto`
      refuses one and changes no job. `templates/config.json` has the shipped value.

Check the file is valid JSON with `python3 -m json.tool factory/config.json`, then run `doctor`.

### The mutant reviewer

The mutant reviewer plants small bugs in the code a job changed and fails the round when the tests
still pass. It runs only when `mutant` is listed under a risk in `routing`, and only in a job with
tests.

- **`test_paths`** says which files are tests. A job has tests when a file in its spec's files or
  its branch diff matches one of the patterns. The matcher is the one `protected_paths` uses, and
  `*` also matches `/`, so one `*` can span folders. A missing or empty list means no job has
  tests, so the reviewer never runs. Some example patterns:
  - `testing/*` for a single tests folder.
  - `src/*_test.go` for tests beside the code. It also matches `src/api/handler_test.go`, because
    `*` crosses `/`.
  - `packages/*/tests/*` for a tests folder in every package.
  - `*.spec.ts` for a suffix convention.

  `templates/config.json` already lists patterns for common layouts, so start there and don't copy
  them into other files. A pattern that is too loose only costs an extra review: the reviewer runs
  in a job that has no real tests and finds nothing to plant against.
- **`mutant.max_mutants`** is the most new mutants the reviewer plants in one round, and also the
  most items the builder flips in one round. It is a limit, not a number to reach, and without a valid
  value the builder flips nothing. The reviewer's spot check counts against its own limit. Survivors the reviewer
  plants again and claims it judges don't count against it. The default is in
  `templates/config.json`.
- **Routing.** To run the reviewer at a risk, add a `"mutant": "<model>"` entry under that risk in
  `routing`, beside the other reviewers, with `<model>` set to a model alias. To skip it at a risk,
  leave it out. A risk can't route `mutant` as its only reviewer.
- **Preflight.** When `mutant` is routed under any risk, `preflight` fails if `test_paths` is
  missing, empty or has an entry that isn't a string, if `mutant.max_mutants` isn't a positive
  whole number, or if a risk routes `mutant` alone. Each failure names the key and ends with
  `(see templates/config.json)`. With `mutant` not routed, none of these is checked.

## Models in frontmatter

Claude Code reads the `model:` line in an agent's or a skill's YAML frontmatter when it loads the
file, at the start of a session or when the skill is called. It never reads `config.json`, so a
frontmatter model and the config can disagree without any error. Keep them the same:

- **The factory's agents** (`.claude/agents/*.md`) have no `model:` line. The factory skill passes
  the model from `config.json` on every spawn, so the config is the one place their models are
  set. Don't add a `model:` line to them. If one is ever there, it must be the same as the
  config's value for that agent; `tests/test_config_literals.py` checks that in this repo.
- **The planning skills** (`plan-epic` and `add-step`) run in your own session. The factory
  doesn't spawn them, so Claude Code takes their model from the `model:` line in their
  `SKILL.md`. Their values in `config.json` are `models.plan-epic` and `models.add-step`, and
  `factory/bin/preflight` fails when a skill's frontmatter differs from its key.
- To run an agent on another model, change `config.json`, never the agent's frontmatter.
- To run a planning skill on another model, change its key in `config.json` **and** the `model:`
  line in its `SKILL.md` to the same value. That frontmatter is part of the core, so `update` then
  refuses to run over the edited file: before an update, set the line back to the release's
  value, run `update`, and edit it again.
