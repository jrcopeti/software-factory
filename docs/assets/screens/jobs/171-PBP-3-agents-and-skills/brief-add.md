# Brief additions

### docs/agents.md
- round 1: job merge first merges the base into the branch the same way job sync-base does (factory/lib/commands.py calls sync_with_base), so it too can exit 3 with a SMALL-CONFLICT line that sends the conflict-resolver in, as the factory skill's pipeline block says; the job usage text for job merge doesn't mention it.
- round 1: job summary is run by the owner and also by the orchestrator at the end of a run, when nothing is queued or running (step 5 of the run in .claude/skills/factory/SKILL.md).
- round 1: tests/test_repo_agents_doc.py counts a name only as the whole text of one code span (a job subcommand as a span starting with 'job <subcommand>' then a space or the span's end), so write each agent path, skill name and job-folder entry as its own code span, exactly as the sources write it.
