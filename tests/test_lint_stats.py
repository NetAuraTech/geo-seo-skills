"""Tests for scripts/lint_stats.py — the honesty-contract stats lint.

The lint scans skills/*/references/*.md and fails (non-zero exit) when a
statistic-looking number appears without an adjacent source marker:

    [source: <url>, <YYYY-MM-DD>, <status>]

Statuses: verified | not-re-verified.

What is NOT a statistic (false positives to avoid): version numbers
(e.g. "GPTBot/1.4", "HTTP/1.1"), dates, HTTP status codes, user-agent
version segments.
"""

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
LINT_SCRIPT = REPO_ROOT / "scripts" / "lint_stats.py"


def run_lint(tmp_path: Path, files: dict[str, str]) -> subprocess.CompletedProcess:
    """Write `files` into skills/<name>/references/ of a throwaway repo and lint it."""
    for rel, content in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(LINT_SCRIPT), str(tmp_path)],
        capture_output=True,
        text=True,
    )


def test_sourced_number_passes(tmp_path):
    """Positive case: a statistic with URL + date + verified status passes."""
    result = run_lint(
        tmp_path,
        {
            "skills/ai-crawlers/references/bots.md": (
                "# Bots\n\n"
                "OpenAI states robots.txt changes can take ~24 hours to take effect "
                "[source: https://platform.openai.com/docs/bots, 2026-12-17, verified].\n"
            )
        },
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_unsourced_number_fails(tmp_path):
    """Negative case: a statistic-looking number with no marker fails the lint."""
    result = run_lint(
        tmp_path,
        {
            "skills/ai-crawlers/references/bots.md": (
                "# Bots\n\n"
                "Around 78% of AI answers cite fewer than five sources.\n"
            )
        },
    )
    assert result.returncode != 0, result.stdout + result.stderr
    assert "lint_stats" in (result.stdout + result.stderr).lower() or "source" in (
        result.stdout + result.stderr
    ).lower()


def test_version_numbers_are_not_statistics(tmp_path):
    """False-positive case: user-agent version numbers, HTTP versions, and
    dates are not statistics and must not fail the lint."""
    result = run_lint(
        tmp_path,
        {
            "skills/ai-crawlers/references/bots.md": (
                "# Bots\n\n"
                "User agent example: `Mozilla/5.0 (compatible; OAI-SearchBot/1.4; "
                "+https://openai.com/searchbot)`\n\n"
                "Legacy agent string: CCBot/1.0 (+https://commoncrawl.org/bot.html). "
                "Crawlers support HTTP/1.1 and HTTP/2.\n\n"
                "Verified 2026-12-17 against the operator docs.\n"
            )
        },
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_marker_with_not_re_verified_status_passes(tmp_path):
    """A statistic marked not-re-verified still passes: the marker is the
    contract, not a claim of freshness."""
    result = run_lint(
        tmp_path,
        {
            "skills/ai-crawlers/references/bots.md": (
                "# Bots\n\n"
                "In 2023, 62% of pages blocked GPTBot "
                "[source: https://example.com/report, 2024-01-15, not-re-verified].\n"
            )
        },
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_marker_missing_date_fails(tmp_path):
    """A marker without a publication date is not a valid marker."""
    result = run_lint(
        tmp_path,
        {
            "skills/ai-crawlers/references/bots.md": (
                "# Bots\n\n"
                "Around 51% of sites block AI crawlers "
                "[source: https://example.com/report, verified].\n"
            )
        },
    )
    assert result.returncode != 0, result.stdout + result.stderr


def test_repo_references_pass_lint():
    """The repository's own reference files must pass the lint as shipped."""
    result = subprocess.run(
        [sys.executable, str(LINT_SCRIPT), str(REPO_ROOT)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr