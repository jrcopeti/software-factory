# Install the software factory

You are a coding agent installing the software factory into the user's project. Work from the
root of that project, the **target**. The factory's source is a tagged release of
`jrcopeti/software-factory`. The installer clones it into a temporary directory and deletes the
clone afterwards, so don't clone or copy files by hand.

Every setting the factory has lives in the target's `factory/config.json`. When this guide needs a
value (a label, the base branch), read it from there. Never copy a value into another file.

Stop and tell the user whenever a check below fails. Don't work around it.

## 0. Check the project

All of these must hold before you change anything:

1. The target is a git repo with a GitHub `origin`: `git remote get-url origin`.
2. `gh auth status` succeeds, and the account can push to the repo and create labels.
3. `python3 --version` prints 3.10 or newer, and it is the first `python3` on PATH. The scripts
   use the standard library only.
4. The working tree is clean: `git status --porcelain` prints nothing. If it doesn't, ask the user
   to commit or stash first.
5. The target has no `factory/installed.json`. If it does, the factory is already installed: use
   `update` (see the end of this guide), not `install`.
6. The skills the agents read from outside the repo are installed: `pr-tour`, from
   <https://github.com/dmoka/skills>, in `~/.agents/skills/pr-tour/` or `~/.claude/skills/pr-tour/`. Planning also needs the grilling and
   domain-modeling skills from the `mattpocock-skills` plugin. A project with `prose_paths` set
   also needs the `humanizer` skill from <https://github.com/blader/humanizer>, in
   `~/.agents/skills/humanizer/` or `~/.claude/skills/humanizer/`. If any is missing, ask the user
   before you install it, since it goes into their home directory. A project with `frontend` true
   also needs `agent-browser` on PATH: `npm install -g agent-browser`, then `agent-browser install`
   for the browser. Ask before you install that too. Step 4 checks all of these with `preflight`.
7. `gitleaks` is on PATH. `job open-pr` scans the title and body of every PR with it, and refuses to
   open the PR when it can't run.

Pick the release: the newest `v*` tag, unless the user names one.

```sh
git ls-remote --tags --refs --sort=-v:refname https://github.com/jrcopeti/software-factory 'v*' |
  head -1 | sed 's#.*refs/tags/##'
```

`<tag>` below means that tag, and `<raw>` means
`https://raw.githubusercontent.com/jrcopeti/software-factory/<tag>`. Check that the tag has this
guide's profile guide: `curl -fsSIL <raw>/templates/README.md` must succeed. If it fails, the tag
is older than this guide, so stop and tell the user to pick a newer release.

Then make a branch off the fresh base branch for the install:

```sh
git checkout <default branch> && git pull && git checkout -b chore/install-software-factory
```

## 1. Install

Read `<raw>/install.sh` first: it is short, and piping a script into a shell runs whatever the URL
serves. Then run the installer as a dry run. It prints every file it would copy and writes nothing:

```sh
curl -fsSL <raw>/install.sh | bash -s -- install .
```

Read the output. An `exists and differs: <path>` line means the target already has a file the
factory would overwrite. Stop, show the user those lines and ask what to do. The installer
refuses to overwrite them anyway.

An `ignored: <path> (<file>:<line>: <rule>)` line means git would ignore a file the factory installs.
That file would never be committed, and the factory would fail in a fresh clone. The installer
refuses, with and without `--yes`, and changes nothing. Below those lines it prints the fix, which is
one or both of these:

- `!` lines to add at the end of the target's `.gitignore`. For example, a `lib/` rule hides
  `factory/lib/`, and the line `!/factory/lib/` brings it back.
- A rule to remove or change, when no `!` line is sure to help, or when the line would also bring back
  `factory/jobs/` or `__pycache__/`. A `factory/` rule is one.

The installer never edits ignore rules for this. Stop and show the user the lines. With their yes,
add the `!` lines or remove the rule it names, then run the dry run again. Git reports one rule per
file, so a second run can name another rule.

When the dry run is clean, install:

```sh
curl -fsSL <raw>/install.sh | bash -s -- install . --yes
```

This copies the core (the files in the release's `manifest.json`: agents, skills, scripts and the
dashboard). It copies the three profile files from `templates/` when they are missing, writes
`factory/installed.json` with the version and a hash of each core file, and adds `/factory/jobs/`
and `/.worktrees/` to `.gitignore`.

Don't edit the core files. `update` refuses to run over an edited core file. Everything
project-specific goes in the profile.

## 2. Adapt the profile

Fill in `factory/project.md`, `factory/checks.sh` and `factory/config.json`. What each file needs,
key by key, is in the release's `templates/README.md` (`<raw>/templates/README.md`). Read it and
follow it.

