# Project profile

The agents read this file next to `AGENTS.md`. Put the project's own rules here, not in core files.

## Project

What the project is, in a few lines.

## Reject rules

What intake must reject: requests that break the project's rules.

## Security

The project's hot spots: where it is most exposed, for the security reviewer to check.

## UX

Who uses the project and what the UX reviewer should check.

## UI

The project's design tokens and rendered output, for the UI reviewer.

## Approver escalations

The approver escalates files that match `escalate_paths` in `factory/config.json`. This section
holds the project's judgment calls: the kinds of change the approver must also escalate to a human,
beyond the core's list. A file or folder goes in `escalate_paths`, not here.
