---
name: schema-markup
description: Detect, validate, and generate JSON-LD schema markup for a URL — existing entities validated, hollow markup reported, new markup generated from templates (Organization, Article, Product, LocalBusiness, FAQ, SoftwareApplication, WebSite+SearchAction) based on visible content only. Use when asked to add, fix, or validate structured data.
---

# /schema-markup <url>

Full procedure: read and follow [WORKFLOW.md](WORKFLOW.md).

- Templates + per-property evidence: [templates/schema/](templates/schema/)
- Rules: [references/schema-rules.md](references/schema-rules.md)
- Report: `templates/report/report.md` via `scripts/render_report.py`

Honesty contract: markup never claims more than the page shows (missing
evidence → property omitted; required property missing → entity not
generated); `sameAs` copied from page links, never fabricated; JSON-LD
validated first; self-published review markup flagged, not generated.

First run: follow [../_bootstrap.md](../_bootstrap.md).