To learn the project, read its `AGENTS.md` or `CLAUDE.md`, its README, the package scripts,
`Makefile` or `pyproject.toml`, and `.github/workflows/`. Ask the user only what the code can't
tell you, most often:

- whether to turn on `frontend` (does the project render pages people use?);
- which files belong on `protected_paths` and which on `escalate_paths`;
- the project's reject rules and security hot spots, if its docs don't say.

Leave `concurrency` and `auto_merge.enabled` at the template's values unless the user asks.
`factory/config.json` becomes owner-only once it is committed, so get it right now.

Every target also needs `.githooks/private-values`, executable, because `job open-pr` and `job
pr-body` run it on each PR's title and body. Without the script no PR can be opened. Download it
from the release:

```sh
mkdir -p .githooks && curl -fsSL <raw>/.githooks/private-values -o .githooks/private-values &&
  chmod +x .githooks/private-values
```

The script checks text against the owner's list at `.git/info/private-values`. Without that list it
passes everything and says so.

### Optional: the brain

The brain is the user's private notes repo. This step is optional. Ask the user whether they have
one, and if they don't, skip it and leave `brain.path` as `null`.

If they do, it must be a git clone on the machine that runs the factory, on a branch with an
upstream so `preflight` can fast-forward it, and kept clean: no uncommitted changes to tracked
files. If it isn't cloned yet, clone it outside the target repo:

```sh
git clone <your brain's git URL> ~/<folder>
```

Then edit `brain` in `factory/config.json`:

- Set `brain.path` to the clone as a `~/` path. An absolute path fails `preflight`, because the
  config is public.
- Adjust `brain.rules`, `brain.index` and `brain.context` to the brain's layout. `preflight` fails
  when a `rules` glob matches nothing.
- Leave the other `brain` keys at the template's values unless the user asks.

With the brain on, seven agents read the applying rules and picked passages from `digest.md`: the builder, the
prose-writer, the code, spec, adversarial and mutant reviewers and the approver. All seven can run `Bash`. Intake,
recheck, the conflict-resolver and the security, UI and UX reviewers never read it. See the
[threat model](docs/threat-model.md).

Then add the hook that checks each push for brain text. First look at `git config core.hooksPath`,
the files in `.git/hooks` and `.githooks/pre-push`. When any of them is in use, stop and ask the
user: setting `core.hooksPath` makes git ignore everything in `.git/hooks` and replaces a value
such as `.husky`, and the `cat` below overwrites an existing `.githooks/pre-push`. In that case the
leak-push call goes into the hook they already have, as described below. When none is in use,
create an executable `.githooks/pre-push` whose content is `#!/bin/sh` and this one command, and
tell git to read the folder once per clone:

```sh
mkdir -p .githooks
cat > .githooks/pre-push <<'EOF'
#!/bin/sh
exec "$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/factory/bin/leak-push" "$@"
EOF
chmod +x .githooks/pre-push
git config core.hooksPath .githooks
```

Do not add the `exec` line to a hook the project already has. After commands that read stdin, such
as Git LFS, `leak-push` would get nothing and a leaking push would land with no warning. Before the
project's commands, `exec` would stop them from running. For an existing hook written in sh, paste
these six lines right after its first line. They check the push, stop it on a refusal and hand
git's input on to the project's own commands:

```sh
refs=$(cat)
leak_push="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/factory/bin/leak-push"
printf '%s\n' "$refs" | "$leak_push" "$@" || exit 1
exec <<EOF
$refs
EOF
```

A hook in another language needs the user to decide. For husky 9, `core.hooksPath` is `.husky/_`,
which holds generated files, so the same lines go in `.husky/pre-push`. `preflight` reads only the
folder git uses, so it keeps warning there although the check runs.

The hook runs the main checkout's copy of `leak-push`. Git reads a relative `core.hooksPath` from
the worktree that pushes, so the hook file must be committed and merged to the base branch. A job
worktree whose branch began before that has no hook file, and its pushes are not checked.
`preflight` looks only in the main checkout, so it gives no warning for those worktrees. It warns
until the hook is there. `git push --no-verify` and a clone with no `core.hooksPath` skip the check
too. The gate checks every job's branch again after the push.

The `brain` item in `templates/README.md` says what each key does. Step 4 confirms the setup:
`preflight` passes, and the brain line from `doctor` shows a commit, not `missing`.

## 3. Labels and the project's docs

Create every label named under `labels` in `factory/config.json`. Read the names from the file:

```sh
have="$(gh label list --limit 500 --json name --jq '.[].name')"
python3 -c 'import json; print("\n".join(json.load(open("factory/config.json"))["labels"].values()))' |
  while read -r label; do grep -qxF -- "$label" <<<"$have" || gh label create "$label"; done
```

