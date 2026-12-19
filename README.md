# geo-seo-skills

[![CI](https://github.com/NetAuraTech/geo-seo-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/NetAuraTech/geo-seo-skills/actions/workflows/ci.yml)

Open-source **GEO + SEO skills** for AI coding agents (OpenCode first, portable to other harnesses). Evidence-based audits, AI-crawler analysis, citability scoring, schema generation, and client-ready reports — **local-first**, with optional extensions wired through your own API keys. No hosted bridge, no telemetry, no paywall.

## Status

The wave-1 skill set is implemented: the 10 wave-1 skills except the
`report` entry point (its template, renderer, PDF/HTML generator, and
baseline manager ship and are tested — see [Skills](#skills)), the
`capability-check` gate skill, the bundled Python scripts, the OpenCode
guard plugin, and the extensions contract. The wave-2 domain skills
(local, e-commerce, hreflang, sitemap audit, drift monitoring, image SEO)
and the wave-3 extension skills are planned, not built — see the
[spec](https://github.com/NetAuraTech/geo-seo-skills/issues/1) for the
full build waves. Harness support is labeled per harness below —
`tested` only after a verification run, never assumed.

## Installation

**Zero commands — the skills install themselves.** On a harness with skill
discovery (OpenCode, Pi), open any repo, invoke a skill (`/geo-optimizer
<url>`), and on first run the agent reads the skill's bootstrap reference,
clones this public repo once into `~/.cache/geo-seo-skills/source`, runs the
installer from that clone, and continues with your request. The clone is the
only download, its command stays visible in the transcript, and a failed
bootstrap stops honestly — nothing is fabricated, nothing half-installed.
Second run and every run after: straight through (runtime already present).

**One-command install (manual alternative)** — the same setup in one command
you type: skills are copied into `~/.agents/skills/` (discovered natively by
your harness), the runtime (the bundled Python scripts) lands under
`~/.agents/scripts/geo-seo-skills/`, an isolated venv is created at
`~/.geo-seo-skills/venv` **with pip and the skills' runtime dependencies
installed into it** (`requirements-dev.txt`: the parsing/charset libraries
`fetch_page.py` needs — the first run works on the first try), and every
installed copy has its repo-relative paths rewritten. First time, from the
repo (the installer ships with it):

```bash
git clone https://github.com/NetAuraTech/geo-seo-skills.git && cd geo-seo-skills
python scripts/install.py
```

Everything after that is one command from the **installed** runtime — no
checkout needed (self-update; the installed copy is a frozen snapshot, so
for a new version re-run from a fresh clone or an updated checkout):

```bash
~/.agents/scripts/geo-seo-skills/scripts/install.py --update
```

The installer never touches foreign skills already living in
`~/.agents/skills/` — only this repo's own skill directories are copied or
refreshed. Uninstall is manifest-tracked: `python scripts/uninstall.py`
removes exactly what the installer created (the venv with its dependencies
included — they live inside the venv directory). The system Python is never
modified; the only download beyond the stdlib venv is the
`requirements-dev.txt` packages into the venv (skip with `--no-venv-deps`).

The bootstrap clone lives at the stable cache dir
`~/.cache/geo-seo-skills/source` (recorded in the manifest as `source_dir`),
so a later refresh — `git pull` in that clone, then a re-run — always finds
the same source, and the self-update story below stays coherent.

**skills.sh route (the Matt Pocock style)** — if you prefer the
`npx skills` installer over the bootstrap:

```bash
npx skills@latest add NetAuraTech/geo-seo-skills -a opencode
```

Skills land in `~/.agents/skills/` (discovered natively), and the runtime
installs itself on first skill invocation exactly as described above — the
bootstrap travels inside every skill directory, so this route is
self-sufficient too. After a future `npx skills update` (which overwrites
the installed copies with repo-relative paths), refresh them with:

```bash
python scripts/install.py --skills-root ~/.agents/skills
```

(from a checkout or the cached bootstrap source — the rewrite is
idempotent). The zero-command bootstrap above remains the recommended
primary path.

Full details, including the checkout (contributor) path, the isolated-venv
option, custom destinations, and uninstall:
[docs/INSTALLATION.md](docs/INSTALLATION.md).

**Checkout (contributor path)** — clone the repo and work from it; native
discovery and the `python scripts/runner.py …` invocations work unchanged
from the checkout:

```bash
git clone https://github.com/NetAuraTech/geo-seo-skills.git
cd geo-seo-skills
```

| Harness | Label | Install |
| --- | --- | --- |
| OpenCode | **tested** (primary) | Zero commands: invoke a skill, the agent self-installs on first run (bootstrap — venv with pip + `requirements-dev.txt` dependencies, runtime, path rewriting). Alternative: `npx skills@latest add NetAuraTech/geo-seo-skills -a opencode`. Manual: `python scripts/install.py` from a checkout (skills → `~/.agents/skills/`, runtime → `~/.agents/scripts/geo-seo-skills/`, self-update via `--update`). Optional tool-call guard plugin in `plugins/opencode/`. |
| Pi | **tested** (discovery + loading) | Implements the Agent Skills spec. Drop-in: `mkdir -p .pi/skills && cp -r skills/* .pi/skills/` (or `~/.pi/agent/skills/` for user level). `AGENTS.md` is loaded natively. Investigation: [docs/harnesses/pi.md](docs/harnesses/pi.md). |
| DeepSeek Harness (dsh) | **theoretical** (format-compatible; no end-to-end run) | Agent-Skills-compatible local provider. Drop-in: `mkdir -p .agents/skills && cp -r skills/* .agents/skills/`. Not verified end-to-end (developer preview at investigation time); see [docs/harnesses/deepseek.md](docs/harnesses/deepseek.md) for what was and was not run. |
| Any other harness | documented fallback | The agent reads the root [AGENTS.md](AGENTS.md) intent→skill router and follows each skill's `WORKFLOW.md` as the canonical procedure; all scripts run through the single runner below. |
| Claude Code | **out of scope** | Explicitly excluded by the [spec](https://github.com/NetAuraTech/geo-seo-skills/issues/1); no `.claude-plugin` manifest ships. |

A harness is labeled `tested` only after a verification run documented in
`docs/harnesses/<name>.md` — never on format compatibility alone.

## Usage

On a harness with native skill discovery (OpenCode, Pi), invoke a skill by
name and it loads its own workflow. On any harness, the documented fallback
is the root `AGENTS.md` router plus the bundled scripts through a single
runner — stdlib-only, no downloads:

```bash
python scripts/runner.py <script-name> [args...]
```

Each script is a CLI that prints JSON (or Markdown) on stdout; the runner
only executes existing `.py` files inside `scripts/`.

### Skill invocations

A skill invocation is a natural-language request; the agent routes it to
the skill and follows its canonical `WORKFLOW.md`. What comes back is a
report in the shape the workflow defines — findings with severity, the
honesty labels, nothing invented:

```text
> /ai-crawlers https://example.com

AI-crawler analysis for example.com — 2026-12-17
No scores: this report gives factual per-bot statuses only.

| Bot              | Capability        | Status              |
|------------------|-------------------|---------------------|
| OAI-SearchBot    | search citability | BLOCKED_BY_WILDCARD |
| GPTBot           | training          | BLOCKED_BY_WILDCARD |
| PerplexityBot    | search citability | ALLOWED             |
| Claude-SearchBot | search citability | ALLOWED             |
| ...              |                   |                     |

Findings (severity-ordered, each citing the governing bot):
- OAI-SearchBot disallowed by a wildcard rule → the site will not be
  surfaced in ChatGPT search answers (search citability). Severity: high.
- GPTBot disallowed → training opt-out; a policy choice, respected as-is.
  No severity implying broken visibility.
- robots.txt carries a Cloudflare-managed marker → the effective policy
  may be set in a Cloudflare dashboard you did not write. Verify it.

llms.txt: absent. Reported for completeness, zero score weight — Google
Search does not use it.
```

```text
> /seo-audit https://example.com

[the agent follows skills/seo-audit/WORKFLOW.md: detects the site type
(evidence-based), crawls the sitemap on-domain, runs the six specialist
analyses — ai-crawlers, seo-page, geo-optimizer, seo-content,
seo-technical, schema-markup — then:]

$ python scripts/runner.py render_report.py audit.json --output report.md
```

The rendered report (`templates/report/report.md` through
`render_report.py`; the excerpt below is rendered from the test fixture
`tests/fixtures/audit_sample.json`):

# Audit Report: example.com

**Audit date:** 2026-12-17 — every score in this report is a heuristic —
a way of prioritizing a checklist, never a measured model or a citation
probability.

## Overall score

**72/100** — heuristic for prioritizing a checklist, not a measured model.
(Omitted entirely when required checks are unverified — never estimated.)

## Category breakdown

| Category                 | Score | Checks passed |
|--------------------------|------:|--------------:|
| Crawlability & Indexability | 80/100 | 12/15      |
| Content Quality          | 65/100 | 7/11         |
| AI Crawler Access        | 55/100 | 4/8          |
| Structured Data          | 70/100 | 5/7          |

## Findings
### Critical
#### F-001: robots.txt blocks all AI search crawlers
...

## Prioritized action plan

| # | Action | Impact | Effort | Depends on |
|---|--------|--------|--------|------------|
| 1 | Remove the wildcard Disallow catching search bots | high | low | — |
| 2 | ... | | | |
```

### Script invocations

The same building blocks the skills use, directly:

```bash
# Page fetch + parse → structured JSON:
# title, meta, canonical, headings, links, images, JSON-LD (@graph
# flattening), security headers, redirect chain, SSR/SPA detection.
# Needs the parsing libraries (requirements-dev.txt): from a checkout run
# it in an environment that has them; from an install run it through the
# installed venv's python (the one-command install put them there):
python scripts/runner.py fetch_page.py https://example.com
# ~/.geo-seo-skills/venv/bin/python ~/.agents/scripts/geo-seo-skills/scripts/runner.py fetch_page.py https://example.com
```

```json
{
  "url": "https://example.com/",
  "title": "Example Domain",
  "canonical": "https://example.com",
  "headings": {"h1": ["Example Domain"]},
  "jsonld": [],
  "security_headers": {},
  "redirect_chain": [{"status": 200, "url": "https://example.com/"}],
  "ssr_spa": {"is_spa": false, "classification": "server-side rendered (SSR)"},
  "word_count": 43
}
```

```bash
# robots.txt per-bot status → JSON: one entry per tracked bot
# (BLOCKED / PARTIAL / ALLOWED / BLOCKED_BY_WILDCARD / NOT_MENTIONED),
# Cloudflare-managed-robots flag, Content-Signal parsing, sitemaps.
python scripts/runner.py robots_analyzer.py https://example.com
```

```json
{
  "fetched": true,
  "status_code": 200,
  "cloudflare_managed": false,
  "bots": [
    {"bot": "GPTBot", "capability": "training", "status": "BLOCKED_BY_WILDCARD"},
    {"bot": "OAI-SearchBot", "capability": "search_citability", "status": "ALLOWED"}
  ],
  "sitemaps": ["https://example.com/sitemap.xml"]
}
```

```bash
# Citability scoring → JSON. The output carries its own honesty labels:
python scripts/runner.py citability_scorer.py https://example.com
```

```json
{
  "label": "readiness heuristic, not citation probability",
  "weights_note": "this scorer's heuristic for prioritizing a checklist, not a measured model",
  "passages": [
    {"heading": "What is X?", "pillars": {"answer_block_quality": 70, "self_containment": 65, "structure": 60, "evidence_density": 30}, "score": 58, "flags": []}
  ]
}
```

Reports render through the shared template, and optionally to styled HTML
+ PDF (PDF requires pandoc + headless Chrome; without them the generator
degrades to styled HTML and says so — nothing fails, nothing is
downloaded):

```bash
python scripts/runner.py render_report.py audit.json --output report.md
python scripts/runner.py report_generator.py report.md   # → report.html (+ report.pdf when tools exist)
```

Full script documentation: [scripts/README.md](scripts/README.md).

## What is measured vs heuristic

The repo's honesty contract: **no unsourced statistics, no score presented
as a measured model, no capability promised before it is verified.** The
mechanical gate is `scripts/lint_stats.py` (CI fails when a statistic in a
reference file lacks a URL + date source marker).

**Measured** (deterministic parsing or real field data — with the caveat
that each still reports exactly what its source returns):

- robots.txt per-bot status, RFC 9309 longest-match resolution,
  wildcard-block distinction, Cloudflare-managed-robots detection
  (`robots_analyzer.py`)
- JSON-LD extraction with @graph flattening, security headers, redirect
  chains and loop detection, charset-correct word counts
  (`fetch_page.py`)
- Internal link graph: orphan pages, click depth, anchor-text diversity
  (`backlinks` skill, on-domain crawl)
- Core Web Vitals via the CrUX API — real field data (28-day window, p75
  assessment, web.dev thresholds carried in the output with their source
  URLs). Lab data from local Lighthouse is **labeled separately**
  (`"data_kind": "lab"`) and never presented as a field percentile;
  without either source the metric is `unverified`, never zero.

**Heuristic** (labeled as such in every output — never a probability,
never a measured model):

- Citability passage scores and their pillar weights — "a readiness
  heuristic, not a citation probability"; the weights are the scorer's
  heuristic for prioritizing a checklist
- Thin-content trigger thresholds, severity bands, impact/effort
  rankings — prioritization aids, not measurements
- Keyword prioritization without volume data — qualitative, labeled;
  volume figures exist only through a configured DataForSEO extension and
  are labeled "estimated"
- No "AI visibility rate" exists anywhere: `ai-crawlers` reports factual
  per-bot statuses only, and readiness on surfaces that were not measured
  (e.g. Apple surfaces) is reported as **not measured**, never estimated

**Core vs extensions.** The core — audit, AI-crawler analysis,
citability, schema, reports — works 100% locally with the agent's own
fetch/shell tools plus the bundled stdlib-only scripts. **Zero API keys
required.** Optional extensions add live data through **your own
credentials** (direct API or the provider's own MCP server — never a
hosted middleman), gated by the `capability-check` skill, which refuses a
capability before verifying the connector exists:

| Extension | Unlocks | Credential |
| --- | --- | --- |
| [DataForSEO](extensions/dataforseo/README.md) | SERP, keyword volume, backlinks, AI-visibility data | user's API login |
| [Firecrawl](extensions/firecrawl/README.md) | JS-rendered pages, crawls | user's API key |
| [Bing Webmaster](extensions/bing-webmaster/README.md) | the site's own Bing data | user's key/OAuth |
| [Search Console](extensions/search-console/README.md) | the site's own Google search data | user's Google OAuth |
| [GA4](extensions/ga4/README.md) | the site's own analytics reports | user's Google OAuth |

Without an extension, the answer to a live-data request is "not
available — requires <X> extension with your API key", never an estimated
number. Full contract: [extensions/README.md](extensions/README.md).

## Skills

Ten skill directories ship on this branch. The full intent→skill router —
including which trigger phrase routes where, and the honest status of
each skill — lives in [AGENTS.md](AGENTS.md); this table is the summary.

| Skill | One-liner |
| --- | --- |
| [seo-audit](skills/seo-audit/SKILL.md) | Full-site audit: site-type detection, on-domain sitemap crawl, parallel specialists, prioritized dependency-ordered plan, client-ready report. |
| [seo-page](skills/seo-page/SKILL.md) | Deep single-page analysis: search intent, E-E-A-T and honest freshness, structure, on-page. |
| [geo-optimizer](skills/geo-optimizer/SKILL.md) | GEO in four modes: audit (per-passage citability, vetoes), optimize (anti-fabrication rewrite gate), strategy (30/60/90 per engine), measure (buyer-question baselines). |
| [ai-crawlers](skills/ai-crawlers/SKILL.md) | Who can read the site: per-bot robots.txt status, Cloudflare-managed robots, training opt-outs vs search blocks — factual statuses only, no aggregate score. |
| [seo-technical](skills/seo-technical/SKILL.md) | Crawlability and indexation: robots, canonicals, meta robots, redirect chains, SSR/SPA, Core Web Vitals, sitemap validity. |
| [seo-content](skills/seo-content/SKILL.md) | E-E-A-T signals, thin content, honest freshness, topic coverage — reported factually, no invented trust score. |
| [schema-markup](skills/schema-markup/SKILL.md) | JSON-LD detection, validation, and generation from templates — generated markup matches visible content only. |
| [keyword-research](skills/keyword-research/SKILL.md) | Supplied-data-first keyword work: intent classification, topic clusters, prioritized list (volumes only via a configured extension). |
| [backlinks](skills/backlinks/SKILL.md) | Internal link graph: orphan pages, click depth, anchor-text diversity (external backlinks require the DataForSEO extension). |
| [capability-check](skills/capability-check/SKILL.md) | The extensions gate: verify a connector is actually configured before any skill promises a live-data capability. |

The wave-1 `report` skill is the one remaining piece: its deliverables —
the shared Markdown template (`templates/report/report.md`),
`render_report.py`, the HTML/PDF `report_generator.py`, and the local
baseline manager for month-over-month deltas — are shipped and tested,
and reachable through the other skills and the scripts directly; the
skill entry point that routes to them is not built yet (tracked in the
[spec](https://github.com/NetAuraTech/geo-seo-skills/issues/1)).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) (the one documented skill pattern),
[docs/ci.md](docs/ci.md) (running CI locally), and
[SECURITY.md](SECURITY.md). Architecture decisions:
[docs/adr/](docs/adr/). Vocabulary: [GLOSSARY.md](GLOSSARY.md).

## Inspired by

This project contains no copied code or prose from the projects below — every workflow and script is rewritten from primary sources (operators' official documentation, published research). Their ideas shaped our design, and we credit them:

- **[claude-seo](https://github.com/AgriciDaniel/claude-seo)** (MIT © agricidaniel) — epistemic honesty (heuristic scores labeled as such, unverified figures flagged), the crawler claim→bot table, llms.txt zero-weight, AI Overviews vs AI Mode separation, security hooks.
- **[notfair-plugin](https://github.com/nowork-studio/notfair-plugin)** (MIT © Toprank Contributors) — thin skill entry points with canonical workflows, behavioral evals, tool-agnostic connectors, honest per-harness support labels.
- **[geo-seo-claude](https://github.com/zubair-trabzada/geo-seo-claude)** (MIT © Zubair Trabzada) — page-fetching/robots.txt/sitemap scripting ideas and PDF deliverables, rewritten with its known bugs fixed.

## License

[MIT](LICENSE) © NetAuraTech
