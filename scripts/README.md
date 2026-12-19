# Scripts

This directory contains the Python CLI scripts bundled with the GEO+SEO skills repo. All scripts are invoked through the runner:

```bash
python scripts/runner.py <script-name> [args...]
```

The runner is stdlib-only and never downloads anything; most bundled scripts
are stdlib-only too. The one exception is `fetch_page.py`, which additionally
requires the parsing/charset libraries declared in `requirements-dev.txt`
(see "Scripts" below and `docs/INSTALLATION.md`).

## Available scripts

- **hello.py** — smoke test / example
- **citability_scorer.py** — heuristic passage scoring for citability analysis
- **render_report.py** — render a JSON audit report into Markdown
- **report_generator.py** — generate a styled HTML + PDF report from a Markdown report
- **cwv_checker.py** — Core Web Vitals checker with CrUX field data and Lighthouse fallback
- **baseline_manager.py** — store audit baselines locally and compare months (delta reports)
- **fetch_page.py** — fetch a page and extract metadata — **not stdlib-only**: needs `beautifulsoup4`, `lxml`, `charset-normalizer` from `requirements-dev.txt` (install into the isolated venv, then run through that venv's Python)
- **agent_readiness.py** — agent-readiness checks (raw HTML, interactive elements, ARIA heuristic, WebMCP; issue #74) — reuses `fetch_page.py`'s fetch/SSR-SPA machinery, so **not stdlib-only** either (same `requirements-dev.txt` libraries)
- **robots_analyzer.py** — per-bot AI-crawler status from robots.txt
- **sitemap_crawler.py** — crawl pages listed in a sitemap
- **schema_validator.py** — detect and validate JSON-LD schema markup
- **lint_stats.py** — honesty-contract stats lint (CI gate)
- **install.py** — the one-command harness-side install (issue #79): with no
  flags (or `--update`) it does the whole setup — venv with pip +
  `requirements-dev.txt` dependencies installed into it (issue #85) +
  runtime under `~/.agents/scripts/geo-seo-skills/` + skill copies into
  `~/.agents/skills/` + path rewriting — idempotent and manifest-tracked;
  the installed runtime's own copy self-updates by absolute path (frozen
  snapshot — see the module docstring). Legacy flags (`--dest`,
  `--with-pip`, `--harness`, `--harness-root`, `--skills-root`,
  `--copy-missing`, `--runtime-root`) keep working; `--no-venv-deps` skips
  the dependency install; see [docs/INSTALLATION.md](../docs/INSTALLATION.md)
- **uninstall.py** — remove everything `install.py` created, manifest-tracked
- **rewrite_paths.py** — repo-relative → installed-layout path rewriting
  used by `install.py` (one-command install and `--skills-root`); also
  runnable directly to re-rewrite installed copies after a skills.sh update
- **generate_skill_bootstraps.py** — regenerates the per-skill
  `_bootstrap.md` copies from the canonical `skills/_bootstrap.md`
  (run after editing the source; `--check` is the CI drift gate, issue #83)

### Dependencies

The runner and all scripts except `fetch_page.py` and `agent_readiness.py`
use only the Python standard library. `fetch_page.py` and `agent_readiness.py`
(the latter imports the former's fetch/SSR-SPA machinery) import the parsing/charset
libraries declared in `requirements-dev.txt`.

The one-command install (`python scripts/install.py`, no flags) creates the
venv with pip and installs those libraries into it automatically — run the
dep-needing scripts through the installed venv's python (the runner uses its
own interpreter):

```bash
python scripts/install.py   # venv with pip + requirements-dev.txt deps
~/.geo-seo-skills/venv/bin/python ~/.agents/scripts/geo-seo-skills/scripts/runner.py fetch_page.py https://example.com
```

Manual/legacy route (or after `--no-venv-deps`):

```bash
python scripts/install.py --with-pip
~/.geo-seo-skills/venv/bin/pip install -r requirements-dev.txt
~/.geo-seo-skills/venv/bin/python scripts/runner.py fetch_page.py https://example.com
```

See `docs/INSTALLATION.md` for the full workflow.

## Baseline manager (`baseline_manager.py`)

Stores audit results locally and generates **monthly delta reports** between
stored baselines: score change (↑/↓/=), resolved findings, detected
regressions, and pages added/removed.

### Usage

```bash
python scripts/runner.py baseline_manager.py save --domain <domain> --audit <audit.json>
python scripts/runner.py baseline_manager.py delta --domain <domain> [--from <YYYY-MM>] [--to <YYYY-MM>]
python scripts/runner.py baseline_manager.py list --domain <domain>
```

All commands print JSON on stdout. `save` stores the audit under the data
directory (see below); `delta` compares two stored months (defaults to the
last two); `list` shows the stored months and their run summaries.

### Storage layout

```
~/.geo-seo-skills/baselines/<domain>/<YYYY-MM>.json
```

Each month file carries a `runs` array — multiple audits in one month are all
kept, and the latest run of the month is the one delta reports compare.

### The data directory (local, no cloud sync, manual removal)

- **Local only.** Baselines live under `~/.geo-seo-skills/baselines/` and
  nowhere else. There is no telemetry, no cloud sync, no hosted component —
  the data never leaves your machine.
- **Survives updates.** The directory is user data, not repo data: skill and
  script updates never touch it.
- **Manual removal.** Delete the directory when you want it gone:
  `rm -rf ~/.geo-seo-skills/baselines` (or the whole `~/.geo-seo-skills`
  tree). The uninstaller (`scripts/uninstall.py`) only removes what its own
  manifest created and never touches baselines.
- **Override for tests/CI.** `--data-dir DIR` or the `GEO_SEO_BASELINES_DIR`
  environment variable point the manager at a different directory (the test
  suite always uses a temp dir — it never touches the real home).

### Explicitly out of scope

No CRM, no prospect tracking, no proposal generation. Baselines are
measurement records for like-for-like comparison — never sales records.

### Honesty contract (like-for-like deltas)

The delta report follows the measure protocol's comparison rules
(`skills/geo-optimizer/references/measure-protocol.md`):

- **A score is never estimated.** When either compared period omitted its
  overall score (required checks unverified), the score change is reported
  as `"omitted"` — no number is printed or inferred.
- **Findings are matched by their stable id**, pages by their exact URL.
- **Coverage differences are disclosed, not judged.** The report states what
  each period observed (coverage sets, unverified-check counts, dates) and
  says plainly that a finding not re-run is a coverage difference, not proof
  of a fix or a regression. A less-covered period never reads as a worse
  period.
- **Missing baselines are a clear error**, never an empty "no change" report.

For more details, see the module docstring at the top of
`scripts/baseline_manager.py`.

## Core Web Vitals checker (`cwv_checker.py`)

Checks Core Web Vitals (LCP, INP, CLS) for a URL using:

1. **Primary**: Chrome UX Report (CrUX) API — real field data from Chrome users (28-day window)
2. **Fallback**: local Lighthouse — synthetic lab data (single measurement)

Both sources are optional extensions. Without either, the script exits with a clear error explaining what is missing — it never fabricates metrics.

### Usage

```bash
python scripts/runner.py cwv_checker.py <url> [--api-key KEY]
```

**Options:**

- `<url>` — URL to check (path-level CrUX lookup)
- `--api-key KEY` — Google API key for CrUX field data (or set `GOOGLE_API_KEY` env var)
- `--crux-endpoint URL` — override the CrUX API base URL (test seam; also `CRUX_ENDPOINT` env var)
- `--no-lighthouse` — disable the Lighthouse fallback

**Output:** JSON on stdout. The `data_source` field is `"crux"` (field data) or `"lighthouse"` (lab data). Lab data is a single synthetic measurement, never a percentile.

### Getting a CrUX API key (optional)

The CrUX API requires a free Google Cloud API key. To get one:

1. Go to [Google Cloud Console](https://console.cloud.google.com/) and create a project (or select an existing one).
2. Enable the **Chrome UX Report API**:
   - Navigate to **APIs & Services** → **Library**
   - Search for "Chrome UX Report API"
   - Click **Enable**
3. Create credentials:
   - Go to **APIs & Services** → **Credentials**
   - Click **Create Credentials** → **API Key**
   - Copy the key
4. (Recommended) Restrict the key:
   - Click the key name to edit it
   - Under **API restrictions**, select **Restrict key** and choose **Chrome UX Report API**
   - Under **Application restrictions**, choose your preferred restriction (IP addresses, referrers, etc.)
5. Pass the key via `--api-key` or set it in your environment:
   ```bash
   export GOOGLE_API_KEY="your-key-here"
   python scripts/runner.py cwv_checker.py https://example.com
   ```

**Cost:** The CrUX API is free up to generous rate limits (150 queries per minute per project). See the [CrUX API documentation](https://developer.chrome.com/docs/crux/api) for details.

**Note:** CrUX field data is only available for pages with sufficient traffic (CrUX aggregates real Chrome user data over a 28-day rolling window). Low-traffic or new pages often have no field data — in that case the script falls back to Lighthouse if available.

### Installing Lighthouse (optional fallback)

If you don't have a CrUX API key or the page has no field data, the script falls back to local Lighthouse for lab data. To install:

```bash
npm install -g lighthouse
```

Or run via `npx` without a global install:

```bash
npx lighthouse --version
```

Lighthouse requires Chrome or Chromium. On Linux you may need to install it:

```bash
# Debian/Ubuntu
apt install chromium-browser

# Or use the Chrome bundled with Puppeteer
npm install -g puppeteer
```

**Note:** Lab data is a single synthetic measurement in a controlled environment — not a percentile of real user data. The output labels it clearly as `"data_source": "lighthouse"` and `"data_kind": "lab"`.

### Thresholds (Core Web Vitals)

The checker reports `good` / `needs improvement` / `poor` ratings using the official web.dev thresholds for Core Web Vitals, evaluated at p75 (the assessment percentile). All thresholds are sourced and dated:

| Metric | Good | Poor | Source | Published | Last Updated | Verified |
|--------|------|------|--------|-----------|--------------|----------|
| **LCP** | ≤ 2500 ms | > 4000 ms | [web.dev/articles/lcp](https://web.dev/articles/lcp) | 2019-08-08 | 2025-09-04 | 2026-12-17 |
| **INP** | ≤ 200 ms | > 500 ms | [web.dev/articles/inp](https://web.dev/articles/inp) | 2022-05-06 | 2025-09-02 | 2026-12-17 |
| **CLS** | ≤ 0.1 | > 0.25 | [web.dev/articles/cls](https://web.dev/articles/cls) | not displayed on page | not displayed on page | 2026-12-17 |

**Boundaries:** "Good" is inclusive (`<=`), "poor" is strictly above (`>`). Between the good and poor boundaries is "needs improvement."

**FID (deprecated):** First Input Delay is no longer a Core Web Vital (replaced by INP; CrUX support ended 2024-09-09). The [web.dev/articles/fid](https://web.dev/articles/fid) article documents a good threshold of 100 ms or less but does not publish a "poor" value. If FID appears in a response (older data), it is reported with the good threshold only; the needs-improvement/poor split is marked unverified.

**Other metrics:** The script does not apply invented thresholds. For example, Total Blocking Time (TBT), a lab proxy for interactivity, is reported as a raw value with no rating — web.dev does not publish a threshold for TBT.

### Test seam

For testing without hitting the real CrUX API or requiring Lighthouse:

- `--crux-endpoint URL` or `CRUX_ENDPOINT` env var — point at a local fixture server
- `LIGHTHOUSE_CMD` env var — override the lighthouse command (e.g., a fake script)
- `--no-lighthouse` — disable the fallback entirely

These seams let tests run fully offline with canned JSON responses. See `tests/test_cwv_checker.py` for examples.

### Examples

**With CrUX (field data):**

```bash
export GOOGLE_API_KEY="your-key"
python scripts/runner.py cwv_checker.py https://example.com
```

Output (truncated):

```json
{
  "url": "https://example.com",
  "data_source": "crux",
  "data_kind": "field",
  "metrics": {
    "lcp": {
      "p75": 2100,
      "p90": null,
      "rating": "good",
      "threshold_basis": "p75"
    },
    ...
  },
  "overall": "good",
  "thresholds": { ... }
}
```

**Lighthouse fallback (lab data):**

```bash
python scripts/runner.py cwv_checker.py https://example.com
```

Output (truncated):

```json
{
  "url": "https://example.com",
  "data_source": "lighthouse",
  "data_kind": "lab",
  "metrics": {
    "lcp": {
      "value": 3200.456,
      "rating": "needs_improvement",
      "threshold_basis": "single lab measurement"
    },
    ...
  },
  "overall": "needs_improvement",
  "thresholds": { ... }
}
```

**Neither available (clear error):**

```bash
python scripts/runner.py cwv_checker.py https://example.com --no-lighthouse
```

Output:

```json
{
  "url": "https://example.com",
  "error": "requires CrUX API key or Lighthouse",
  "detail": "No Core Web Vitals data could be measured; nothing is reported rather than fabricated...",
  "attempts": [...]
}
```

Exit code: `1`.

### Honesty contract

This script follows the repo's honesty contract (see spec issue #1):

- **No invented thresholds.** Every rating comes from web.dev's published Core Web Vitals thresholds, sourced and dated in the output.
- **No fabricated data.** If CrUX has no data or Lighthouse is unavailable, the script reports that clearly. Missing percentiles are `null`, not estimated.
- **Lab vs. field data is never mixed.** The `data_source` field labels the origin, and `data_kind` distinguishes field from lab. Lab data is a single measurement, never presented as a field percentile.
- **Unverified values are marked unverified.** For example, FID's poor threshold is not published by web.dev, so it is marked `"unverified"` in the output rather than guessed.

For more details, see the module docstring at the top of `scripts/cwv_checker.py`.

## Report generator (`report_generator.py`)

Generates a client-ready **HTML** report (always) and a **PDF** report (when pandoc and headless Chrome are available) from the Markdown report produced by `render_report.py`.

### Usage

```bash
python scripts/runner.py report_generator.py <report.md> [--out-dir DIR] [--no-pdf] [--title TEXT]
```

**Options:**

- `<report.md>` — the Markdown report (output of `render_report.py`)
- `--out-dir DIR` — output directory (default: the report's own directory)
- `--no-pdf` — skip PDF generation even when the tools are available
- `--title TEXT` — override the report title (default: extracted from the H1)

**Output:** `<report-stem>.html` (always) and `<report-stem>.pdf` (when pandoc + headless Chrome are available).

### What it generates

- **Cover page** — navy gradient, report title, site, audit date, and a score badge (color-coded by band, or a neutral "Score omitted" badge when the overall score was omitted).
- **Color-coded scores** — green (≥ 90), blue (75–89), amber (60–74), orange (40–59), red (< 40). The bands are presentation only: a score stays a labeled heuristic whatever its color.
- **Callout blocks** — every critical and high finding is rendered as a bordered, severity-labeled callout.
- **Page breaks** — every report section (H2) starts a new page in the PDF.
- **Inline CSS** — the stylesheet is embedded in the HTML file, so it is fully self-contained (works offline; headless Chrome prints it as-is).

### PDF pipeline and graceful fallback

The PDF is generated with **pandoc** (Markdown → HTML) then **headless Chrome** (`--print-to-pdf`). There is **no hard external dependency**: when pandoc or Chrome is absent, the generator emits only the styled HTML and prints a clear message:

```
PDF generation requires pandoc + Chrome — styled HTML only.
```

The HTML path runs on the Python standard library alone.

### Installing pandoc + Chrome (optional, for PDF)

```bash
# Debian/Ubuntu
sudo apt install pandoc chromium-browser

# Fedora
sudo dnf install pandoc chromium

# macOS (Homebrew)
brew install pandoc chromium
```

Google Chrome works too — the generator probes for `google-chrome`, `google-chrome-stable`, `chromium`, `chromium-browser`, and `chrome` in that order. Verify with `pandoc --version` and `chromium --version` (or `google-chrome --version`).

### Templates (editable)

The CSS/HTML templates live in `templates/report/` and are plain editable files:

| File | Role |
| --- | --- |
| `report.css` | The stylesheet, inlined into every generated document (colors, bands, callouts, page breaks, print rules). |
| `cover.html` | The cover page markup (navy gradient, metadata, score badge). |
| `footer.html` | The report footer (honesty-contract label). |

Edit them and re-run the generator — no code change needed. If a template file is missing, the generator falls back to built-in defaults.

### Honesty contract

This script follows the repo's honesty contract (see spec issue #1):

- **The overall score is never estimated.** When the Markdown report omits it (required checks unverified), the cover shows a neutral "Score omitted" badge — never a fabricated number.
- **Every score stays a labeled heuristic.** The cover badge and the footer carry the "heuristic, not a measured model" label.

For more details, see the module docstring at the top of `scripts/report_generator.py`.