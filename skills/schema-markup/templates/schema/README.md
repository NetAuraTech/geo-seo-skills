# Schema templates — JSON-LD skeletons for the `schema-markup` skill

One template per supported type. Templates are **skeletons**: they carry
`{{PLACEHOLDER}}` fields and nothing else. The workflow
(`../WORKFLOW.md`) fills them from the fetched page's **visible content**,
omits every property it cannot evidence, validates the result with
`scripts/schema_validator.py`, and only then delivers it. A placeholder with
no visible-content evidence is **deleted with its property** — never filled
with a guess.

## How to fill a template

1. Identify the visible-content evidence for each property (table below).
2. Keep the property **only** when the evidence is on the page; delete the
   whole property (key included) when it is not. Same for `sameAs` arrays:
   delete empty arrays, never keep `"sameAs": []`.
3. Fill every kept placeholder verbatim from the page — quoted, not
   paraphrased or normalized beyond what the value literally is (dates are
   normalized to ISO 8601, currency codes to ISO 4217, prices as plain
   numbers).
4. Validate: write the filled JSON to a temp file, wrap it in a minimal HTML
   shell with a `<script type="application/ld+json">` block, and run
   `python scripts/runner.py schema_validator.py <file>` — every entity must
   come back `valid` before delivery.
5. Never add a property the table does not list for that type: the template
   plus the evidence table is the complete allowed vocabulary.

## Evidence per property

Evidence = what must be visible (or mechanically extractable from the
fetched page: `fetch_page.py` links/images/meta) to fill the placeholder.
"Omit" is always the answer when the evidence is missing.

### organization.json (`@type: Organization`)

| Placeholder | Visible-content evidence | When absent |
| --- | --- | --- |
| `{{ORGANIZATION_NAME}}` | The organization's name shown on the page (about page, footer, logo alt) | Do not generate Organization |
| `{{SITE_URL}}` | The site's own canonical URL (canonical link or footer copyright link) | Omit `url` — but note `scripts/schema_validator.py` requires it, so without a URL on the page, do not generate this entity |
| `{{LOGO_URL}}` | An `<img>` in the header/footer acting as the logo (its `src`, absolute) | Omit `logo` |
| `{{ORGANIZATION_DESCRIPTION}}` | A tagline or "about" sentence shown on the page | Omit `description` |
| `{{FOUNDING_DATE}}` | A founding year/date shown on the page | Omit `foundingDate` |
| `{{SOCIAL_PROFILE_URL}}` (repeatable) | An external link to the organization's own profile (LinkedIn, X, …) present in the page's links | Omit `sameAs` entirely; never fabricate handles |

### article.json (`@type: Article`)

| Placeholder | Visible-content evidence | When absent |
| --- | --- | --- |
| `{{ARTICLE_HEADLINE}}` | The visible `<h1>` or article title | Do not generate Article |
| `{{AUTHOR_NAME}}` | A named author visible byline ("By …", author box, author page link) | Omit `author` — but the validator requires it, so an unnamed article gets no Article entity |
| `{{AUTHOR_PROFILE_URL}}` (repeatable) | The author's external profile links **present in the page's links**: Wikipedia, Wikidata, ORCID, LinkedIn. Copy the href as found; never construct or look up a profile | Omit `sameAs` on the Person |
| `{{DATE_PUBLISHED}}` | A visible published date (byline date, `article:published_time` meta as corroboration) | Omit `datePublished` (validator flags it incomplete — that is the honest signal that the page cannot support Article markup) |
| `{{DATE_MODIFIED}}` | A visible updated/modified date | Omit `dateModified` |
| `{{ARTICLE_IMAGE}}` | The article's lead image `src` (absolute) | Omit `image` |
| `{{PUBLISHER_NAME}}` / `{{PUBLISHER_URL}}` | The publishing site's name and URL shown on the page | Omit `publisher` |
| `{{ARTICLE_DESCRIPTION}}` | Meta description or the visible article summary | Omit `description` |

### product.json (`@type: Product`)

| Placeholder | Visible-content evidence | When absent |
| --- | --- | --- |
| `{{PRODUCT_NAME}}` | The product name shown on the page | Do not generate Product |
| `{{PRODUCT_IMAGE}}` | The product image `src` (absolute) | Omit `image` (validator requires it — no image, no Product entity) |
| `{{PRODUCT_DESCRIPTION}}` | The product description shown on the page | Omit `description` |
| `{{BRAND_NAME}}` | A brand name shown on the page or in the product data | Omit `brand` |
| `{{SKU}}` | An SKU/model number shown on the page | Omit `sku` |
| `{{PRICE}}` | A price displayed with the product | Omit the whole `offers` object — a Product without any offer evidence is not generated |
| `{{PRICE_CURRENCY}}` | The currency of that displayed price (ISO 4217 code; € → EUR, $ → USD only when the page states it) | Omit `offers` (price without a stated currency is not a valid Offer) |
| `{{OFFER_URL}}` | The product/offer page URL (canonical) | Omit `url` inside `offers` |
| `{{AVAILABILITY}}` | An availability statement ("In stock", "Discontinued") mapped to a schema.org availability URL | Omit `availability` |

