---
name: geo-optimizer
description: GEO skill, four modes — audit (citability, vetoes), optimize (anti-fabrication-gated rewrites), strategy (30/60/90 playbook per engine), measure (baselines). Use when asked if a page is citable by AI search, to improve it for AI engines, plan moves, or baseline visibility.
---

# /geo-optimizer <url|measure|strategy>

Follow the mode's workflow:

- Audit: [workflow](WORKFLOW.md) · [checklist](references/audit-checklist.md)
- Optimize: [workflow-optimize](WORKFLOW-optimize.md) · [patterns](references/rewrite-patterns.md)
- Strategy: [workflow-strategy](WORKFLOW-strategy.md)
- Measure: [workflow-measure](WORKFLOW-measure.md) · [protocol](references/measure-protocol.md)
- Bots: `skills/ai-crawlers/references/crawlers.md` · report: `scripts/render_report.py`

Scores are labeled heuristics; optimize ships only verified evidence;
opt-outs are policy findings, not vetoes; failed runs are missing
coverage, not zeros.

First run: read [../_bootstrap.md](../_bootstrap.md).
