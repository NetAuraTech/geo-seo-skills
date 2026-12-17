# Schema rules — generation, hollow-markup, sameAs, and review-markup rules

Rule definitions for the `schema-markup` skill. Rules for this file
(honesty contract):

- This file ships **definitional content**, not measured statistics. The
  only externally-sourced claim it carries is the Google review-snippet
  guideline, which is quoted with its source marker.
- Every rule below is either a documented convention (Schema.org property
  semantics, HTML semantics) or an explicitly labeled convention of this
  skill — never a sourced performance claim.

## The visible-content rule (core)

**Generated markup may only restate what the page shows.** A property is
generated if and only if its value has visible-content evidence on the
fetched page (or is mechanically extractable from it: link hrefs, image
srcs, canonical URL, meta tags). When evidence is missing, **the property
is omitted** — it is never invented, guessed, derived from world knowledge,
or copied from another page of the same site.

Corollaries:

- Markup claiming a fact the visible page does not show is an **integrity
  finding** about existing markup too — detection reports it, and generation
  never reproduces it.
- Normalization is allowed for **format only**: dates to the ISO calendar
  date standard, prices to plain numbers, currencies to their ISO currency
  codes, URLs made absolute.
  Normalizing a value (rounding a price, "cleaning" a name, inferring a
  currency) is invention.
- The evidence table per property lives in `templates/schema/README.md`;
  it is the complete allowed vocabulary per type. A property not in the
  table is not generated for that type.

## Per-property evidence classes

| Class | Examples | Rule |
| --- | --- | --- |
| Directly visible text | name, headline, description, price, address components, Q&A pairs | Copy as shown; format-normalize only |
| Mechanically extractable | canonical URL, image `src`, link hrefs, meta description/dates | Extract from the fetch output; the value is on the page |
| Observable behavior | site-search URL template | Only from an observed, working search form action or results URL — never assumed |
| External identity | author/org profile URLs (`sameAs`) | Only URLs present as links on the fetched page — see the sameAs rules below |

## Hollow-markup avoidance

Hollow markup = `@type` present while required properties are empty or
missing (what `scripts/schema_validator.py` reports as `incomplete`).
Generation rules that keep markup from being hollow:

- **Required-property gate per type.** Before generating an entity, check
  its required properties against the evidence: Article needs headline,
  author, datePublished; Product needs name, image, offers; Organization
  and WebSite need name and url; LocalBusiness needs name and address;
  FAQPage needs at least one evidenced Q&A; SoftwareApplication needs name
  plus at least one of offers/description. When a required property has no
  evidence, **the entity is not generated** — a partial entity is worse
  than none, because hollow markup is a reported defect.
- **No placeholder leakage.** A delivered document containing any
  `{{PLACEHOLDER}}` string is a hard failure — the fill step missed
  evidence and the delete-property rule was not applied.
- **No empty containers.** `sameAs: []`, `address: {}`, an empty
  `mainEntity` array — delete the whole property, never ship an empty
  container.

## sameAs rules (entity linking)

`sameAs` links an entity to its authoritative external profiles. Rules:

1. **Presence-only.** A URL enters `sameAs` if and only if it appears as a
   link on the fetched page (extracted from the fetch output's links).
   Known profile domains — Wikipedia, Wikidata, ORCID, LinkedIn, and other
   social networks — are recognized when present; their presence on the
   page is the evidence.
2. **Never fabricated.** No constructing profile URLs from a name
   ("jean-dupont" slugs), no looking profiles up on the open web, no
   guessing handles. A named author with no profile link on the page gets
   a Person with `name` only — no `sameAs`.
3. **Matched to the entity.** The link must point to the profile of the
   same entity the markup describes (the author's own Wikipedia page, not
   the site's). Ambiguous links (a Wikipedia link about a different
   subject) do not qualify.
4. **Verbatim.** The href is copied as found (query strings and fragments
   removed only when they are tracking noise).

## Review-markup restriction flag

**Self-published review markup is restricted.** Marking up `Review` or
`AggregateRating` on content a site publishes about **itself or its own
offerings** (its own product, its own business, its own articles) is
restricted by Google's review-snippet guidelines: when the entity being
reviewed controls the reviews about itself, pages using LocalBusiness or
Organization structured data are ineligible for the star review feature,
and the guideline also covers embedded third-party review widgets. Google
may take manual action for guideline violations.

- Source: [Google — Review snippet structured data, self-serving reviews
  guidelines][review-snippet], checked 2026-12-17.
  [source: https://developers.google.com/search/docs/appearance/structured-data/review-snippet, 2026-12-17, verified]
- The jurisdiction angle: beyond Google's eligibility rules, self-serving
  review practices are restricted or sanctioned in some jurisdictions'
  consumer-protection law (for example EU/UK rules on fake and
  incentivized reviews). This skill does not give legal advice and does
  not enumerate jurisdictions; it **flags** the pattern and links the
  official policy URL above so the owner checks their own legal context.

**Workflow behavior** (defined in step five of `../WORKFLOW.md`):

- When the page shows reviews/ratings **about itself or its own products**
  and the user asks for review markup — or when existing markup already
  carries self-published `Review`/`AggregateRating` — the skill **reports
  the restriction** (finding, with the policy URL linked) instead of
  generating or preserving that markup.
- Reviews about **other** entities (a news site marking up reviews of
  third-party products, a comparison site) are not self-published: they
  follow the normal visible-content rules.
- This skill never removes existing markup on its own — detection reports,
  generation proposes; the write is the owner's decision (and the guards
  plugin gates the write).

## Detection rules (existing markup)

- All JSON-LD blocks are extracted and `@graph`-flattened by the schema
  validator script (`scripts/schema_validator.py`) — the skill does not
  re-implement extraction.
- Every entity is reported with its type and status (`valid` / `invalid` /
  `incomplete`), with hollow markup and malformed JSON blocks called out
  explicitly.
- **Markup-vs-content consistency** is a reported dimension: an entity
  whose claims (author, price, rating, dates) have no visible-content
  counterpart on the page is an integrity finding — the markup claims more
  than the page shows.
- The validator is explicitly heuristic (its own disclaimer says so): the
  report carries that disclaimer, and "valid" means "passes this
  curated-rule check", not "guaranteed rich-result eligible". Final
  eligibility is checked with Google's Rich Results Test by the owner.

## Write-time validation (hook)

Generated JSON-LD is validated **before** it is written anywhere:

1. The filled document is written to a temp file, wrapped in a minimal HTML
   shell, and validated with
   `python scripts/runner.py schema_validator.py <file>` — every entity
   must come back `valid` (no `incomplete`, no `invalid`, no parse
   errors).
2. On OpenCode, harness-level enforcement exists: the guards plugin
   (`plugins/opencode/guards.ts`) validates JSON-LD payloads
   at tool-call time through its `validateJsonLd` seam — the documented
   integration point where the full validator is wired. Invalid JSON-LD
   is denied at the write call itself; the workflow's step-1 check is the
   skill-level gate, the plugin is the harness-level gate. Both run; the
   skill does not depend on the plugin being loaded.

[review-snippet]: https://developers.google.com/search/docs/appearance/structured-data/review-snippet