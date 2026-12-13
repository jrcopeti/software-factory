# Profile templates

These three files are the starting point for a project's **profile**: the part of the factory
that describes your project. The core (agents, skills, scripts) is the same in every project and
`update` replaces it. The profile is yours, and `update` never touches it.

| Template | Installed as | Who reads it |
|---|---|---|
| `project.md` | `factory/project.md` | every agent, next to `AGENTS.md` |
| `config.json` | `factory/config.json` | the factory skill, the scripts in `factory/bin/` and the agents |
| `checks.sh` | `factory/checks.sh` | the gate, on every build round |

`install` copies each one into the target only when the target doesn't have it yet. This README
stays here: it is not copied. Read it from the release you installed. It is written for you or
for the agent that installs the factory for you ([INSTALL.md](../INSTALL.md) walks an agent
through the whole install).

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
- **Approver escalations.** What the approver must always hand to you, on top of its own list
  (money, auth, CI, public prose, migrations, new dependencies, `escalate_paths`).

Don't put settings here. A model, a label, a path or a limit goes in `config.json`, and the
profile names the key if it needs to.

## factory/checks.sh

The project's tests, lint and build, as one script. The gate runs your **main checkout's** copy
inside each job's worktree, so a branch can't change the checks it is judged by. The builder runs
it too, before it says it is done.

- Exit 0 only when the branch is good enough to review. Exit non-zero on any failure.
- Keep `set -euo pipefail`. Make it non-interactive and deterministic: no watch modes, no prompts.
- Never rewrite files: no `--fix`, no formatter in write mode. Check mode only.
- Keep it fast. It runs at least once per round, and a job can have `max_rounds` rounds.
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
| `conflicts.small_lines` | `20` | Optional `conflicts` block: largest conflict (in lines) `job sync-base` hands to a resolver agent |
| `conflicts.model` | `sonnet` | Model for that resolver |
| `base_branch` | `main` | The branch PRs target |
| `prose_paths` | empty | Globs, relative to the repo root, of public prose files such as the README; the builder never edits them, and the prose-writer writes the ones its Docs brief names before the gate; a missing key means an empty list |
| `frontend` | `false` | Adds the UX and UI reviewers and gives agents ports to open pages |
| `labels` | `factory`, `factory:needs-info`, `factory:needs-human`, `factory:approved` | The `queue`, `needs_info`, `needs_human` and `approved` labels |
| `branch_types` | `feat`, `fix`, `docs`, `chore`, `refactor`, `test`, `ci` | Types allowed in branch names |
| `models` | `intake`, `spec-writer`, `approver`, `plan-epic` and `add-step`: `opus`; `builder` and `prose-writer`: `sonnet` | Model per agent, and for the two planning skills |
| `pr_tour.when_files_over` | `5` | A PR for the owner with more files than this gets a pr-tour |
| `pr_tour.model` | `sonnet` | Model for the pr-tour |
| `dashboard.pr_state_cache_seconds` | `60` | How long the dashboard caches a PR's merge state, from 30 to 300 seconds |
| `pr_body.enabled` | `false` | When `true`, the PR body is rewritten with the pr skill before the owner sees the PR |
| `pr_body.model` | `sonnet` | Model for the agent that writes the PR body |
| `routing` | `code`, `spec` and `adversarial` reviewers on `sonnet` for low, medium and high risk | Reviewers and models per risk |
| `surface_reviewers` | `ui`: `ux` and `ui`; `security`: `security`; all `sonnet` | Extra reviewers for the surfaces a PR touches |
| `protected_paths` | `factory/checks.sh`, `factory/config.json` | Paths no job may change, or the gate fails |
| `escalate_paths` | `.claude/*`, `factory/project.md`, `CLAUDE.md`, `factory/bin/*`, `docs/adr/*`, `GLOSSARY.md`, `README.md`, `docs/threat-model.md` | A PR that touches one goes to you |
| `ports.base`, `ports.step` | `5100`, `10` | Port for a job's builder is `base + step * job number` |
| `prices_usd_per_mtok` | a price per model | Per million tokens, used for job costs |
| `prices_checked` | `2026-12-05` | When the prices above were last checked against Anthropic's published pricing |
| `brain` | `path` `null`; `rules`: `taste.md`, `guidelines/*.md`; `index`: `index.md`; `context`: `notes/*.md`, `sources/*.md`, `decisions/*.md`, `projects/*.md`; `leak_extra`: `intents/*.md`, `inbox/*`; `max_context`: `5`; `leak_words`: `12`; `leak_allow`: `[]` | Optional, off while `path` is `null`: a `~/` path to your private brain, which `preflight` checks, fetches and fast-forwards (read-only otherwise). The leak check scans only the files `rules`, `index`, `context` and `leak_extra` match |