Add this section to the target's `AGENTS.md`, or to `CLAUDE.md` if the project only has that one.
If it has neither, create `AGENTS.md`. Fill in the last line from the project.

```markdown
## Software factory

- GitHub issues with the queue label (`labels.queue` in `factory/config.json`) are built by the
  factory: `/factory run` in Claude Code. Plan work first with "plan an epic" (`plan-epic`) or
  "add a step" (`add-step`).
- `factory/config.json` holds every factory setting. Only the owner edits it; a job branch that
  changes it fails the gate. `factory/project.md` holds this project's rules for the agents, and
  `factory/checks.sh` its checks.
- The core files in `factory/installed.json` come from the installer. Don't edit them here;
  update them with the installer's `update`.
- `factory/bin/job` is the only writer of `factory/jobs/` (gitignored). Each job works in its own
  worktree at `.worktrees/<job-id>` (gitignored); exclude `.worktrees/` in any tool that doesn't
  read `.gitignore`.
- Setup for a fresh checkout (the builder runs it in each new worktree): <the commands>.
```

## 4. Verify

Each of these must pass. If one fails, fix the profile (never the core), or tell the user.

1. `bash factory/checks.sh` exits 0 on this branch. If it fails because the project itself fails
   its checks, tell the user: every job would fail the gate.
2. `python3 -m json.tool factory/config.json` succeeds.
3. `factory/bin/preflight` prints `preflight: ready`. Add `--planning` to check the planning
   skills as well.
4. `curl -fsSL <raw>/install.sh | bash -s -- doctor .` prints `doctor: ok`.
5. `factory/bin/job queue` runs without an error.
6. `git check-ignore factory/jobs/x .worktrees/x` prints both paths, and
   `git status --porcelain --untracked-files=all` lists every installed file, `factory/installed.json`
   included, as something to commit. Never ignore `.claude/` or `factory/`. The installer and
   `doctor` check for ignored files too.

## 5. Hand over

Commit the install on the branch with a one-line Conventional Commits message, such as
`chore: install the software factory <tag>`, and show the user the diff. Ask before you push and
before you open a pull request: jobs branch from `origin/<base_branch>`, so the factory only works
once the install is merged there. The user merges it.

Then tell the user, in a few lines:

- Start a new Claude Code session in the repo, so it loads the new agents and skills.
- Plan work with "plan an epic", or put the queue label on one or two small issues.
- Run `/factory run`. Each issue becomes one job and one pull request. Watch them with
  `factory/bin/dashboard`.
- The approver recommends a PR or escalates it. The user merges, unless they turn on
  `auto_merge.enabled` in `factory/config.json` later.

## Updating later

Start with a check, before any `update` command:

1. Get the newest tag with the `git ls-remote` line from step 0.
2. Read `version` from the target's `factory/installed.json`:

   ```sh
   python3 -c 'import json; print(json.load(open("factory/installed.json"))["version"])'
   ```

3. When `version` equals the newest tag, stop and tell the user the factory is already current.
4. When `version` is not a tag (a commit hash or `unknown`), tell the user it can't be compared with
   the tag, and go on.
5. Otherwise, and in the non-tag case, run `doctor` from the newest tag, with `<raw>` for that tag:

   ```sh
   curl -fsSL <raw>/install.sh | bash -s -- doctor .
   ```

   Show the user every `problem:` line. A `problem: core file edited or missing: ...` line means
   `update` will refuse. So does a `problem: git ignores ...` line: `update` refuses over ignored
   files the same way `install` does, with the same fix (see step 1). `doctor` prints that fix too.

   Add `--check-update` after the `.` to have `doctor` also look up the newest tag and print one
   line before its last: `update available: <installed> -> <latest>`, `up to date: <installed>`,
   `could not check for an update`, or a note that the two can't be compared. It never changes
   `doctor`'s exit status, and only a release that has the flag accepts it.

Then make a new branch and run the same commands as in step 1 with `update` in
place of `install`: a dry run, then `--yes`. `update` replaces the core files, removes core files the new release dropped (and the folders they leave empty),
keeps the profile, and refuses when a core file was edited or deleted. For the release that renames
`planning-epic` to `plan-epic`, delete `.claude/skills/planning-epic/` by hand. From the release after it,
`update` removes a dropped skill folder itself. If the user changed `models.plan-epic` or
`models.add-step`, that skill's `model:` line was edited to match: set it back to the release's
value before `update`, and set it to the config's value again after. Then run step 4 again and commit
`factory/installed.json` with the new files. A newer `templates/config.json` may add keys: compare
it with the target's `factory/config.json` and tell the user about any new key, since only they
edit that file. When `preflight` then fails with `add <keys> to models`, the release added models
for the planning skills (`plan-epic` and `add-step`): copy those keys from the release's
`templates/config.json`.
