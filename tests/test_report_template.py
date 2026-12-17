"""Golden tests for the client-ready Markdown report (spec seam #3: report golden tests).

The renderer is tested as a CLI (the scripts seam): an audit findings JSON in,
rendered Markdown out. The rendered output for the full-audit fixture is
compared against a committed snapshot in tests/golden/ — no diff allowed.
The unverified fixture asserts the honesty contract: the overall score is
omitted when required checks are unverified.
"""

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
RENDER = REPO_ROOT / "scripts" / "render_report.py"
FIXTURES = REPO_ROOT / "tests" / "fixtures"
GOLDEN = REPO_ROOT / "tests" / "golden"


def render(fixture_name):
    """Invoke the renderer as a script and return the rendered Markdown."""
    result = subprocess.run(
        [sys.executable, str(RENDER), str(FIXTURES / fixture_name)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


def test_full_audit_matches_golden_snapshot():
    """The rendered report for the full-audit fixture matches the committed snapshot."""
    rendered = render("audit_sample.json")
    expected = (GOLDEN / "report_sample.md").read_text(encoding="utf-8")
    assert rendered == expected, "rendered report differs from the golden snapshot"


def test_rendered_report_has_no_leftover_placeholders():
    """Every template placeholder is resolved in the rendered report."""
    rendered = render("audit_sample.json")
    assert "{{" not in rendered, "unresolved template placeholder remains"
    assert "}}" not in rendered, "unresolved template placeholder remains"


def test_full_audit_report_covers_all_severity_levels():
    """The full-audit report shows findings at all four severity levels."""
    rendered = render("audit_sample.json")
    for severity in ("Critical", "High", "Medium", "Low"):
        assert f"### {severity}" in rendered, f"severity section '{severity}' missing"
    assert "F-001" in rendered
    assert "F-004" in rendered


def test_unverified_required_check_omits_overall_score():
    """Honesty contract: a required check marked unverified omits the overall score."""
    rendered = render("audit_unverified.json")
    assert "## Overall score" in rendered, "overall score section missing"
    lowered = rendered.lower()
    assert "omitted" in lowered, "report does not state the score was omitted"
    assert "unverified" in lowered, "report does not explain why the score is omitted"
    # The overall score value (72) must not appear anywhere in the report.
    assert "72" not in rendered, "overall score leaked into the report"
    # The unverified checks themselves are listed for transparency.
    assert "Server-side rendering status" in rendered