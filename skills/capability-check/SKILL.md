---
name: capability-check
description: Verify an optional extension (DataForSEO, Firecrawl, Bing Webmaster, Search Console, GA4) is actually configured before any skill promises a live-data capability. Use before promising backlink data, keyword volume, SERP snapshots, JS rendering, Search Console or analytics data.
---

# /capability-check <capability>

Full procedure: read and follow [WORKFLOW.md](WORKFLOW.md).

Contract: [extensions/README.md](../../extensions/README.md) — user keys
only, never a hosted bridge. Unavailable capability → refuse with:
"requires <X> extension with your API key — see extensions/<x>/README.md".

Honesty contract: a live-data capability is **never** promised without a
verified check that the connector exists and is configured.

First run: follow [../_bootstrap.md](../_bootstrap.md).
