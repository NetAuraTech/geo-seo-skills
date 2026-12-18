---
name: seo-technical
description: Technical SEO audit — robots.txt per-bot status, indexation, redirects, SSR/SPA, agent-readiness (raw HTML, interactive elements, ARIA, WebMCP), Core Web Vitals, sitemap — ending in a prioritized findings report. Use when asked to audit crawlability, indexation, technical health, or agent-readiness.
---

# /seo-technical <url>

Full procedure: read and follow [WORKFLOW.md](WORKFLOW.md).

- Check definitions, redirect heuristics, indexation rules:
  [references/technical-checks.md](references/technical-checks.md)
- Agent-readiness checks (agentic browsing):
  [references/agent-readiness.md](references/agent-readiness.md)
- Report output: `templates/report/report.md` via `scripts/render_report.py`

Honesty contract: every CWV number carries its source (CrUX field data or
Lighthouse lab data, with dates); unverified metrics are never estimated;
the overall score is omitted when a required check is unverified.

First run: follow [../_bootstrap.md](../_bootstrap.md).
