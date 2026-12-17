# Keyword-research reference — intent signals and clustering approach

This reference backs the `/keyword-research` workflow. Two rules govern it,
as in every reference in this repo:

1. **Signals are facts, not scores.** Keyword intent classification and
   cluster membership are reported as observed evidence quoted as found.
   Nothing in this file produces a number that claims to measure search
   volume, traffic, or difficulty.
2. **This file ships zero sourced statistics on purpose.** It is
   definitional: what each signal is, how to observe it in a query string,
   and how clustering is decided. If a future addition needs a third-party
   number, it must carry the source marker enforced by
   `scripts/lint_stats.py` (format: URL, publication date, re-verification
   status — see that script's docstring).

## Intent signal taxonomy

The intent vocabulary is the one defined in
`skills/seo-page/references/page-analysis.md` — reused here unchanged for
cross-skill consistency, with the detection signals re-expressed for
**query strings** instead of pages. Where `seo-page` observes a page's
conversion flow, this reference observes the query's own wording.

| Intent | What the searcher wants | Detection signals in the query (observe, quote as found) |
| --- | --- | --- |
| Transactional | Complete an action now: buy, book, subscribe, download | Purchase/action verbs and commerce nouns: "buy", "price", "pricing", "deal", "discount", "order", "book", "subscribe", "coupon", "near me" with a service; brand + product with a buying qualifier |
| Informational | Learn or understand something | Interrogatives and learning nouns: "how", "what", "why", "when", "guide", "tutorial", "definition", "examples", "meaning", "history of"; the query is answerable by content, not by a storefront |
| Navigational | Reach a known destination | A brand, product name, site, person, or app is the query's target: bare brand names, "login", "official", "site:", brand + specific feature or support term |
| Commercial-investigation | Compare before choosing | Evaluation vocabulary: "best", "top", "vs", "versus", "alternative(s)", "review(s)", "comparison", "worth it", "pros and cons" — the searcher is deciding, not yet buying |

### Classification rules

- Quote the deciding signal, then the verdict: "'best running shoes' →
  commercial-investigation ('best')". Evidence precedes the label, always.
- One primary intent per keyword. A second intent is noted when its signal
  is strong ("buy" + a brand name: transactional primary, navigational
  secondary — the brand points at a known destination).
- Modifiers refine, they do not reclassify: "near me", a city name, or a
  price qualifier narrow a transactional query but keep its intent.
- Ambiguity is reported, not resolved by guessing: "apple" (brand vs fruit)
  or "jaguar" (car vs animal) get both readings and a statement of what
  context (the user's site/vertical) would disambiguate.
- Keywords the user supplies with their own context (site type, vertical,
  product) are classified against that context; with no context, report the
  classification's dependence on context explicitly.

## Clustering approach

Documented here so the workflow's clustering step is reproducible.
Clustering is a **reported judgment**, never a computed similarity score
presented as fact.

### Procedure

1. **Normalize**: lowercase, trim, strip trailing punctuation. Report the
   normalized set alongside the raw one when they differ (e.g. duplicates
   removed — the count difference is a measurement of the supplied set).
2. **Lexical grouping (rules)**: keywords sharing a distinctive root or
   stem belong to one cluster ("brake pads", "brake discs", "braking
   distance" → *braking*). Group by the shared root; the root is quoted as
   the cluster's naming evidence.
3. **Semantic grouping (judgment, labeled)**: when keywords share a subject
   but not wording ("how to change a tire", "tire puncture repair kit",
   "flat tyre fix"), group them by evident shared subject and report the
   grouping as a heuristic judgment, with the shared subject named.
4. **Single-keyword clusters** are reported as such. Do not force orphan
   keywords into an unrelated cluster to make the report look tidier.
5. **Cluster labels**: a short topic phrase per cluster (the shared root,
   or the shared subject for semantic groups).

### What clustering is not

- Not embedding similarity with a threshold presented as truth — this repo
  ships no embedding tooling, and a similarity number without a measured
  calibration is exactly the invented-precision pattern the spec forbids.
- Not a ranking: cluster order in the report follows the prioritization
  step's stated basis (extension volumes, supplied metrics, or the labeled
  heuristic), never the algorithm's internal ordering.

## Prioritization heuristics (labeled, never measured)

When no DataForSEO extension is configured with a user key, volumes are
"not available" and prioritization is the qualitative heuristic defined in
the workflow — intent strength, long-tail specificity, supplied Search
Console metrics (the user's own data), and cluster size. Every ranked item
states which of these produced its rank, and the whole list carries the
"heuristic — no volume data" label. Volume figures obtained through the
extension carry the "estimated" label with their source named; no volume
number in any output is ever presented as measured fact.