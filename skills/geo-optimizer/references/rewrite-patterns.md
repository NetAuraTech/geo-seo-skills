# GEO rewrite patterns — definitions, priority order, fabrication gate

Definitions for the `/geo-optimizer` **optimize** workflow. This reference
is definitional on purpose: it states what each rewrite pattern is, what
counts as verified evidence, and what the gate refuses. Every statistic
quoted inside this file carries the source marker enforced by
`scripts/lint_stats.py` (format: `[source: <url>, <YYYY-MM-DD>,
<verified|not-re-verified>]`); a third-party number that cannot meet this
bar does not appear here at all.

The patterns are ordered. Priority order is part of the contract: apply
pattern one before pattern two, and fluency (pattern five) last. A pattern
whose evidence cannot be verified is **skipped, not faked** — shipping
with zero added statistics is a valid outcome; shipping an invented one is
a refusal-grade violation.

## Pattern one — Front-load the answer

**Definition:** the first sentence of a section (or page) states the direct
answer to the question the section addresses, self-contained (a reader —
or a model — quoting only that sentence gets a complete answer).

**Observation:** rewrite moves the answer sentence to the first position;
the original position's context is kept after it. No meaning change.

**Anti-pattern it kills:** answer buried under throat-clearing ("In this
article we will explore…"), long preambles, question-restating intros.

**What it does not prove:** that engines will cite the passage — it is a
readability/citability *readiness* property, never a citation probability.

## Pattern two — Statistics addition

**Definition:** a numeric claim is added to a passage **only when the
number comes from a real, locatable source** whose publication actually
contains the number, verified before delivery.

**Marker (mandatory, per `lint_stats.py`):** every shipped number is
followed by `[source: <url>, <YYYY-MM-DD>, <verified|not-re-verified>]`.
`verified` = the source was fetched and the number confirmed in it.
`not-re-verified` = the source is real and located but its figures were
not re-checked (paywall, print-only) — the marker still ships.

**Zero-add rule:** a passage that gets no verifiable stat ships unchanged
on this axis. An unfillable pattern is a non-event.

**Refusal-grade violations:** inventing a plausible number; rounding a
real number into a different claim; "studies show" with no located study;
recycling a number found in an unrelated context.

## Pattern three — Quotation addition

**Definition:** a quotation is added **only when all three are real and
verified**: a real person (named, with a findable affiliation/role), a real
publication, and wording that matches the located source exactly.

**Marker:** same format as pattern two, pointing at the quotation's
original publication.

**Zero-add rule:** identical to pattern two. No real quote found → no
quote added.

**Refusal-grade violations:** inventing an expert quote; paraphrasing a
real person's views and presenting them as their words; quoting an
anonymous "expert"; attributing a quote to a publication that never ran
it.

## Pattern four — Citation addition

**Definition:** prose carries at least one real citation per 500-word
block of prose (stated as a heuristic, see below).

**Heuristic label (mandatory):** the 500-word-per-citation guideline is
**this skill's heuristic for prioritizing citations, not a measured
threshold** — no repo measurement or external study backs that exact
figure, and it is never presented as one, never as a citation-probability
rule. When the report states the guideline, it states the label with it.

**Citation = real publication.** A citation that cannot be located is not
a citation; it is reframed or dropped by the gate.

## Pattern five — Fluency optimization

**Definition:** last-pass editing — trim filler, remove keyword stuffing,
tighten sentences, preserve the author's voice, terminology, and claim
meanings.

**Hard rules:**

- **No keyword stuffing.** Never repeat a target keyword beyond natural
  use; never add terms the source content does not support; never produce
  hidden text or machine-reading artifacts. (The GEO literature this
  skill's methodology follows — the Princeton GEO study — reports that
  stuffing-style manipulations can *hurt* extraction; this skill treats
  stuffing as a failed rewrite regardless of any external number.)
- **No filler intros.** "In today's rapidly evolving landscape" and its
  family are removed; the replacement is the front-loaded answer sentence
  (pattern one), not a thesaurus swap. (Same reasoning: the filler-detection
  markers in
  `scripts/citability_scorer.py` flag these phrases — the rewrite must
  clear the flag by removing the filler, not by rephrasing it.)
- **No meaning drift.** Fluency edits never change what a claim asserts.

## Vague directional statements

Phrases like "growing rapidly", "increasingly popular", "widely adopted",
"many experts believe" are **vague directional statements**. They ship in
exactly one of three forms:

1. **Sourced** — replaced by a real statistic that passed the gate
   (pattern two), or kept only with a located, named source that actually
   supports the direction.
2. **Reframed** — restated at a level the evidence supports: anchored to a
   parent category, or explicitly presented as the site's own first-party
   analysis **when such analysis genuinely exists** (a reframed claim is
   never a fabricated measurement wearing a first-party costume).
3. **Dropped** — when neither of the above applies.

A vague directional statement without a source never ships.

## The anti-fabrication gate — decision table

Runs on every number, quotation, citation, and named source in the output
(including ones inherited from the input), before any delivery.

| Input evidence | Verification result | Gate action |
| --- | --- | --- |
| Stat with a locatable source that contains the number | verified | Ship, marker `verified` |
| Stat with a real source that could not be re-checked (paywall etc.) | located, not re-verified | Ship **only** with marker `not-re-verified` |
| Stat with no source, or a source that does not contain the number | unsupportable | Reframe (parent category / genuine first-party analysis) or drop; report it |
| Quote with real person + real publication + matching wording | verified | Ship, marker `verified` |
| Quote missing any of the three | unsupportable | Reframe (paraphrase attributed to the real, located source only if that source supports it) or drop; report it |
| Citation that cannot be located | unsupportable | Drop; report it |
| Vague directional statement | — | Source it, reframe it, or drop it (see above) |
| **Fabrication already in the audited input** (evidence that claims to exist and does not) | detected | **Total refusal**: report the refusal + quoted evidence, produce no rewrite |

Fabrication vs. weakness: **fabrication** is evidence that claims to exist
(a named study, a fake quote, numbers attributed to a source that does not
contain them) — detected in the input, it triggers total refusal.
**Weakness** is absent or unsupported evidence (an unsourced but plausible
claim, vague language) — handled by reframe/drop inside the gate, never by
refusal.

## Statistics markers in this reference

Numbers that are definitions of this skill's own rules (the priority-order
positions, the citation-density guideline) are not third-party statistics; the
guideline's heuristic label is mandatory wherever it appears. Any
third-party statistic added to this file in the future must carry the
`[source: …]` marker — enforced mechanically by
`python scripts/lint_stats.py`.