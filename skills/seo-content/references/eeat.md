# E-E-A-T checklist — factual signal definitions

E-E-A-T = **E**xperience, **E**xpertise, **A**uthoritativeness,
**T**rustworthiness. This reference defines the *observable signals* the
`/seo-content` workflow reports on. Two rules govern everything here:

1. **Signals are facts, not scores.** The workflow reports what is present
   or absent on the page ("author named, credentials listed, no experience
   markers"). It never computes an "E-E-A-T score" or a "trust score" — no
   measured model for this exists, and inventing one would violate the
   repo's honesty contract (see the spec issue in the repo tracker).
2. **This file ships zero statistics on purpose.** The honest way to write
   it is definitional: what each signal is, how to observe it, what it does
   and does not prove. If a future addition needs a number, it must carry
   the source marker enforced by `scripts/lint_stats.py` (format: URL,
   publication date, re-verification status — see that script's docstring).

## Signal vocabulary

| Signal | Definition | How to observe it on the page |
| --- | --- | --- |
| Author present | A named person is credited as the page's author. | Byline, author link, `article:author` meta, JSON-LD `author` entity. |
| Author credentials | The author's relevant qualifications or role are stated. | Bio block, credential strings (degrees, job title, certifications), author page listing their work. |
| First-party experience | Evidence the author or site personally encountered the subject. | Experience markers: "we tested", "in our experience", "we used this for months", original photos/screenshots, first-person account of direct use. |
| Methodology disclosed | How the page's conclusions were reached is explained. | A methods section, stated criteria, described test setup, data sources named. |
| Last-updated date | A visible date the content was published or changed. | "Updated on …", `article:modified_time`, JSON-LD `dateModified`. |
| Volatile facts | Claims whose truth decays with time: prices, product features, version numbers, availability, regulations. | Price/plan lists, feature tables, "current as of" claims. |

## Reporting rules

### Author and credentials

- Report presence/absence factually: "author named (Jane Doe), credentials
  stated (registered nurse, years of geriatric care experience)" or "no
  author identified".
- An absent author is a **finding**, not a verdict: it means the trust
  signal is missing, never that the content is false.
- Do not escalate "no author" into any trust assessment beyond the facts.
  A site can be trustworthy without a byline and untrustworthy with one.

### First-party experience

- Look for markers of direct experience, quoted as found: "we tested",
  "in our experience", "when I called support". Report each marker found,
  with its location (section/heading).
- Markers are signals of *claimed* experience. Report the claim; do not
  verify it and do not discount it — verification is outside this skill's
  evidence base.

### Methodology

- Report whether a methods/criteria disclosure exists and what it covers.
- "We ranked these tools" with no stated criteria is reported as
  methodology **not disclosed**; the ranking itself is not judged.

### Freshness — the anti-date-gaming rule

Freshness is evaluated **only** as the conjunction of two facts:

1. A visible date exists (published/updated), and
2. Volatile facts on the page were rechecked recently — which is observable
   only when the page shows recheck evidence (e.g. "prices verified on
   <date>", "features as of <release>") or when the auditor rechecks them
   against the live product during the audit.

**A simple date update without substantive change is never rewarded.**
Bumping "Updated on" to today while the prices, features, and claims inside
are stale is *not* a freshness signal — it is a candidate integrity finding.
When the audit can compare (previous snapshot, or volatile claims that
contradict current reality), report the mismatch as a finding. Never report
a recent date alone as "fresh content".

### Thin content

- Threshold: fewer than the word-count threshold defined in the workflow
  (three hundred words of substantive body text), **or** no unique value
  (the page restates what exists elsewhere without adding information the
  visitor cannot get elsewhere).
- The word count is a trigger for the *no unique value* judgment, never the
  judgment itself: a short page can carry unique value (a definitive
  statement, a tool, a calculator); a long page can be pure filler.
- Report the measured word count (it is a measurement of this page, not a
  sourced statistic) and the unique-value judgment with its evidence.

### Topic coverage and cannibalization

- A **topic cluster** is a set of pages on one site covering one subject at
  different depths (pillar + subpages). Identify clusters from titles,
  headings, and internal links.
- **Cannibalization** is detected only when multiple pages are available to
  compare: two or more pages targeting the same query/intent without clear
  role separation. On a single page, report "cannibalization: not
  evaluable" — never guess.
- Cannibalization is a structural observation (two pages compete), not a
  quality verdict on either page.