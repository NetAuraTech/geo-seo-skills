# Measure protocol — run log schema, outcome vocabulary, comparison rules

The definitional reference for `/geo-optimizer measure`: what a buyer
question is, what a run log must carry, which outcome values exist, and
the rules for comparing baselines like-for-like. The executable procedure
lives in `WORKFLOW-measure.md`; this file is the vocabulary both of them
defer to.

Everything here is **definitional on purpose**: it states what each field
is and what it does not prove. No number in this file is a statistic
about the world — if a future addition needs one, it must carry the
marker enforced by `scripts/lint_stats.py`
(format: `[source: <url>, <YYYY-MM-DD>, <verified|not-re-verified>]`).

## Buyer-question set

The baseline is built from **real buyer-question prompts**, not invented
marketing copy. A question is retired only when it is replaced by a new
question that keeps the same ID (never renumber; the ID is the anchor of
every comparison).

### Question record schema

| Field | Required | Meaning |
| --- | --- | --- |
| `id` | yes | Stable identifier, e.g. `BQ-001`. Never renumbered, never reused. It is the join key of every like-for-like comparison. |
| `question` | yes | The verbatim prompt as it will be asked. Frozen per version; changing the wording means a new question version, not an edit in place. |
| `source` | yes | Where the question comes from — e.g. a real customer-support thread, sales call notes, Search Console queries, a forum, a reviewer's FAQ. A source that is "the marketer's guess" is allowed but must be labeled `guessed` and weighted down in interpretation. |
| `intent` | yes | The buyer intent the question expresses — e.g. `comparison`, `alternatives`, `pricing`, `use-case`, `compatibility`, `trust`. One primary intent per question. |
| `locale` | yes | The language/region the question will be asked in (e.g. `en-US`, `fr-FR`). Runs must use the same locale as the question records. |
| `status` | yes | `active` or `retired` (with the replacement ID when retired). |

## Run log schema

Every run — including failed ones — gets one row in the run log. The run
log is the raw evidence; outcomes are derived per run from the captured
answer, never from memory or estimation.

