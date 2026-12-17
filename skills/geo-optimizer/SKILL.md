---
name: geo-optimizer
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