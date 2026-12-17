"""Unit tests for the shared score-omission rule (scripts/_honesty.py, #73).

The honesty contract — the overall score is OMITTED when required checks are
unverified, never estimated — is implemented once in scripts/_honesty.py and
consumed by the report scripts. These tests pin the rule per state (complete
scores / one required check unverified / overall absent / both), the
documented call-site difference on non-numeric scores, and the way the
renderer phrases each state.
"""

from scripts._honesty import (
    OMISSION_ABSENT,
    OMISSION_UNVERIFIED,
    score_omission,
)
from scripts.baseline_manager import overall_score
from scripts.render_report import render_score_section
from scripts.report_generator import render_cover_html


# ---------------------------------------------------------------------------
# The rule itself, one test per state
# ---------------------------------------------------------------------------


def test_complete_scores_report_the_score():
    """All required checks verified and an overall score exists: report it."""
    assert score_omission({"heuristic": True, "overall": 72}) == (72, None)


def test_one_required_check_unverified_omits_the_score():
    """One unverified required check omits the score, even with a number."""
    score, reason = score_omission(
        {
            "overall": 72,
            "required_unverified": ["Server-side rendering status — unverified"],
        }
    )
    assert score is None
    assert reason == OMISSION_UNVERIFIED


def test_absent_overall_omits_the_score():
    """No overall score: omission, never estimation."""
    assert score_omission({"heuristic": True}) == (None, OMISSION_ABSENT)


def test_both_unverified_and_absent_omits_the_score():
    """Unverified checks and no overall score: omission (unverified reason)."""
    score, reason = score_omission({"required_unverified": ["CWV — unverified"]})
    assert score is None
    assert reason == OMISSION_UNVERIFIED


def test_missing_or_empty_scores_mapping_omits():
    """A None or empty scores mapping is omission, never an error."""
    assert score_omission(None) == (None, OMISSION_ABSENT)
    assert score_omission({}) == (None, OMISSION_ABSENT)


def test_empty_unverified_list_does_not_omit():
    """An empty required_unverified list does not trigger omission."""
    assert score_omission({"overall": 72, "required_unverified": []}) == (72, None)


def test_zero_and_float_scores_are_reported():
    """0 and fractional scores are real scores, not omission triggers."""
    assert score_omission({"overall": 0}) == (0, None)
    assert score_omission({"overall": 71.5}) == (71.5, None)


# ---------------------------------------------------------------------------
# The documented call-site difference (#73): a non-numeric overall
# ---------------------------------------------------------------------------


def test_rule_passes_non_numeric_overall_through():
    """The shared rule returns `overall` as stored; it does not type-check."""
    assert score_omission({"overall": "72"}) == ("72", None)


def test_baseline_manager_rejects_non_numeric_overall():
    """baseline_manager.overall_score additionally rejects a non-numeric score."""
    assert overall_score({"scores": {"overall": 72}}) == 72
    assert overall_score({"scores": {"overall": "72"}}) is None
    assert (
        overall_score({"scores": {"required_unverified": ["x"], "overall": 72}})
        is None
    )
    assert overall_score({"scores": {}}) is None


def test_render_report_renders_non_numeric_overall():
    """render_report.py renders whatever the audit carries (the other side of
    the documented difference): a non-numeric overall is not rejected."""
    section = render_score_section({"overall": "72"})
    assert "**72/100**" in section
    assert "Omitted" not in section


# ---------------------------------------------------------------------------
# The rule as the renderer phrases it
# ---------------------------------------------------------------------------


def test_render_score_section_per_state():
    """The omission section is phrased per state, with the checks listed."""
    # Complete: the score is shown, labeled as a heuristic.
    complete = render_score_section({"overall": 72})
    assert "**72/100**" in complete
    assert "Omitted" not in complete

    # One required check unverified: omitted, and the check is listed.
    unverified = render_score_section(
        {"overall": 72, "required_unverified": ["Server-side rendering status"]}
    )
    assert "Omitted" in unverified
    assert "- Server-side rendering status" in unverified
    assert "72/100" not in unverified

    # Overall absent: omitted, with the "no score produced" line.
    absent = render_score_section({})
    assert "Omitted" in absent
    assert "No overall score was produced for this audit." in absent


# ---------------------------------------------------------------------------
# The rule as the HTML cover phrases it (report_generator.py)
# ---------------------------------------------------------------------------


def _cover_metadata(geo_score):
    return {
        "brand": "geo-seo-skills",
        "domain": "example.com",
        "date": "2026-12-17",
        "geo_score": geo_score,
        "score_omitted": geo_score is None,
        "title": "Audit Report: example.com",
    }


def test_cover_badge_per_state():
    """The cover badge follows the shared rule: score or omission, never an
    estimate (report_generator.py consumes the renderer's decision)."""
    # Complete: the numeric badge is shown, labeled as a heuristic.
    complete = render_cover_html(_cover_metadata(72))
    assert "72/100" in complete
    assert "score-badge-omitted" not in complete

    # Omitted: the neutral badge, no number anywhere in the badge.
    omitted = render_cover_html(_cover_metadata(None))
    assert "score-badge-omitted" in omitted
    assert "Score omitted" in omitted
    assert "/100" not in omitted