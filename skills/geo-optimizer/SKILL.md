---
name: geo-optimizer
description: GEO skill — audit (per-passage citability, vetoes, claim→bot), measure (buyer-question baselines on live surfaces, run logs, yes/no/unknown outcomes), strategy (30/60/90 playbook per engine). Use when asked whether a page is citable by AI search, to baseline AI visibility, or to plan GEO moves per engine.
---

# /geo-optimizer <url|measure|strategy>

Procedures — follow the mode's workflow:

- Audit: [WORKFLOW.md](WORKFLOW.md) · [references/audit-checklist.md](references/audit-checklist.md)
- Measure: [WORKFLOW-measure.md](WORKFLOW-measure.md) · [references/measure-protocol.md](references/measure-protocol.md)
- Strategy: [WORKFLOW-strategy.md](WORKFLOW-strategy.md)
- Bots: `skills/ai-crawlers/references/crawlers.md` · report: `scripts/render_report.py`

Audit/measure/strategy implemented; optimize arrives with #18 — do not
imply it. Scores are labeled heuristics; failed runs are missing
coverage, never zeros.