## factory/config.json

Every setting the factory has. Skills, agents and docs name these keys and read the values from
this file, so this is the one place to change one. The [Configuration](#configuration) table lists every key and its default.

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
5. **`conflicts.small_lines`** and **`conflicts.model`**: the largest merge conflict (in lines) one
   resolver agent may fix, and the model that resolver runs on. The `conflicts` block is optional.
6. **`base_branch`**: the branch PRs target and jobs branch from. Use the repo's default branch:
   `gh repo view --json defaultBranchRef --jq .defaultBranchRef.name`.
7. **`frontend`**: `true` only when the project renders pages people use. It adds the UX and UI
   reviewers and gives agents ports. It also needs `agent-browser` on PATH
   (`npm install -g agent-browser`, then `agent-browser install`), and `preflight` fails without it.
8. **`labels`**: the four label names. The queue label is the trust boundary: only issues with it
   run, so only people you trust should be able to add it. Each label must exist on GitHub, or
   `preflight` fails. Create them from the config:

   ```sh
   have="$(gh label list --limit 500 --json name --jq '.[].name')"
   python3 -c 'import json; print("\n".join(json.load(open("factory/config.json"))["labels"].values()))' |
     while read -r label; do grep -qxF -- "$label" <<<"$have" || gh label create "$label"; done
   ```

9. **`branch_types`**: the Conventional Commits types a job branch may have. Intake picks one per
   issue, and `job` refuses any other.
10. **`models`, `pr_tour`, `routing`, `surface_reviewers`**: the model for each agent, as a model
    alias the Agent tool accepts. `models` also holds `plan-epic` and `add-step`, the planning
    skills that run in your own session. `pr_tour.model` is the model for the reading tour, and
    `pr_tour.when_files_over` is how many files a PR needs before it gets one. `routing` has one entry
    per risk level intake can give, and `surface_reviewers` one per surface. Each reviewer named in
    them must have a `.claude/agents/reviewer-<name>.md`. Read the next section before you change a model.
11. **`protected_paths`**: files no job may change. Keep `factory/checks.sh` and
    `factory/config.json` on it. Add your CI, git hooks and secret-scan rules. Don't add code or
    tests the factory is meant to change: a job that must touch one can only stop.
12. **`escalate_paths`**: files a job may change, but whose PR always goes to you and never merges
    by itself: the agent and skill prompts, `factory/project.md`, `CLAUDE.md`, and any doc you want
    to approve line by line. `job merge` refuses to run while this list is empty.
13. **`ports`**: only used with `frontend` on. A job's builder gets `base + step * job number`,
    and its UX and UI reviewers the next two ports. Move `base` if that range is busy on your
    machine.
14. **`prices_usd_per_mtok`**: the price per million tokens of each model id the agents run on,
    used for each job's cost. Every model id that shows up in a job needs a row, or
    `factory/bin/job` stops with `no price for model` when it updates the job. Check the prices against Anthropic's published
    pricing when you install.
15. **`prices_checked`**: the date you last checked those prices, as `YYYY-MM-DD`. Nothing reads it:
    it tells you when to check again.
16. **`brain`**: optional, off while `path` is `null`. Apart from `preflight` fast-forwarding a clean
    checkout, the factory never writes to the brain.
    - `path` is where your private second brain is cloned. It must start with `~/`, because this
      file is public and an absolute path fails `preflight`. `preflight` checks it, fetches it and
      fast-forwards a clean checkout that is behind. `doctor` prints its state, `job create` pins
      its commit, and the leak check scans only the files `rules`, `index`, `context` and
      `leak_extra` match.
    - `rules` is a list of globs for the owner's rules, and `index` is the file that lists the
      notes. `job create` records the files they match in the job's `job.json`. The spec-writer
      reads them, and the builder and reviewer-code read the rules the spec says apply.
    - `context` is a list of globs. The spec-writer may pick notes from them with `job brain-add`.
    - `leak_extra` is an optional list of globs for private folders the jobs don't read, such as
      `intents/` and `inbox/`. Only the leak check scans the files they match. `preflight` checks
      each glob like a `rules` glob, except that one matching nothing only warns. Without the key,
      the check scans no extra files.
    - `max_context` is how many notes `job brain-add` allows per job.
    - `leak_words` is how many words in a row, copied from the brain, the leak check treats as a
      leak. The check runs in `gate`, in `job` before every comment and in `preflight`, which prints how many files it scanned and groups its warnings to one line per
      file. `preflight --leaks` lists every line.
    - `leak_allow` lists phrases the leak check lets through. Only the owner edits it.

Check the file is valid JSON with `python3 -m json.tool factory/config.json`, then run `doctor`.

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
