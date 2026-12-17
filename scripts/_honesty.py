"""_honesty.py — the repo's honesty contract, implemented once.

Spec #1 (non-negotiable property): the overall score is OMITTED when required
checks are unverified — it is never estimated. The rule is small, but it is
the contract itself, so it lives here — in exactly one place (ticket #73) —
instead of being re-derived in every report script:

  * ``render_report.py`` applies it to the audit ``scores`` mapping when it
    renders the Markdown report (the omission section and its explanation).
  * ``baseline_manager.py`` applies it to stored runs when it reports the
    month-over-month score change (an omitted period makes the delta
    "omitted", never a number).
  * ``report_generator.py`` decides its cover badge from the same decision
    function (``score_omission`` on its metadata mapping, where an absent
    ``geo_score`` is the same state as an absent overall score) — it consumes
    the rendered Markdown, where the renderer already applied the rule, so
    it never re-derives the unverified-checks evidence.

Presentation stays with each script — the Markdown section, the HTML badge,
and the delta note phrase the omission differently by design. What is shared
is the decision, and the decision is this module's.

This module is stdlib-only (it imports nothing).
"""

# Why score_omission() may omit the score.
OMISSION_UNVERIFIED = "required_unverified"
"""At least one required check is unverified (scores.required_unverified)."""

OMISSION_ABSENT = "overall_absent"
"""No overall score was produced (scores.overall absent)."""


def score_omission(scores):
    """Apply the score-omission rule to an audit's ``scores`` mapping.

    Returns ``(score, reason)``:

    * ``(None, OMISSION_UNVERIFIED)`` — ``scores.required_unverified`` is
      non-empty: required checks are unverified, so the score is omitted and
      never estimated.
    * ``(None, OMISSION_ABSENT)`` — ``scores.overall`` is absent: there is no
      score to report, and none is estimated.
    * ``(overall, None)`` — every required check is verified and an overall
      score exists. ``overall`` is returned exactly as stored.

    The raw pass-through is deliberate. ``render_report.py`` renders whatever
    the audit carries, while ``baseline_manager.py`` additionally requires a
    numeric score (a non-numeric ``overall`` is not a score there). The two
    call sites differ on purpose; the difference is documented, not unified
    (ticket #73).
    """
    scores = scores or {}
    unverified = scores.get("required_unverified") or []
    if unverified:
        return None, OMISSION_UNVERIFIED
    overall = scores.get("overall")
    if overall is None:
        return None, OMISSION_ABSENT
    return overall, None