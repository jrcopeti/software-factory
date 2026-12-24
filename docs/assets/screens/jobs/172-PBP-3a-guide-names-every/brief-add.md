# Brief additions

### docs/agents.md
- round 1: tests/test_repo_agents_doc.py now fails with {'model keys': ['models.add-step', 'models.plan-epic']} until the plan-epic and add-step rows of the Skills table hold those exact code spans.
- round 1: The test matches whole code spans only: write `models.plan-epic` and `models.add-step` as separate spans, not inside a longer span.
- round 1: model_keys() reads eleven keys today: the seven under models plus conflicts.model, pr_tour.model, pr_body.model and recheck.model; the guide already names all but models.plan-epic and models.add-step.
