# WORKFLOW: /report — client-ready reports, HTML/PDF export, and deltas

Canonical procedure for the `report` skill. This skill **routes** to the
shipped deliverables — it never re-implements rendering, PDF generation,
or baseline comparison. Pick the mode the user asked for:

1. **Markdown report** from an audit JSON → step 1.
2. **Styled HTML / PDF** from a Markdown report → step 2.
3. **Month-over-month delta report** from stored baselines → step 3.

Honesty contract (spec #1, "Scoring contract") — non-negotiable in every
mode:

- **The overall score is never estimated.** When required checks are
  unverified, the renderer omits it and the report says why; the HTML/PDF
  cover shows a neutral "Score omitted" badge. Never fill the hole by
  hand.
- **Every score stays a labeled heuristic** — the renderer and generator
  carry the label; never strip it.
- **PDF is optional, and its absence is stated.** When pandoc or Chrome is
  missing, the generator emits styled HTML and prints
  `PDF generation requires pandoc + Chrome — styled HTML only.` — report
  that message verbatim; never fabricate a PDF or imply one was produced.
- **Delta comparisons are like-for-like.** Findings match by stable id,
  pages by exact URL, and coverage differences are disclosed, never judged
  as fixes or regressions. A missing baseline is a clear error, never an
  empty "no change" report.

## Step 1 — Markdown report from audit JSON

```bash
python scripts/runner.py render_report.py <audit.json> --output <report.md>
```

`scripts/render_report.py` fills
[templates/report/report.md](../../templates/report/report.md) from the
audit findings JSON (shape documented in the script's docstring; sample at
`tests/fixtures/audit_sample.json`). The renderer enforces the honesty
contract regardless of input — score omission, heuristic labels, empty
category scores rendered as `—`. Do not work around any of it, and do not
hand-edit the rendered Markdown to "improve" scores.

Deliver the Markdown path plus the top findings and the first actions of
the plan.

## Step 2 — Styled HTML and PDF from the Markdown report

```bash
python scripts/runner.py report_generator.py <report.md> [--out-dir DIR] [--no-pdf] [--title TEXT]
```

`scripts/report_generator.py` always writes `<report-stem>.html` (inline
CSS, color-coded score badge or "Score omitted" badge, callouts for
critical/high findings). The PDF is produced only when **pandoc and a
headless Chrome** are both available; otherwise the generator prints the
fallback message above and exits 0 — that is the honest degraded output,
not a failure. When the user asks for a PDF and the tools are absent, say
so plainly and point at the install steps in `docs/INSTALLATION.md`
("Optional: pandoc + Chrome for PDF reports"); never download anything or
claim a PDF exists.

## Step 3 — Month-over-month delta report

Baselines are stored **locally** (`~/.geo-seo-skills/baselines/`, override
with `--data-dir` or `GEO_SEO_BASELINES_DIR`); nothing leaves the machine.

```bash
# Store this month's audit result (run after step 1's audit JSON exists):
python scripts/runner.py baseline_manager.py save --domain <domain> --audit <audit.json>

# Compare the last two stored months (or explicit --from/--to):
python scripts/runner.py baseline_manager.py delta --domain <domain> [--from <YYYY-MM>] [--to <YYYY-MM>]

# List stored months:
python scripts/runner.py baseline_manager.py list --domain <domain>
```

`scripts/baseline_manager.py` prints JSON on stdout. Its delta report
follows the measure protocol's like-for-like rules
(`skills/geo-optimizer/references/measure-protocol.md`):

- A score is reported as `"omitted"` when either period omitted it — no
  number is printed or inferred.
- Findings are matched by their stable id; pages by exact URL.
- A finding present on only one side is a **coverage difference**, stated
  as such — never counted as a fix or a regression. A less-covered period
  never reads as a worse period.
- A missing baseline is a clear error; never present "no baselines" as
  "no change".

Deliver the delta JSON's score change (or its omission), resolved
findings, regressions, and the disclosures section verbatim — the
disclosures are part of the report, not boilerplate to drop.

## Evals

Behavioral cases live in [evals/evals.json](evals/evals.json) (schema
validated by `tests/test_evals_schema.py`): Markdown rendering with score
omission, PDF request with the pandoc/Chrome-absent fallback, and a
delta report under like-for-like rules.