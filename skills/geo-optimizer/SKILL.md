---
name: geo-optimizer
description: GEO skill in four modes — audit (per-passage citability, vetoes, claim→bot), optimize (rewrite patterns under an anti-fabrication gate), strategy (30/60/90 playbook per engine), measure (buyer-question baselines on live surfaces, run logs, yes/no/unknown outcomes). Use when asked whether a page is citable by AI search, to improve it for AI engines, to plan GEO moves per engine, or to baseline AI visibility.
---

# /geo-optimizer <url|measure|strategy>

Procedures — follow the mode's workflow:

- Audit: [WORKFLOW.md](WORKFLOW.md) · [references/audit-checklist.md](references/audit-checklist.md)
- Optimize: [WORKFLOW-optimize.md](WORKFLOW-optimize.md) · [references/rewrite-patterns.md](references/rewrite-patterns.md)
- Strategy: [WORKFLOW-strategy.md](WORKFLOW-strategy.md)
- Measure: [WORKFLOW-measure.md](WORKFLOW-measure.md) · [references/measure-protocol.md](references/measure-protocol.md)
- Bots: `skills/ai-crawlers/references/crawlers.md` · report: `scripts/render_report.py`

Scores are labeled heuristics; optimize ships only verified evidence;
training opt-outs are policy findings, never vetoes; failed measure runs
are missing coverage, never zeros.
