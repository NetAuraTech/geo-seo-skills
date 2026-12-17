---
name: geo-optimizer
<<<<<<< HEAD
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
=======
description: Audit a page for AI-search citability (heuristic per-passage scores, vetoes, per-pillar report), or optimize it: rewrite patterns in priority order under an anti-fabrication gate (real sourced stats/quotes only; refusal on fabricated input). Strategy/measure planned. Use when asked if a page is citable by AI engines, or to improve content.
---

# /geo-optimizer <url|text>

Audit mode: [WORKFLOW.md](WORKFLOW.md) — checklist:
[references/audit-checklist.md](references/audit-checklist.md).

Optimize mode: [WORKFLOW-optimize.md](WORKFLOW-optimize.md) — patterns &
gate: [references/rewrite-patterns.md](references/rewrite-patterns.md).

Shared: bots `skills/ai-crawlers/references/crawlers.md`; report via
`scripts/render_report.py`.

Scope: **audit + optimize** (strategy/measure planned — do not imply).
Scores are labeled heuristics; optimize ships only verified evidence;
training opt-outs are policy findings, never vetoes.
>>>>>>> origin/t018-geo-optimize-mode
