---
name: ai-crawlers
description: "Analyze who can read a site: robots.txt per-bot status for AI crawlers, Cloudflare-managed robots, training opt-outs vs search-crawler blocks. Use when asked which AI bots can access a URL, or to check AI crawler access, robots.txt, or training opt-outs."
---

# /ai-crawlers <url>

Full procedure: read and follow [WORKFLOW.md](WORKFLOW.md).

- Canonical crawler reference (claim→bot table, capability vocabulary):
  [references/crawlers.md](references/crawlers.md) — the only source of
  bot claims; never invent an undocumented bot.
- Report output: `templates/report/report.md` via `scripts/render_report.py`

Honesty contract: every claim cites the bot governing it (never GPTBot for
ChatGPT Search citability); a training opt-out is a policy choice, never a
visibility failure; llms.txt carries zero score weight; no "AI visibility
rate" — only factual per-bot statuses.

First run: follow [../_bootstrap.md](../_bootstrap.md).
