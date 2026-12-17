# ADR-0001: Repository architecture — skills, scripts, plugins, extensions

- **Status:** accepted
- **Date:** 2026-12-17
- **Implements:** [spec #1](https://github.com/NetAuraTech/geo-seo-skills/issues/1) — "Repository layout", "Harness support policy", "Extensions contract", "Security posture", "Scoring contract", "Audited facts and reference rules"

## Context

geo-seo-skills ships GEO + SEO Skills for AI agent Harnesses — OpenCode
first, portable to Pi and the DeepSeek harness. Three MIT-licensed
predecessor repos each proved part of the pattern and failed part of it:
notfair-plugin proved thin entry points + behavioral evals but routed all
live data through a hosted third-party MCP bridge; geo-seo-claude proved
local scripting but shipped invented scoring thresholds and unverifiable
statistics; claude-seo proved the epistemic-honesty contract and security
hooks but was heavy and Claude-Code-only.

The architecture must satisfy the spec's non-negotiables: no unsourced
statistics, heuristic scores never presented as measured models, fetched
content never executed, and a core that works 100% locally. It must also
survive contact with harnesses that have no native skill mechanism — and it
must be mechanical enough that honesty is enforced by CI, not by review
discipline.

## Decision

### Layout

```
skills/<name>/          one canonical workflow per capability:
                        thin SKILL.md → WORKFLOW.md → references/ → evals/
scripts/                bundled Python CLIs, one runner entry point
                        (stdlib-only; fetch_page.py additionally needs the
                        parsing/charset libraries from requirements-dev.txt)
plugins/opencode/       TypeScript tool-call guard plugin (harness-specific)
extensions/<name>/      optional live-data connectors, user's own keys, documented
templates/              report + schema templates
templates/ + GLOSSARY.md + docs/adr/   shared vocabulary and decisions
AGENTS.md (root)        universal intent→skill router for harnesses without
                        native skill discovery
```

### Why thin entry points (context economy)

`SKILL.md` is < 1 KB: frontmatter + a pointer to `WORKFLOW.md`. Harnesses
load the entry point of every discovered skill; the full procedure and
`references/` load **only when the skill is invoked or the workflow says
so**. Context burned on skills the user did not invoke is context stolen
from the task at hand. This is the notfair pattern adopted wholesale.

### Why local-first (no hosted bridge, user keys only)

The core (audit, AI-crawler analysis, citability scoring, schema
generation, client-ready report) works with only the agent's own tools:
fetch, shell, bundled Python. Optional extensions connect **directly to the
official provider with the user's own credentials** — the user's keys never
transit anyone else's infrastructure. There is no hosted universal MCP, no
middleman, no funnel. A capability-check guard ensures no live-data
capability is ever promised before its connector is verified.

### The honesty contract as a mechanical constraint

Honesty is not a disclaimer; it is enforced by CI:

- **`scripts/lint_stats.py`** fails the build when a statistic in
  `skills/*/references/*.md` lacks a `[source: <url>, <date>, <status>]`
  marker — "no unsourced statistics" is a green/red gate, not a review habit.
- **`tests/test_evals_schema.py`** validates every skill's behavioral evals
  (≥ 3 cases, required fields), so the honesty cases (score omission,
  opt-out-as-policy, claim→bot correctness, fabrication refusal) ship with
  every skill.
- **Score omission**: a score is omitted when required checks are
  `unverified` rather than estimated; heuristic scores carry their
  "heuristic, not a measured model" label everywhere they render.

### The single runner entry point

Every bundled script is invoked through `python scripts/runner.py
<script-name> [args...]` — no downloads, path-restricted to `scripts/*.py`.
No `curl | bash`, no install-time surprises; one documented invocation shape
across every harness and every workflow. The runner itself is stdlib-only;
most bundled scripts are too. The one exception is `fetch_page.py`, which
imports the parsing/charset libraries declared in `requirements-dev.txt`
(HTML parsing and charset detection without stdlib equivalents); its
installation is documented in `docs/INSTALLATION.md`.

## Consequences

### Positive

- **Harness-portable**: the same `skills/` directory works through native
  skill discovery (OpenCode, Pi) or through the `AGENTS.md` router fallback
  (any harness); harness claims stay honest (`tested` / `theoretical` labels).
- **Context-efficient**: skills the user did not invoke cost only their
  frontmatter.
- **Trustworthy by construction**: the two mechanical gates (stats lint,
  evals schema) make the worst predecessor failures (invented thresholds,
  unsourced statistics) build-breaking.
- **Safe keys and budget**: extensions use the user's own credentials, paid
  calls go through explicit-confirmation guards; nothing phones home.
- **Mechanical to extend**: adding a Skill is the documented four-file
  pattern (see CONTRIBUTING.md); adding an extension is the documented
  contract in `extensions/README.md`.

### Negative / costs

- **Local-first caps some capabilities**: no hosted index means SERP
  volumes, backlink data, and JS rendering depend on the user configuring
  their own paid extension — the answer is "not available" without one,
  never an estimated number.
- **Thin entry points add an indirection**: debugging a skill means reading
  WORKFLOW.md, not SKILL.md. Accepted: the pointer is one line.
- **lint_stats.py is pattern-based**: it catches unsourced statistics, not
  subtly wrong sourcing. Review still reads references; the lint only removes
  the "clearly unsourced" class mechanically.

### Neutral

- The guard plugin is OpenCode-specific by design; its pure decision
  functions (`decideToolCall`) are harness-agnostic and testable without the
  runtime, so other harnesses can adopt the same decisions.
- `docs/adr/` is the growing record of decisions that contradict or refine
  the spec; this ADR is its first entry.