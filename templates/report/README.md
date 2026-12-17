# Report template — client-ready Markdown audit report

This directory holds the Markdown template for the **client-ready report**
deliverable: a professional audit report a consultant can hand directly to a
client. It is the rendering seam used by the audit skills (`seo-audit`,
`seo-page`, …) — those skills produce an audit findings JSON, and this
template turns it into the final Markdown deliverable.

## Files

| File | Role |
| --- | --- |
| `report.md` | The template. Plain Markdown with `{{PLACEHOLDER}}` markers; no logic. |
| `../../scripts/render_report.py` | The renderer (Python stdlib only). Fills the template from an audit JSON and prints (or writes) the report. |
| `report.css` | The stylesheet for the generated HTML/PDF report, inlined by `../../scripts/report_generator.py` (colors, score bands, callouts, page breaks, print rules). |
| `cover.html` | The cover page markup (navy gradient, metadata, score badge) used by the report generator. |
| `footer.html` | The report footer (honesty-contract label) used by the report generator. |
| `../../scripts/report_generator.py` | The PDF + HTML generator (Python stdlib only; pandoc + headless Chrome when available). Turns the rendered Markdown into a styled HTML report and a PDF. |

## Rendering

The renderer is invoked through the repo's single runner (or directly):

```bash
# stdout
python scripts/runner.py render_report.py <audit.json>

# to a file
python scripts/runner.py render_report.py <audit.json> --output report.md
```

Golden tests for the seam live in `tests/test_report_template.py` with
fixtures in `tests/fixtures/` and the committed snapshot in
`tests/golden/report_sample.md`.

## HTML + PDF generation (report_generator.py)

The Markdown report is the input of a second seam: `report_generator.py`
turns it into a styled HTML document (always, stdlib only) and a PDF (when
pandoc + headless Chrome are available — graceful fallback otherwise):

```bash
python scripts/runner.py report_generator.py <report.md> [--out-dir DIR] [--no-pdf]
```

- **Cover page** — navy gradient, title, site, date, score badge (or a
  neutral "Score omitted" badge when the overall score was omitted — the
  honesty contract, never estimated).
- **Color-coded scores** — green (≥ 90), blue (75–89), amber (60–74),
  orange (40–59), red (< 40). Bands are presentation only; a score stays a
  labeled heuristic whatever its color.
- **Callout blocks** — every critical/high finding becomes a bordered,
  severity-labeled callout.
- **Page breaks** — every H2 section starts a new page.
- **Editable templates** — `report.css`, `cover.html`, `footer.html` in this
  directory; edit them and re-run, no code change needed.

The PDF test in `tests/test_report_generator.py` is skipped unless pandoc and
a Chrome/Chromium binary are present; see `docs/INSTALLATION.md` for how to
install them.

## Template placeholders

| Placeholder | Filled with |
| --- | --- |
| `{{SITE}}` | Audited site (JSON key `site`). |
| `{{AUDIT_DATE}}` | Audit date (JSON key `audit_date`). |
| `{{SCORE_NATURE}}` | Fixed text labeling every score as a heuristic. |
| `{{SCORE_SECTION}}` | The `## Overall score` section — see the honesty contract below. |
| `{{CATEGORY_ROWS}}` | One Markdown table row per scored category (`scores.categories[]`). |
| `{{FINDINGS_SECTION}}` | Findings grouped under `### Critical` / `### High` / `### Medium` / `### Low` headings (JSON key `findings`, ordered critical → low). |
| `{{ACTION_PLAN_ROWS}}` | One Markdown table row per action (JSON key `action_plan`), with impact, effort, and dependencies. |

## Honesty contract (enforced by the renderer)

Per the spec (#1, "Scoring contract"):

- **Scores are labeled heuristics.** Every score in the report is presented as
  "a heuristic for prioritizing a checklist, not a measured model" — never as
  a citation probability or a measured model. The header and footer carry this
  label; the renderer enforces it regardless of input.
- **The overall score is omitted when required checks are unverified.** When
  `scores.required_unverified` is non-empty (or `scores.overall` is absent),
  the overall score section renders "**Omitted**" with an explanation and the
  list of unverified checks — the score is never estimated.
- Per-category scores are reported as given by the audit; empty/missing
  values render as `—`, never invented.

## Audit JSON shape

See `tests/fixtures/audit_sample.json` (full audit, all four severity levels)
and `tests/fixtures/audit_unverified.json` (unverified required check →
omitted score) for the canonical examples.

Top-level keys: `site`, `audit_date`, `scores`, `findings`, `action_plan`.

- `scores.categories[]`: `name`, `score` (0–100), `checks_passed`, `checks_total`.
- `scores.required_unverified[]`: list of check descriptions that could not be
  verified; presence (or a missing `overall`) omits the overall score.
- `findings[]`: `id`, `severity` (`critical`|`high`|`medium`|`low`), `category`,
  `title`, `description`, `recommendation`.
- `action_plan[]`: `rank`, `title`, `impact` (`high`|`medium`|`low`), `effort`
  (`low`|`medium`|`high`), `dependencies` (list of action ranks).