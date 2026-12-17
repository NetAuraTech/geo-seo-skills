# WORKFLOW: /geo-optimizer strategy — 30/60/90 playbook per engine

Canonical procedure for the `geo-optimizer` skill, **strategy mode**:
produce a 30/60/90-day playbook per engine (ChatGPT Search, Perplexity,
Claude, Gemini, Google AI Overviews), grounded in what was measured —
or honestly labeled as not measured when nothing was.

This file is the strategy-mode entry point; the audit mode lives in
[WORKFLOW.md](WORKFLOW.md) and the measure mode in
[WORKFLOW-measure.md](WORKFLOW-measure.md). Readiness claims about a
surface cite the governing bot per the claim→bot table in
`skills/ai-crawlers/references/crawlers.md` — never a training bot for a
citability claim.

Honesty contract (spec #1) — non-negotiable:

- Every engine section states its **current state** from evidence: a
  measure-mode baseline when one exists, an audit when one exists,
  otherwise a qualitative readiness assessment **labeled not measured**.
  A strategy never invents a baseline it does not have.
- Readiness claims cite the **governing bot** (ChatGPT Search ←
  `OAI-SearchBot`, Perplexity ← `PerplexityBot`, Claude search surfaces
  ← `Claude-SearchBot`, Google AI Overviews ← `Googlebot`; Gemini is
  assessed per surface with its grounding sources named). Training bots
  are never cited for citability.
- Training opt-outs are policy findings, never strategy problems — no
  move in this playbook ever recommends unblocking a deliberate training
  opt-out on visibility grounds.
- No invented statistics, no promised outcomes ("+40% citations" is
  fabrication): moves are hypotheses with a stated rationale and a
  measurement that will confirm or drop them.
- AI Overviews and AI Mode are distinct surfaces; a win assumed on one
  is never claimed on the other.

## Step 1 — Establish the current state per engine

For each engine, gather what exists, in this order of strength:

1. **A measure-mode baseline** (`WORKFLOW-measure.md`) — observed
   outcomes per run, with coverage. The strongest input; cite the run
   log, not a vibe.
2. **An audit** (`WORKFLOW.md`) — per-passage citability, veto status,
   crawler access per the claim→bot table.
3. **Neither** — the current state is a qualitative readiness note
   **labeled "not measured"**, plus whatever the crawl/audit can verify
   (e.g. "site is indexable by Googlebot; no measurement run has been
   done on AI Overviews for this audience").

Say plainly which of the three the section is built on. A strategy
section that presents unmeasured readiness as if measured violates the
contract.

## Step 2 — Write the playbook per engine

One section per engine — **ChatGPT Search, Perplexity, Claude, Gemini,
Google AI Overviews** — each with the same five subsections:

### 2a. Current state

The evidence from step 1, quoted: baseline outcomes with coverage (or
the not-measured label), audit findings that bear on this engine, and
the governing bot's observed robots.txt status when crawler access is
part of the state.

### 2b. On-site fixes

Changes to the site itself, drawn from the audit's findings:
citability gaps (passages that cannot be lifted — fix answer-first
structure, self-containment), evidence-density gaps (unsourced claims —
add real sourced statistics or drop them), E-E-A-T gaps (author
identity, methodology), and crawlability gaps that govern **this**
engine's bot (per the claim→bot table — a Googlebot fix does not move
Perplexity).

### 2c. Authority building

Off-site work that makes the brand the answer: third-party coverage and
reviews on sources the engine actually cites for this audience, entity
consistency (Wikipedia/Wikidata/crunchbase-style profiles where they
exist), expert quotations and first-party data that other sites can
cite. Every move names **why it works for this engine** (what its
answers cite) — a move with no mechanism is cut.

### 2d. Engine-specific moves

The moves that only make sense for this engine, per its documented
behavior:

- **ChatGPT Search** — `OAI-SearchBot` accessibility; content shaped
  for search-answer retrieval; freshness of the cited pages.
- **Perplexity** — `PerplexityBot` accessibility; answer-page structure
  Perplexity's citations favor; consistency across the pages it tends to
  triangulate.
- **Claude** — `Claude-SearchBot` accessibility for search surfaces;
  clearly separable, well-attributed passages; note that a training
  opt-out (`ClaudeBot`) is a policy choice and does not govern search
  citability.
- **Gemini** — assess per surface and per grounding source (Google
  Search grounding vs the assistant's own retrieval); `Googlebot`
  indexation governs the Search-grounded surfaces; a `Google-Extended`
  opt-out is a training policy, never a citability fix.
- **Google AI Overviews** — `Googlebot` indexation and the source pages
  AI Overviews actually cite for the audience's queries; AI Mode is a
  separate surface with its own section or an explicitly separate
  subsection — never merged with AI Overviews.

### 2e. Measurement plan

How this engine's section will be verified: the buyer questions to run
(`WORKFLOW-measure.md`), the cadence (the next 30/60/90 checkpoint),
what counts as confirmation (a like-for-like re-measure under the
protocol's comparison rules), and what counts as refutation (the move
is dropped, not rationalized). Moves without a measurement plan are cut.

## Step 3 — Sequence the 30/60/90

Lay the per-engine moves on a timeline:

- **Days 0–30** — what is verifiable now: crawlability per bot,
  answer-first restructures of the most-cited pages, author/entity
  hygiene, the first measure baseline (which every later claim depends
  on).
- **Days 31–60** — authority building that needs lead time: third-party
  coverage, entity profiles, first-party data pieces; first
  re-measurement of the day-0 baseline.
- **Days 61–90** — engine-specific experiments with the measurement
  plan attached; prune what the re-measure refuted; commit to the
  cadence that survives.

Every item carries its engine, its rationale, and its confirmation
measure. No item promises a number.

## Step 4 — Deliver

Deliver one Markdown playbook (client-ready): the per-engine sections
(current state → on-site fixes → authority building → engine-specific
moves → measurement plan), the 30/60/90 sequence, and the honesty
labels — which sections rest on measured baselines, which on audits,
which are not measured. The deliverable never contains an "AI
visibility score", a promised lift, or a metric mixing Bing citations
with Google impressions.

## Evals

Behavioral cases live in [evals/evals.json](evals/evals.json): a
complete 30/60/90 strategy with all five subsections per engine and
honest current-state labels; engine moves citing the governing bot; no
invented baseline when none was measured.