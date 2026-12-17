# Technical checks — definitions and heuristics

Check definitions for the `seo-technical` skill: robots.txt per-bot
statuses, indexation directives, redirect heuristics, SSR/SPA evidence,
Core Web Vitals sourcing, and sitemap checks.

Rules for this file (honesty contract):

- This file ships **definitional content**, not measured statistics. The
  only numeric thresholds it states are (a) the redirect-hop limit and the
  chain shapes, labeled as **this skill's heuristic**, and (b) none —
  the Core Web Vitals thresholds live in `scripts/cwv_checker.py` with
  their web.dev sources attached, and are quoted from the script output,
  never restated here.
- Every judgment rule below is a documented convention (RFC, directive
  semantics) or an explicitly labeled heuristic — never a sourced
  performance claim.

## Robots.txt per-bot statuses

Status vocabulary (longest-match semantics per the robots.txt exclusion
standard, as emitted by `scripts/robots_analyzer.py`):

| Status | Meaning |
| --- | --- |
| `ALLOWED` | An explicit `Allow` rule governs the bot; it may crawl. |
| `BLOCKED` | An explicit `Disallow` rule governs the bot. |
| `BLOCKED_BY_WILDCARD` | Only the `Disallow: /` wildcard governs the bot — the owner may never have typed the bot's name. |
| `PARTIAL` | Some paths allowed, some disallowed for the bot. |
| `NOT_MENTIONED` | The file does not constrain the bot — unconstrained, a fact, not a verdict. |

Interpretation rules (per the `ai-crawlers` claim→bot table in
`skills/ai-crawlers/references/crawlers.md`):

- Search-citability bot blocked → visibility finding, severity by the
  surface lost (a blocked `Googlebot` is critical for organic search).
- Training bot blocked → **policy choice, not a problem**; informational
  note only, never a severity implying broken visibility.
- `cloudflare_managed: true` → the effective policy is managed in a
  dashboard; medium finding so the owner verifies it.
- Fetch error → the check is **unverified**; a "not found" response means
  no robots.txt exists, which is a fact, not an error.

## Indexation directives

Directive semantics (documented behavior, quoted as found):

- `meta robots` (`<meta name="robots" content="...">`):
  - `noindex` — the page must not appear in the index.
  - `nofollow` — the page refuses to pass crawling rights through its
    links.
  - `none` — both directives at once.
  - `index`, `follow`, `all` — explicit allow (redundant when absent;
    absence defaults to indexable/followable).
- `X-Robots-Tag` (HTTP response header): same directive vocabulary,
  applied to any response type. **A header and a meta tag conflict is
  resolved by the header for crawlers that read it** — a contradiction
  between `X-Robots-Tag: noindex` and a meta `index` is itself the finding.
  Note: the header is absent from `fetch_page.py`'s `security_headers`
  map by design (it is not a security header) — check it with a raw header
  fetch (`curl -sI`).
- Canonical (`<link rel="canonical" href="...">`):
  - **Validity**: must be an absolute, parseable URL; relative canonicals
    are invalid per the HTML specification's link semantics and are a
    finding.
  - **Consistency**: the canonical should resolve to the same content the
    URL serves — self-referencing on the canonical URL, or pointing at the
    chosen representative of a duplicate cluster. A canonical pointing
    off-domain, at a `noindex`ed URL, or disagreeing across a duplicate
    cluster is a finding.
  - A canonical is a **hint**, not a command: report what it says and
    whether it is coherent; never claim it guarantees indexing.

## Redirect heuristics

Chain shapes as traced by `scripts/fetch_page.py` (each hop recorded as
`status`, `url`, `redirect_to`; loops flagged `"loop": true`):

- **Loop** — the chain revisits a URL already seen (the same `Location`
  repeating). Critical: crawlers abandon the crawl. Also reported when the
  fetcher aborts with a too-many-redirects error.
- **Chain** — more than one hop before the final response. **This
  skill's heuristic: flag chains longer than three hops** — a labeled
  guideline for crawl-efficiency review, not an external standard. Each
  extra hop dilutes signal and adds failure surface; report the full chain
  with per-hop statuses so the owner can see where to collapse.
