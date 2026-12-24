DECISION: ACCEPT
RISK: medium
SURFACES: ui
RESCOPED: no
TYPE: docs

## Summary
- Accepted step 5 of the public-prose epic as written: rewrite the root README into the sixteen sections the plan's Decisions list.
- What it depends on has merged: `docs/agents.md`, `docs/dashboard.md`, `templates/README.md#configuration`, `docs/assets/workflow.png` and the link test are all in place.
- Rated medium risk: it rewrites the whole public front page, adds a new shape test and moves the preflight detail into `docs/agents.md`.
- Surface `ui` because readers see the rendered README. The UX reviewer checks that the install and run steps work as written and that every link resolves.

## Scope
Build:
- **Top, no heading:** the logo, the CI badge, a one-line pitch and the hero image `docs/assets/dashboard.png`.
- **The `##` headings,** with exactly these texts, in this order: Why use it, Contents, What it is, Getting started, How to use it, How a change gets through, Stages, Follow one issue, Commands, Configuration, The dashboard, What it costs, The brain, Guardrails, Troubleshooting, More. `## Quick start` and `## Using it` go.
- **Why use it:** four or five benefit bullets: one PR per issue, reviewers that try to break the change, a gate only the checks can pass, a cost per job, and nothing merged without the owner by default. It also gives this repo's merged-PR count. The builder reads the count with `gh pr list --state merged --limit 5000 --json number --jq length` and records it with `job brief-add`.
- **Contents:** a list of links to every other `##` heading.
- **What it is:** two short paragraphs.
- **Getting started:** the requirements, the install prompt, the profile, `/factory run` and `factory/bin/dashboard`.
- **How to use it:** keeps the five numbered steps, each at most four lines. The preflight fast-forward detail in today's step 4 moves to the preflight line of `docs/agents.md`. Nothing from it is lost.
- **How a change gets through:** keeps the `workflow.png` diagram, plus two or three lines on how planning feeds the queue.
- **Stages:** one paragraph of at most four lines for each stage: intake, spec, build, prose, gate, review, approve, PR extras, merge and sync-base. Each paragraph names the agent and what it hands on, and links to that stage's section in `docs/agents.md`.
- **Follow one issue:** one real merged job of this repo, from label to merge. It names what each stage wrote, the rounds and the cost, all read from that job's folder.
- **Commands:** a table of the commands the owner runs (`/factory run`, `/factory run <n>`, `/factory <anything>`, plan-epic, add-step, `sync-issues.py`, `factory/bin/dashboard`, `factory/bin/preflight`, `job archive`, and `install.sh … doctor` and `update`). Then one line that links to `docs/agents.md` for the commands the factory runs itself.
- **Configuration:** one paragraph with no key table. In plain words, it names how many jobs run at once, who merges, which reviewers run on which model and which paths a job may never touch. It links to `templates/README.md#configuration`. It names no config value, so `tests/test_config_literals.py` keeps passing.
- **The dashboard:** one paragraph and a link to `docs/dashboard.md`, with four comments of the form `<!-- screenshot: docs/assets/screens/<name>.png: <what it shows> -->`, one each for `board`, `drawer`, `needs-human` and `run`. Step 6 swaps them for the images.
- **What it costs:** the lowest, middle and highest job cost in `factory/jobs/`, recorded by the builder with `job brief-add`, and where the dashboard shows cost.
- **The brain:** one paragraph.
- **Guardrails:** keeps its four bullets.
- **Troubleshooting:** a needs-human card, a job stuck in one stage and a preflight FAIL, each with the command to run.
- **More:** keeps its links and adds the two guides.
- **Shape test:** a new `tests/test_repo_readme.py` fails in each of these cases:
  - the `##` headings are not exactly the sixteen above, in that order;
  - a paragraph outside a table or code block is longer than six source lines;
  - a line is over 100 characters and is not a table row, is not inside a code block, and holds no link or image;
  - Contents misses a link to another `##` heading.
  Each failure has a test case that proves it.
- **Changelog:** one Unreleased line in `CHANGELOG.md`. Fix `INSTALL.md` too if it links to a README heading that was renamed.

Left out: the real screenshots, the demo jobs and the capture script (step 6). Also left out, by the plan's choice: a comparison with other tools and a FAQ.

## Why
Every step this one depends on has merged. `docs/agents.md`, `docs/dashboard.md`, `docs/assets/workflow.png` and `tests/test_repo_links.py` exist, and today's `README.md` still has `## Quick start`, `## Using it` and a long preflight paragraph in step 4, which this step replaces. It is one docs PR: the README, one new test, one line moved into `docs/agents.md` and a changelog line. Nothing here touches merging, the trust boundary or `concurrency`. `README.md` is in `escalate_paths`, so the owner reads the result before it merges.