Never add `aggregateRating` / `review` to this template: self-published
review markup is restricted (see `../../references/schema-rules.md`,
review-markup flag). When the page shows its own reviews, report the
restriction instead of marking them up.

### localbusiness.json (`@type: LocalBusiness`)

| Placeholder | Visible-content evidence | When absent |
| --- | --- | --- |
| `{{BUSINESS_NAME}}` | The business name shown on the page | Do not generate LocalBusiness |
| `{{SITE_URL}}` | The site's canonical URL | Omit `url` |
| `{{BUSINESS_IMAGE}}` | A business/store photo `src` (absolute) | Omit `image` |
| `{{BUSINESS_DESCRIPTION}}` | A description shown on the page | Omit `description` |
| `{{TELEPHONE}}` | A phone number shown on the page, as found | Omit `telephone` |
| `{{STREET_ADDRESS}}` … `{{ADDRESS_COUNTRY}}` (PostalAddress fields) | Each address component shown on the page — fill per component, omit per component | Omit the components that are not shown; `name` + at least one address component must be visible or the entity is not generated (validator requires `address`) |
| `{{LATITUDE}}` / `{{LONGITUDE}}` | Coordinates **explicitly shown** on the page (e.g. in an embedded map link) — never geocode from the address | Omit the whole `geo` object |
| `{{OPENING_HOURS}}` | Opening hours shown on the page | Omit `openingHours` |
| `{{SOCIAL_PROFILE_URL}}` (repeatable) | The business's own profile links present in the page's links | Omit `sameAs` |

Same review restriction as Product: no `aggregateRating` on self-published
content about the business itself.

### faq.json (`@type: FAQPage`)

| Placeholder | Visible-content evidence | When absent |
| --- | --- | --- |
| `{{QUESTION_TEXT}}` / `{{ANSWER_TEXT}}` | One entry per question **and** its answer as both visible on the page (FAQ accordion, Q&A section). Copy the question and the answer text as shown; the markup must restate visible content, never add to it | Skip that Q&A entry; with zero evidenced entries, do not generate FAQPage |

Repeat the `mainEntity` array entry per evidenced Q&A pair.

### softwareapplication.json (`@type: SoftwareApplication`)

| Placeholder | Visible-content evidence | When absent |
| --- | --- | --- |
| `{{APPLICATION_NAME}}` | The application name shown on the page | Do not generate SoftwareApplication |
| `{{APPLICATION_CATEGORY}}` | A category stated on the page (e.g. "Design tool") | Omit `applicationCategory` |
| `{{OPERATING_SYSTEM}}` | Supported platforms stated on the page | Omit `operatingSystem` |
| `{{APPLICATION_DESCRIPTION}}` | A description shown on the page | Omit `description` |
| `{{SITE_URL}}` | The product page URL (canonical) | Omit `url` |
| `{{DOWNLOAD_URL}}` | A download/install link shown on the page | Omit `downloadUrl` |
| `{{PRICE}}` / `{{PRICE_CURRENCY}}` / `{{OFFER_URL}}` | A stated price and currency (same rules as Product) | Omit the whole `offers` object — the validator then requires `description`, which the evidence table already covers; if neither `offers` nor `description` is evidenced, do not generate the entity |

### website.json (`@type: WebSite` + SearchAction)

| Placeholder | Visible-content evidence | When absent |
| --- | --- | --- |
| `{{SITE_NAME}}` | The site name shown (title, logo alt, footer) | Do not generate WebSite |
| `{{SITE_URL}}` | The site's canonical URL | Do not generate WebSite (validator requires `url`) |
| `{{SEARCH_URL_TEMPLATE}}` | **An on-site search that is observably functional**: a search form action, or a search-results URL pattern visible by following a search on the site (e.g. `/search?q=…`). The template must be a real URL pattern with the query placeholder, taken from that observed form action | Omit the whole `potentialAction` object — a SearchAction with an unverified URL template claims a site-search capability the page does not show |
| `{{SEARCH_QUERY_PARAM}}` | The query parameter name from that observed form action | Omit `potentialAction` |

## Cross-template rules

- **Visible content only.** A property backed by no visible evidence is
  omitted, never invented. This is the skill's core honesty contract —
  `../../references/schema-rules.md` defines it per property class.
- **`sameAs` is copied, never constructed.** Only profile URLs that appear
  as links on the fetched page (Wikipedia, Wikidata, ORCID, LinkedIn, and
  other social profiles) may enter a `sameAs` array.
- **Dates** normalize to ISO 8601 (`YYYY-MM-DD`), **prices** to plain
  numbers, **currencies** to ISO 4217 codes — normalization of format only,
  never of value.
- **Validation before write** is mandatory: every generated document passes
  `scripts/schema_validator.py` (all entities `valid`) before it is
  delivered or written into the page. See `../WORKFLOW.md` step 4.