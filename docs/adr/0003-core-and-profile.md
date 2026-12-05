# 3. One core, one profile per project

Status: accepted, 2026-12-05

The shared files (the core) are identical in every target project; everything project-specific
(what the project is for, its security hot spots, what must escalate, its checks and settings) lives
in the profile: `factory/project.md`, `factory/config.json` and `factory/checks.sh`. Before this,
the project lines were edited into the agents themselves, so every export forked them. `update`
refuses a core file edited in place: the change belongs in the profile, or upstream here.
