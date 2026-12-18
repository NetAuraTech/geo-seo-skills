---
name: keyword-research
description: Turn supplied keyword data (Search Console CSV export, keyword text list, or manual input) into intent classification (transactional, informational, navigational, commercial-investigation), topic clusters, and a prioritized list. Volume data comes only from a configured DataForSEO extension; otherwise priorities are qualitative heuristics, explicitly labeled. Use when asked to research, cluster, or prioritize keywords from user-provided data.
---

# /keyword-research <supplied-data>

Full procedure: read and follow [WORKFLOW.md](WORKFLOW.md).

- Intent signals and clustering: [references/intent-signals.md](references/intent-signals.md)
- Report output: `templates/report/report.md` via `scripts/render_report.py`

Supplied-data-first: this skill never scrapes volume APIs. Volumes are
"estimated" only via a configured DataForSEO extension with a user key;
else "not available"; priorities are labeled heuristics.

First run: follow [../_bootstrap.md](../_bootstrap.md).
