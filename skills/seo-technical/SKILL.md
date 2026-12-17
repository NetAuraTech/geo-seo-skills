---
name: seo-technical
description: Technical SEO audit of a site or URL — robots.txt per-bot status, indexation (meta robots, X-Robots-Tag, canonicals), redirect chains and loops, SSR/SPA detection, Core Web Vitals, sitemap validity and freshness — ending in a prioritized findings report. Use when asked to audit crawlability, indexation, or the technical health of a site.
---

# /seo-technical <url>

Full procedure: read and follow [WORKFLOW.md](WORKFLOW.md).

- Check definitions, redirect heuristics, indexation rules:
  [references/technical-checks.md](references/technical-checks.md)
- Report output: `templates/report/report.md` via `scripts/render_report.py`

Honesty contract: every CWV number carries its source (CrUX field data or
Lighthouse lab data, with dates); unverified metrics are never estimated;
the overall score is omitted when a required check is unverified.