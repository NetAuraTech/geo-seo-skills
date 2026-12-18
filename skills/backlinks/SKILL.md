---
name: backlinks
description: Analyze a site's internal link graph — crawl the sitemap on-domain, detect orphan pages (no incoming internal links), calculate click-depth from the homepage, and analyze anchor-text diversity and exact-match ratio. Use when asked to audit internal linking, find orphan pages, or check site depth. External backlink analysis requires the DataForSEO extension with a user key.
---

# /backlinks <url>

Full procedure: read and follow [WORKFLOW.md](WORKFLOW.md).

- Definitions and heuristics: [references/link-graph.md](references/link-graph.md)
- Report output: `templates/report/report.md` via `scripts/render_report.py`

Honesty contract: the graph is measured from the crawl; thresholds that
turn measurements into findings are labeled heuristics.
External backlink data is never scraped without a user key — without the
DataForSEO extension configured, the external section refuses:
"requires DataForSEO extension".

First run: follow [../_bootstrap.md](../_bootstrap.md).
