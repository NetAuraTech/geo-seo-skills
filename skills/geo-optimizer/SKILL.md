---
name: geo-optimizer
description: GEO skill, four modes — audit (per-passage citability, vetoes), optimize (rewrites under an anti-fabrication gate), strategy (30/60/90 playbook per engine), measure (baselines, yes/no/unknown). Use when asked if a page is citable by AI search, to improve it for AI engines, plan moves, or baseline visibility.
---

# /geo-optimizer <url|measure|strategy>

Follow the mode's workflow:

- Audit: [WORKFLOW.md](WORKFLOW.md) · [checklist](references/audit-checklist.md)
- Optimize: [WORKFLOW-optimize.md](WORKFLOW-optimize.md) · [patterns](references/rewrite-patterns.md)
- Strategy: [WORKFLOW-strategy.md](WORKFLOW-strategy.md)
- Measure: [WORKFLOW-measure.md](WORKFLOW-measure.md) · [protocol](references/measure-protocol.md)
- Bots: `skills/ai-crawlers/references/crawlers.md` · report: `scripts/render_report.py`

Scores are labeled heuristics; optimize ships only verified evidence;
opt-outs are policy findings, never vetoes; failed runs are missing
coverage, never zeros.