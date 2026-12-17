---
name: geo-optimizer
description: Audit one page for AI-search citability: per-passage heuristic scores (labeled), veto checks (unintended search-crawler block, contradictions, missing author, YMYL gaps), and a report with a per-pillar breakdown. Audit mode only — optimize, strategy, and measure arrive in later tickets. Use when asked whether a page can be cited by AI search engines or what blocks it.
---

# /geo-optimizer <url>

Full procedure: read and follow [WORKFLOW.md](WORKFLOW.md).

- Checklist (pillars, vetoes, claim→bot): [references/audit-checklist.md](references/audit-checklist.md)
- Bot truth: `skills/ai-crawlers/references/crawlers.md`
- Report: `templates/report/report.md` via `scripts/render_report.py`

Scope: **audit only** (optimize/strategy/measure come later — do not
imply them). Scores are labeled heuristics; the overall score is OMITTED
when required checks are unverified; training opt-outs are policy
findings, never vetoes.