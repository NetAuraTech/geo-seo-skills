# Site types — detection patterns and adapted checks

Reference for the `/seo-audit` workflow (site-type detection step). Detection is
**evidence-based**: every type decision cites observed signals from the
fetched pages (URLs, link text, headings, markup) — never a guess from
the domain name alone. When signals are mixed, report the primary type
(dominant pattern) plus secondary types.

This file ships zero statistics on purpose: detection patterns are
definitions of observable signals, not measured claims. If a future
addition needs a number, it must carry the source marker enforced by
`scripts/lint_stats.py` (format: URL, publication date, re-verification
status — see that script's docstring).

## Pattern table

Signals are read from `scripts/runner.py fetch_page.py` output: page
URLs and internal links, headings, meta, JSON-LD. "Probe pages" are the
URLs to check next (from the sitemap crawl) when the homepage
alone is ambiguous.

### SaaS

| Signal | Where to look |
| --- | --- |
| Pricing page | `/pricing`, `/plans`, `/prices` in the sitemap or internal links |
| Signup / trial CTA | "Sign up", "Start free trial", "Get started" links or buttons on the homepage |
| Feature-oriented product pages | Headings describing capabilities, integrations, use cases |
| Product schema absent; Organization/SoftwareApplication JSON-LD possible | `fetch_page.py` JSON-LD |
| Docs / changelog / blog sections | Sitemap URL patterns (`/docs/`, `/blog/`, `/changelog`) |

Detection: pricing page **and** a signup/trial CTA. A pricing page alone
(e.g. an agency publishing its rates) is not sufficient.

### Local business

| Signal | Where to look |
| --- | --- |
| Phone number | Homepage body text, header/footer |
| Physical address | Homepage footer, `/contact` page |
| LocalBusiness JSON-LD (or subtype) | `fetch_page.py` JSON-LD, @graph-flattened |
| Service-area or "near me" language | Headings, meta descriptions |
| Booking / appointment CTA | "Book now", "Request a quote", "Get a estimate" links |

Detection: phone **and** a physical address (or LocalBusiness markup).
A phone number alone (call center, support line) is not sufficient.

### E-commerce

| Signal | Where to look |
| --- | --- |
| Product pages | `/product/`, `/products/`, `/p/`, `/shop/` URL patterns in the sitemap |
| Product schema | JSON-LD `Product` / `Offer` entities |
| Cart / checkout links | "Add to cart", cart icon, `/cart`, `/checkout` |
| Price displayed on listing pages | Category page body text |
| Variant structure | Size/color selectors, variant URLs |

Detection: product-page URL patterns **or** Product JSON-LD. A catalog
that never sells online (price-on-request) still counts when Product
markup or product URLs dominate the sitemap.

### Publisher

| Signal | Where to look |
| --- | --- |
| Blog-centric structure | `/blog/`, article URLs dominating the sitemap |
| Article JSON-LD | `Article` / `BlogPosting` entities with authors |
| Author bylines and archives | Author pages, `/author/`, `/authors/` |
| Publication dates on listings | Headings/meta around article links |
| Categories / topics taxonomy | `/category/`, `/topic/`, `/tag/` URL patterns |

Detection: article URLs are the dominant sitemap segment **and**
bylines or Article markup are present. A company blog that is a small
section of a product site does not make the site a publisher.

### Agency

| Signal | Where to look |
| --- | --- |
| Services pages | `/services/`, service-oriented headings |
| Portfolio / case studies | `/work/`, `/portfolio/`, `/cases/`, `/clients/` |
| Team pages | `/team/`, `/about/` with people |
| Contact-first conversion | "Contact us", "Book a call", "Request a proposal" CTAs |
| No product self-sale | No pricing/signup product pattern, no checkout |

Detection: services **and** portfolio/case-study pages, with no SaaS or
e-commerce product pattern. Agencies with a strong blog skew
publisher-secondary — report both.

## Unclassified

When no pattern matches with sufficient evidence, report `unclassified`
and run the **universal checks only**. Say so in the report — do not
force a type to fit the check set.

## Adapted checks per type

Every site runs the universal set. Type-specific checks are **added**;
checks not applicable to a type are reported `not-applicable` (never
scored, never failed).

| Check | Universal | SaaS | Local | E-commerce | Publisher | Agency |
| --- | :-: | :-: | :-: | :-: | :-: | :-: |
| robots.txt / AI-crawler analysis | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Sitemap crawl + validation | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Canonical / meta robots / SSR-SPA detection | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Core Web Vitals when data available | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| E-E-A-T signals | ✓ | ✓ | ✓ | partial | ✓ | ✓ |
| Citability scoring | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Schema validation | ✓ | Organization / SoftwareApplication | LocalBusiness | Product / Offer / variants | Article / BlogPosting + author | Organization / Service |
| Pricing page + signup funnel checks | — | ✓ | — | — | — | — |
| NAP consistency + LocalBusiness coherence | — | — | ✓ | — | — | — |
| Product-page depth, variants, faceted-nav indexation | — | — | — | ✓ | — | — |
| Author freshness + topic-coverage depth | — | — | — | — | ✓ | — |
| Service-page specificity + case-study proof | — | — | — | — | — | ✓ |

Notes:

- **E-E-A-T on e-commerce** is "partial": product pages legitimately lack
  article-style bylines; the check runs but reports what is observable
  (brand identity, review-policy disclosure) without escalating to a
  trust verdict.
- **Schema expectations follow the type**: the schema-markup specialist
  validates the entity types the site type implies (table above), so a
  plumber is not audited for Product markup and a SaaS is not audited
  for LocalBusiness.
- **Faceted navigation** (e-commerce) is an indexation concern: filter
  URLs (`?color=red&size=m`) must not multiply indexable pages — checked
  in the seo-technical inline procedure.
- Adapted checks change **what is examined**, never **how honesty is
  applied**: unverified stays unverified, scores stay labeled heuristics,
  and the overall score is omitted when required checks are unverified —
  for every site type equally.