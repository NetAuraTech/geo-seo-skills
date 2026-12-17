# Page analysis reference — intent signals and on-page guidance

This reference backs the `/seo-page` workflow. Two rules govern it, as in
every reference in this repo:

1. **Signals are facts, not scores.** Intent classification and on-page
   checks are reported as observed evidence quoted as found. No check
   produces a number that claims to measure traffic, ranking, or trust.
2. **This file ships zero sourced statistics on purpose.** Every number
   below is either a measurement procedure ("count the characters") or
   explicitly labeled heuristic guidance of this skill. If a future
   addition needs a third-party number, it must carry the source marker
   enforced by `scripts/lint_stats.py` (format: URL, publication date,
   re-verification status — see that script's docstring).

## Search-intent taxonomy

Five intents. A page is classified by its **dominant** intent from
observable evidence; secondary intents are reported when their signals are
strong. Classify the page — never a hypothetical keyword or query.

| Intent | What the visitor wants | Detection signals (observe, quote as found) |
| --- | --- | --- |
| Transactional | Complete an action: buy, subscribe, book, download | Price or pricing table prominent; add-to-cart / checkout / "buy now" / signup-flow controls; product or plan as the page's main content; currency symbols; availability/stock statements |
| Informational | Learn or understand something | Question-answering structure (guide, how-to, definition, explanation); headings phrased as questions; long-form explanatory body; no conversion flow as the page's purpose |
| Navigational | Reach a known destination | The page IS a destination: brand homepage, login, contact, "official site" patterns; minimal standalone content; brand name dominant in title and H1 |
| Local | Serve or find a place | Street address, phone, opening hours, service-area statement, embedded map, LocalBusiness JSON-LD, city/region named as the service scope |
| Commercial-investigation | Compare before choosing | Comparison tables; "X vs Y" content; product reviews with stated criteria; "best X" roundups; alternatives lists; pros/cons structure |

### Classification rules

- Report the signals found (quoted, with location), then the
  classification. The evidence precedes the verdict, always.
- Multiple intents can coexist legitimately. A product page wrapped in
  comparison content is transactional-dominant with
  commercial-investigation secondary — report both, with their signals.
- Ambiguity is reported, not resolved by guessing: when the signals split,
  say so and state what would disambiguate (e.g. the page's conversion
  path).
- Intent feeds severity: the same defect weighs differently on a
  transactional page (broken checkout-adjacent content: critical) than on
  a reference definition (low).

## Content-quality vocabulary

E-E-A-T signals (author, credentials, first-party experience, methodology)
and the honest-freshness rule are defined in
`skills/seo-content/references/eeat.md` — read that file; the
`seo-page` workflow reuses its vocabulary verbatim and adds nothing to it.

Thin content, restated operationally: measure the substantive body words
(exclude nav, boilerplate, footer) — the fetch output's CJK-aware
`word_count` is the starting measurement, refined by excluding
boilerplate. Below three hundred words, or no unique value (the page adds
nothing the visitor cannot get elsewhere), is thin. The count triggers the
unique-value judgment; it never replaces it.

## Structure guidance

- **Heading hierarchy**: one H1 per page; heading levels should not skip
  (H2 → H4 with no H3 between). Report the observed sequence; skipped
  levels and multiple/missing H1s are findings.
- **Paragraphs**: this skill's heuristic guidance — two to four sentences
  per body paragraph — is a readability preference, labeled as guidance,
  not a measured rule and not a sourced statistic. Report wall-of-text
  paragraphs and orphan one-line paragraphs with quoted examples.
- **Lists and tables**: enumerable content (steps, features, options)
  belongs in lists; comparable data (plans, specs, dimensions) belongs in
  tables. Absence where the content is clearly enumerable is a finding.

## On-page guidance

All thresholds below are **this skill's heuristic guidance** — stated so
the workflow has concrete checks to run, labeled as guidance, never as
measured rules or industry facts.

| Check | Heuristic guidance (labeled) | How to measure |
| --- | --- | --- |
| Title | Keep under sixty characters; front-load the distinctive terms | Count the characters of the fetched `title`; report the measurement |
| Meta description | Aim for one hundred twenty to one hundred sixty characters | Count the characters of `name:description`; report the measurement |
| Canonical | Present, self-referencing, same scheme and host as the fetched URL | Compare the canonical href against the final URL from the fetch output |
| Schema | The `@type`s declared should match the page's visible purpose | List the `@type`s from the fetch output (after @graph flattening); a Product page with no Product markup is a finding |

- A title or description outside the guidance range is a **medium/low**
  finding with the measured length — never "your CTR will improve by X"
  or any predicted lift (honesty contract).
- An off-domain or cross-scheme canonical is a **high** finding: the page
  tells crawlers to prefer another URL.
- **JSON-LD well-formedness** is a two-step check, because `fetch_page.py`
  silently drops unparseable blocks: first, what the fetch output contains
  was well-formed by construction; second, when structured data is expected
  but missing from the output, inspect the raw HTML for
  `<script type="application/ld+json">` — a block in the HTML that never
  reached the output is malformed JSON (critical for rich-result
  eligibility). No cross-check possible → report `unverified`, which makes
  the report omit the overall score.
- Schema/visible-content agreement: markup asserting facts the page does
  not show (price, rating, availability, author) is an integrity finding.