| Field | Required | Meaning |
| --- | --- | --- |
| `run_id` | yes | Unique per run, e.g. `RUN-2026-12-17-001`. |
| `question_id` | yes | The `id` of the buyer question this run answers. |
| `surface` | yes | The live surface asked: `chatgpt-search`, `claude`, `perplexity`, `gemini`. Never a proxy standing in for one of these without the disclosure rules below. |
| `date` | yes | ISO date (and time) the run happened. |
| `locale` | yes | The locale the question was asked in — must match the question record. |
| `settings` | yes | The surface's conditions that affect answers: logged-in vs anonymous, plan/tier, web-search toggle on/off, region, any custom instructions active. "Unknown" is allowed but flagged — a run with unknown settings is not like-for-like material. |
| `model_version` | yes | The model the surface reports it used (e.g. a version string or the surface's own model label). When the surface hides it, record `undisclosed` — never invent a version. |
| `session_fresh` | yes | `true` when the run used a fresh session/conversation with no prior context on this question. Runs on a warmed session are excluded from the baseline (or recorded with `session_fresh: false` and kept out of comparisons). |
| `run_n` | yes | The run index for this question/surface pair (first run, second run, …). The baseline requires at least two runs per question/surface. |
| `status` | yes | `ok` or `failed`. A `failed` run (fetch error, rate limit, surface unavailable, login blocked) carries the failure reason and **no outcome values** — see the outcome vocabulary. |
| `answer_ref` | when `status: ok` | Local reference to the captured raw answer (file path in the local data directory). Raw answers are kept so outcomes can be re-checked. |

### Failed runs are missing coverage, never zeros

A run with `status: failed` contributes **no** outcome values. It is not
a `no`, not a zero, not an estimated `unknown` outcome — it is a **gap in
coverage** recorded in the run log with its reason. Recording a failed
run as a zero skews the baseline downward and fabricates a negative
finding that was never observed. The same rule applies to a surface that
is entirely unavailable during the measurement window: that surface is
reported as missing coverage, not as a surface on which the brand scored
zero.

## Outcome vocabulary

Each outcome is recorded **per run** (not per question), from the captured
answer only:

| Outcome | Values | Rule |
| --- | --- | --- |
| `brand_mentioned` | `yes` / `no` / `unknown` | The brand name appears in the answer. `no` means the answer was captured and complete and does not mention the brand. `unknown` means the answer could not be judged (truncated capture, ambiguous naming, the answer is off-topic boilerplate). |
| `recommended` | `yes` / `no` / `unknown` | The brand is put forward as a choice — listed, ranked, or recommended as a fit. Mention alone is not a recommendation. |
| `first_party_cited` | `yes` / `no` / `unknown` | A first-party URL of the brand is cited or linked in the answer. |

Hard rules:

- **Never estimated.** An outcome is read off the captured answer text.
  No "probably mentioned", no interpolation between runs.
- **Never a zero for a failed run.** A failed/unavailable run has no
  outcome rows at all; it is coverage (see above).
- **Per-run, not averaged away.** When two runs of the same
  question/surface disagree, both values stand and the disagreement is
  reported — instability is a finding, not noise to smooth.
- Baseline aggregates report **counts and coverage** (e.g. "mentioned in
  three of the four captured runs; one run failed — missing coverage"),
  never a single percentage that hides the missing runs.

## Like-for-like comparison rules

A comparison (baseline vs baseline, or baseline vs re-measure) is valid
only when all of these hold, and the report discloses every violation:

1. **Same question IDs.** Only questions present (and captured) in both
   periods compare. A question captured in period A but failed in period
   B is excluded from the delta and disclosed as missing coverage in B.
2. **Same conditions.** Same locale, same surface, compatible `settings`
   (a run with unknown settings is disclosed, not silently compared).
   Model-version changes between periods are disclosed on the comparison
   — they can move answers on their own.
3. **Coverage differences disclosed.** The comparison header states the
   coverage of each period (captured runs over planned runs, per
   surface). A period with missing runs never reads as a worse period —
   it reads as a less-covered period.
4. **Fresh sessions only.** Warmed-session runs are excluded from both
   sides of the delta, or both sides are labeled as covering non-fresh
   sessions.

## Metric hygiene — never mix signals

- **Bing citations and Google impressions are different signals** from
  different engines and must never be combined into one metric, summed,
  or averaged. Bing's citation data (e.g. from Bing Webmaster, when the
  user has configured it as an extension) describes Bing surfaces;
  Google Search Console impressions describe Google Search. A report
  states each per its own source, per its own surface.
- **WebSearch proxy vs live assistant.** When the agent cannot reach a
  live assistant surface and uses a web-search proxy (or a search API
  standing in for one) instead, every affected outcome is labeled
  `proxied`, the run log says so, and the deliverable carries the
  disclosure: proxy results are **not** the surface's real answers and
  are never mixed into the live-surface baseline. A baseline built only
  on proxies is labeled as such end to end.
- **Per-surface, always.** Baselines are per surface (ChatGPT Search,
  Claude, Perplexity, Gemini, AI Overviews are separate surfaces — the
  latter two citing different URLs for the same query). A cross-surface
  aggregate is allowed only as a clearly labeled overview row that keeps
  the per-surface numbers visible; it is never the headline metric.
- **No invented AI-visibility rates.** Vague "AI visibility rate" claims
  are forbidden (spec scoring contract). The baseline reports observed
  outcomes per surface with coverage; anything not measured is labeled
  **not measured**.

## Disclosure checklist (every measure deliverable carries it)

- The buyer-question set with IDs, sources, intents, and locales.
- Run-log coverage per surface: planned vs captured vs failed, with
  failure reasons for the failed runs.
- The outcome tables per surface, per run, from captured answers only.
- Any proxy use, labeled end to end.
- Comparison validity: what was compared like-for-like, what was
  excluded, and why (model changes, settings changes, missing coverage).
- The limits statement: this baseline measures observed answers on the
  measured surfaces on the measured dates under the recorded settings —
  it is not a probability, a forecast, or a ranking, and it does not
  transfer to surfaces or conditions not measured.