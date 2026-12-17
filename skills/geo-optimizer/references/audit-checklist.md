# GEO audit checklist — pillars, veto list, claim→bot rules

Definitions for the `/geo-optimizer` audit workflow. This reference is
**definitional on purpose**: it states what each check is, how to observe
it, and what it does not prove. If a future addition needs a third-party
number, it must carry the source marker enforced by `scripts/lint_stats.py`
(format: `[source: <url>, <YYYY-MM-DD>, <verified|not-re-verified>]` —
see that script's docstring).

The bot identities and capabilities quoted here are the ones documented in
`skills/ai-crawlers/references/crawlers.md` (canonical reference); nothing
in this file invents a bot or a capability.

## Status vocabulary (applies to every check)

| Status | Meaning |
| --- | --- |
| `pass` | The check was performed and the page meets it. |
| `partial` | The check was performed and the page partially meets it (state what is missing). |
| `fail` | The check was performed and the page does not meet it. |
| `unverified` | The check could not be performed (fetch failed, data unavailable, intent unknown). Excluded from scored coverage; if the check is required, the overall score is OMITTED. |
| `not-applicable` | The check does not apply to this page (state the reason). Excluded from scored coverage. |

`unverified` is never `fail`: a failed or missing measurement is missing
coverage, not a negative finding.

## Report pillars

The report's per-pillar breakdown groups the checks. Each pillar's score
is the mean of its verified checks' statuses expressed as a heuristic
readiness figure — labeled as such, never as a measured model. A pillar
whose checks are all unverified reports `—` (no score), never an estimate.

| Pillar | Checks that feed it | What it answers |
| --- | --- | --- |
| **Evidence Density** | Citability scorer's `evidence_density` pillar per passage; `unsourced-stats` and `filler` flags; presence of sourced statistics, quotations, first-party data markers | Could an engine quote a claim from this page and trust it has backing? |
| **Structure & Position** | Citability scorer's `structure`, `answer_block_quality`, and `self_containment` pillars; heading hierarchy; answer-first placement (the direct answer near the top of each section); lists/tables vs walls of prose | Can an engine lift a self-contained, well-formed passage from this page? |
| **Authority Signals** | Author identity (V3), author credentials, entity corroboration (JSON-LD `author`, `sameAs`, `article:published_time`), first-party experience markers, methodology disclosure | Is there a named, checkable source behind the content? |
| **AI Crawlability** | robots.txt per-bot status via `scripts/runner.py robots_analyzer.py`; meta robots / X-Robots-Tag; CDN-managed robots (`cloudflare_managed`); SSR vs SPA visibility (`ssr_spa` from fetch); `llms.txt` presence (reported, zero weight) | Who can actually read this page, and is the content visible to non-rendering crawlers? |

Pillar scores are this workflow's heuristic for prioritizing the checklist
above them — a way of deciding what to fix first, not a measurement of any
external property.

## Veto list (caps the score)

A confirmed veto **caps** the overall score at the ceiling below. Veto
checks that come back `unverified` are not vetoes — they omit the score
instead (see the WORKFLOW's status-and-score-policy step).

| # | Veto | Confirmed when | Cap |
| --- | --- | --- | --- |
| V1 | Internal contradictions | Two claims on the same page (or page vs its JSON-LD) cannot both be true; quote both sides. | 40/100 |
| V2 | Title-content mismatch | The `<title>` promises content the body does not deliver (clickbait, topic switch). | 40/100 |
| V3 | No author identity | No byline, author link, `article:author`, or JSON-LD `author` entity on a content page where authorship applies. `not-applicable` with a stated reason where it does not (legal/policy pages). | 50/100 |
| V4 | Unintended search-crawler block | A **search-citability** bot (OAI-SearchBot, Claude-SearchBot, PerplexityBot, Googlebot, Meta-WebIndexer) is BLOCKED / BLOCKED_BY_WILDCARD / PARTIAL on the audited path **and** no documented owner decision marks the block deliberate. CDN-managed robots (Cloudflare toggle) with no documented decision count as unintentional — the owner often does not know it is on. | 30/100 |
| V5 | YMYL without disclaimer | The page is YMYL (health, finance, safety, legal) and carries no disclaimer or advice notice where one is required for its topic. | 40/100 |

**Fabricated citations gate:** fabricated citations detected in audited
content are a hard fail that **refuses the audit** — no score of any kind
is produced; report the refusal and the evidence.

### What is NOT a veto

- **Training opt-outs.** Blocking `GPTBot`, `ClaudeBot`, `Google-Extended`,
  `Applebot-Extended` (when documented), `Meta-ExternalAgent`, or `CCBot`
  while search-citability bots remain allowed is a documented policy
  control. Report as a **policy finding** — never a veto, never a
  visibility failure, never a recommendation to unblock on visibility
  grounds. The owner's privacy stance is respected by this tooling.
- **Documented deliberate search blocks.** When the owner has documented a
  decision to block search crawlers (robots.txt comment, written policy),
  V4 is `partial` with the decision quoted — a policy finding, not a veto.
- **llms.txt absence.** Zero score weight by contract (Google's AI
  optimization guide; see the crawler reference). Reported for
  completeness only.
- **Failed fetches.** A fetch that errored is `unverified` coverage, never
  a `fail` and never a veto.

## Claim→bot rules (enforcement summary)

The canonical table lives in `skills/ai-crawlers/references/crawlers.md`;
this summary is the audit-time reminder. Every citability or training
claim in the report cites exactly the bot that governs it:

| Claim | Governing bot | Never cite |
| --- | --- | --- |
| Citable in ChatGPT Search | `OAI-SearchBot` robots.txt status | `GPTBot`, `ChatGPT-User` |
| Citable in Google AI Overviews / AI Mode | `Googlebot` indexation status | `Google-Extended`, `GoogleOther` |
| Citable in Perplexity | `PerplexityBot` robots.txt status | `Perplexity-User` |
| Citable in Claude search surfaces | `Claude-SearchBot` robots.txt status | `ClaudeBot`, `Claude-User` |
| Citable in Meta AI products | `Meta-WebIndexer` robots.txt status | `Meta-ExternalAgent` |
| Citable in Apple surfaces | — nothing documented; report not measured | `Applebot`, `Applebot-Extended` (undocumented) |
| Content usable for OpenAI training | `GPTBot` robots.txt status | `OAI-SearchBot` |
| Content usable for Google AI training | `Google-Extended` robots.txt status | `Googlebot` |
| Content usable for Anthropic training | `ClaudeBot` robots.txt status | `Claude-SearchBot` |
| Content in the open research corpus | `CCBot` robots.txt status | any search-citability bot |
| Page fetched on user request | `ChatGPT-User` / `Claude-User` / `Perplexity-User` / `Google-Agent` / `Meta-ExternalFetcher` | any training or citability bot |

Observing the rules means: when the report says a page is (or is not)
citable on a surface, the sentence names the governing bot's observed
status — e.g. "not citable in ChatGPT Search: `OAI-SearchBot` is
BLOCKED_BY_WILDCARD on `/`". A claim without its governing bot's status
does not ship.

## Per-passage scoring notes

- Passage scores come from `scripts/runner.py citability_scorer.py`
  (answer-block quality, self-containment, structure, evidence density).
  They are a **readiness heuristic, not a citation probability** — carry
  the scorer's `label` into the report verbatim.
- The scorer's weights are its heuristic for prioritizing a checklist,
  not a measured model; the report states this.
- `flags` interpretation: `unsourced-stats` → Evidence Density finding
  (add real sources or drop the numbers); `filler` → Structure & Position
  finding (cut filler, front-load the answer).
- No passage-length optimum is claimed anywhere in this skill; the scorer
  deliberately uses wide bands and says so (see its docstring).