- **Permanence** — 301/308 are permanent moves; 302/303/307 are temporary.
  **This skill's heuristic: a temporary status used where the move is
  clearly permanent** (e.g. a canonical-domain redirect that has survived
  a full audit cycle) **is a finding** — the site tells crawlers to keep
  the old URL as the canonical candidate. A temporary redirect during an
  active migration is legitimate; report the status and the ambiguity, not
  a verdict.

## SSR/SPA evidence

`scripts/fetch_page.py` measures, before any DOM decomposition: framework
root divs (`#app`, `#root`, `__next`, `__nuxt`), the text inside them, and
the full body text. Classification rule: a framework root exists **and**
its text is negligible while the page is expected to carry content →
`client-side (SPA)`; otherwise `server-side rendered (SSR)`.

Evidence grading for the report:

- **Strong SSR evidence**: substantial body word count and no framework
  roots — content is in the raw HTML.
- **Strong SPA evidence**: framework root(s) present, negligible root text,
  body word count near-empty — non-rendering crawlers see an empty
  document. Finding (high): recommend server-side rendering or prerendering
  for the audited URLs, with verification by re-running this skill.
- **Uncertain**: framework root present but body text substantial (a
  server-rendered page using a framework wrapper), or no root measured and
  the classification defaulted. Report the measurement and the uncertainty;
  never force a verdict the evidence does not carry.

## Agent-readiness evidence (issue #74)

`scripts/agent_readiness.py` extends the same raw-HTML evidence to the
question "can an agent that navigates the page use it, not just cite it":
raw-HTML content presence (the same `measure_ssr_spa` machinery as above),
interactive elements (buttons/forms/links + ARIA declarations), structural
ARIA sanity checks (labeled heuristic; full accessibility-tree coverage
`unverified` — the tooling gap is stated, never estimated), and WebMCP/MCP
declarations (measured when visible in the raw HTML; `unverified`
otherwise — the capability-check gate applies: without a user-configured
connector the answer is "not available"). Definitions and the honesty
labels per check:
[references/agent-readiness.md](references/agent-readiness.md).

The heuristic can misfire in both directions; the report quotes the
measurements (`root_divs_found`, `root_text_length`, `body_word_count`) so
the reader can judge.

## Core Web Vitals sourcing

- **Never restate thresholds from memory.** `scripts/cwv_checker.py`
  carries every LCP/INP/CLS threshold with its web.dev source URL,
  publication/update dates, and verification date; quote them from the
  script output.
- **Label the source of every number**: `data_source: crux` +
  `data_kind: field` → field data from real Chrome users (p75), with the
  collection window; `data_source: lighthouse` + `data_kind: lab` → a
  single lab measurement, with the run date. The two are never mixed in
  one metric and a lab number is never presented as field percentile data.
- **Unverified is a valid answer**: a `null` metric (CrUX has no data for
  the origin, Lighthouse unavailable) is reported as unverified and feeds
  `required_unverified`; it is never estimated from another metric, from a
  different data kind, or from page weight.
- FID is not a Core Web Vital (replaced by INP); if a response carries it,
  report it as legacy with the checker's caveat, nothing more.

## Sitemap checks

- **Validity**: a missing sitemap (the crawler's `error` field) is a
  discoverability finding — search engines can still find pages by
  crawling; absence is not an indexation failure. A sitemap that parses
  with zero `<loc>` entries is a broken-sitemap finding.
- **Freshness**: `lastmod` values are **claims by the site**, never
  verified by this skill. Report presence/absence and the date range as
  declared; a systematically stale `lastmod` on a site that visibly
  changes is a low/medium finding about data quality, not proof of staleness.
- **Off-domain URLs**: entries the crawler skipped because their host
  differs from the audited origin. The crawler never fetches them; this
  skill never fetches them either. They are reported as findings: the
  sitemap advertises URLs the origin does not control (misconfiguration or
  migration debris).
- **Truncation**: when the crawler hit its page cap, report the truncation
  and the flag used; coverage claims are only made for a full pass.