---
name: report
description: Render a client-ready audit report from audit JSON (Markdown via the shared template), turn it into styled HTML + PDF, or produce a month-over-month delta report from stored baselines. Use when asked to write, format, export, or compare audit reports.
---

# /report <audit.json|delta>

Full procedure: read and follow [WORKFLOW.md](WORKFLOW.md).

- Markdown: `scripts/runner.py render_report.py <audit.json>`
- HTML/PDF: `scripts/runner.py report_generator.py <report.md>`
- Deltas: `scripts/runner.py baseline_manager.py save|delta|list --domain <domain>`
- Template: [templates/report/report.md](../../templates/report/report.md)

This skill routes to shipped deliverables — it never re-implements them.
Honesty contract: the overall score is omitted (never estimated) when
required checks are unverified; PDF degrades to HTML with a clear message
when pandoc/Chrome are absent; delta scores stay like-for-like.

First run: follow [../_bootstrap.md](../_bootstrap.md).
