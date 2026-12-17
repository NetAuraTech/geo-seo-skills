"""Tests for the PDF + HTML report generator (spec seam: report golden tests).

The generator is tested as a CLI (the scripts seam): a rendered Markdown
report in, an HTML file out (and a PDF file when pandoc + headless Chrome are
available — that test is skipped otherwise, per the graceful-fallback
contract). Inputs are the committed fixtures: the golden Markdown report and
the audit JSONs behind it (rendered through render_report.py first).
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
GENERATOR = REPO_ROOT / "scripts" / "report_generator.py"
RENDER = REPO_ROOT / "scripts" / "render_report.py"
GOLDEN = REPO_ROOT / "tests" / "golden"
FIXTURES = REPO_ROOT / "tests" / "fixtures"

PDF_TOOLS_AVAILABLE = (
    shutil.which("pandoc") is not None
    and any(
        shutil.which(name)
        for name in (
            "google-chrome",
            "google-chrome-stable",
            "chromium",
            "chromium-browser",
            "chrome",
        )
    )
)


def run_generator(*args, cwd=REPO_ROOT):
    """Invoke the generator as a script and return the CompletedProcess."""
    return subprocess.run(
        [sys.executable, str(GENERATOR), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
    )


def run_renderer(*args, cwd=REPO_ROOT):
    """Invoke render_report.py as a script and return the CompletedProcess."""
    return subprocess.run(
        [sys.executable, str(RENDER), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
    )


@pytest.fixture()
def golden_report(tmp_path):
    """Copy the golden Markdown report into a temp dir and generate from it."""
    report = tmp_path / "report_sample.md"
    report.write_text((GOLDEN / "report_sample.md").read_text(encoding="utf-8"), encoding="utf-8")
    result = run_generator(str(report))
    assert result.returncode == 0, result.stderr
    return tmp_path, result


# ---------------------------------------------------------------------------
# Metadata extraction
# ---------------------------------------------------------------------------


def test_metadata_extraction_from_golden_report():
    """Brand/site, domain, date, and geo score are extracted from the Markdown."""
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    try:
        import report_generator
    finally:
        sys.path.remove(str(REPO_ROOT / "scripts"))

    markdown = (GOLDEN / "report_sample.md").read_text(encoding="utf-8")
    metadata = report_generator.extract_metadata(markdown)
    assert metadata["brand"] == "geo-seo-skills"
    assert metadata["domain"] == "example.com"
    assert metadata["date"] == "2026-12-17"
    assert metadata["geo_score"] == 72
    assert metadata["score_omitted"] is False
    assert "example.com" in metadata["title"]


def test_metadata_extraction_omitted_score(tmp_path):
    """Honesty contract: an omitted overall score yields no geo_score.

    The unverified fixture renders a report whose overall score section says
    "Omitted" — the generator must extract geo_score=None and score_omitted
    True, never a fabricated number.
    """
    rendered = run_renderer(str(FIXTURES / "audit_unverified.json"))
    assert rendered.returncode == 0, rendered.stderr
    report = tmp_path / "unverified.md"
    report.write_text(rendered.stdout, encoding="utf-8")

    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    try:
        import report_generator
    finally:
        sys.path.remove(str(REPO_ROOT / "scripts"))

    metadata = report_generator.extract_metadata(rendered.stdout)
    assert metadata["geo_score"] is None
    assert metadata["score_omitted"] is True
    assert metadata["domain"] == "example.com"
    assert metadata["date"] == "2026-12-17"


def test_metadata_extraction_never_estimates_from_other_numbers(tmp_path):
    """A stray score-looking number outside the score section is ignored."""
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    try:
        import report_generator
    finally:
        sys.path.remove(str(REPO_ROOT / "scripts"))

    markdown = "# Audit Report: example.com\n\n**Audit date:** 2026-01-01\n\n" "## Findings\n\nNo issues — see **99/100** elsewhere.\n"
    metadata = report_generator.extract_metadata(markdown)
    assert metadata["geo_score"] is None
    assert metadata["score_omitted"] is True


# ---------------------------------------------------------------------------
# HTML generation
# ---------------------------------------------------------------------------


def test_html_generates_from_golden_report(golden_report):
    """The HTML report is generated from the golden Markdown report."""
    tmp_path, result = golden_report
    html_path = tmp_path / "report_sample.html"
    assert html_path.is_file(), f"HTML not written; stdout: {result.stdout}"
    document = html_path.read_text(encoding="utf-8")
    assert "<!DOCTYPE html>" in document
    assert "example.com" in document
    assert "2026-12-17" in document
    # Cover page: navy gradient + score badge with the extracted score.
    assert "cover" in document
    assert "72/100" in document
    assert "score-badge" in document
    # Inline CSS: the stylesheet is embedded, not linked.
    assert "<style>" in document
    assert "linear-gradient" in document


def test_html_has_color_coded_scores_and_bands(golden_report):
    """Scores carry a color band class; all five bands are defined."""
    tmp_path, _ = golden_report
    document = (tmp_path / "report_sample.html").read_text(encoding="utf-8")
    # 72 lands in the amber band (60-74).
    assert "score-badge-amber" in document
    for band in ("green", "blue", "amber", "orange", "red"):
        assert f"score-badge-{band}" in document


def test_html_has_callout_blocks_for_critical_and_high(golden_report):
    """Critical/high findings sections become callout blocks."""
    tmp_path, _ = golden_report
    document = (tmp_path / "report_sample.html").read_text(encoding="utf-8")
    assert "callout-critical" in document
    assert "callout-high" in document
    assert "F-001" in document
    assert "F-002" in document


def test_html_has_page_breaks_per_section(golden_report):
    """Every H2 section starts a new page (page-break CSS)."""
    tmp_path, _ = golden_report
    document = (tmp_path / "report_sample.html").read_text(encoding="utf-8")
    assert "page-break-before: always" in document or "break-before: page" in document
    assert document.count("<section") >= 4  # score, categories, findings, plan


def test_html_omitted_score_badge(tmp_path):
    """Honesty contract: omitted score -> neutral 'Score omitted' badge."""
    rendered = run_renderer(str(FIXTURES / "audit_unverified.json"))
    assert rendered.returncode == 0, rendered.stderr
    report = tmp_path / "unverified.md"
    report.write_text(rendered.stdout, encoding="utf-8")
    result = run_generator(str(report))
    assert result.returncode == 0, result.stderr
    document = (tmp_path / "unverified.html").read_text(encoding="utf-8")
    assert "score-badge-omitted" in document
    assert "Score omitted" in document
    # The omitted score must not leak onto the cover as a number.
    assert "72/100" not in document


def test_html_no_leftover_placeholders(golden_report):
    """No template placeholder survives into the generated HTML."""
    tmp_path, _ = golden_report
    document = (tmp_path / "report_sample.html").read_text(encoding="utf-8")
    assert "{{" not in document
    assert "}}" not in document


def test_html_written_to_out_dir(tmp_path):
    """--out-dir redirects the generated files."""
    report = tmp_path / "in" / "report.md"
    report.parent.mkdir()
    report.write_text((GOLDEN / "report_sample.md").read_text(encoding="utf-8"), encoding="utf-8")
    out_dir = tmp_path / "out"
    result = run_generator(str(report), "--out-dir", str(out_dir))
    assert result.returncode == 0, result.stderr
    assert (out_dir / "report.html").is_file()


# ---------------------------------------------------------------------------
# PDF generation (skipped unless pandoc + Chrome are present)
# ---------------------------------------------------------------------------


@pytest.mark.skipif(
    not PDF_TOOLS_AVAILABLE,
    reason="PDF test requires pandoc + headless Chrome (graceful fallback otherwise)",
)
def test_pdf_generates_when_tools_available(tmp_path):
    """With pandoc + Chrome present, the PDF file is produced."""
    report = tmp_path / "report.md"
    report.write_text((GOLDEN / "report_sample.md").read_text(encoding="utf-8"), encoding="utf-8")
    result = run_generator(str(report))
    assert result.returncode == 0, result.stderr
    pdf_path = tmp_path / "report.pdf"
    assert pdf_path.is_file(), f"PDF not written; stdout: {result.stdout}"
    assert pdf_path.stat().st_size > 0
    assert pdf_path.read_bytes()[:4] == b"%PDF"


def test_graceful_fallback_message_without_tools(tmp_path, monkeypatch):
    """Without pandoc/Chrome: styled HTML only + the clear fallback message."""
    # Force the probe to see no tools, whatever the host has.
    monkeypatch.setattr(shutil, "which", lambda name: None)
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    try:
        import report_generator

        report = tmp_path / "report.md"
        report.write_text(
            (GOLDEN / "report_sample.md").read_text(encoding="utf-8"), encoding="utf-8"
        )
        code = report_generator.main([str(report)])
        assert code == 0
        assert (tmp_path / "report.html").is_file()
        assert not (tmp_path / "report.pdf").exists()
        assert not report_generator.pdf_available()
    finally:
        sys.path.remove(str(REPO_ROOT / "scripts"))


def test_no_pdf_flag_skips_pdf(tmp_path):
    """--no-pdf skips PDF generation even when the tools are available."""
    report = tmp_path / "report.md"
    report.write_text((GOLDEN / "report_sample.md").read_text(encoding="utf-8"), encoding="utf-8")
    result = run_generator(str(report), "--no-pdf")
    assert result.returncode == 0, result.stderr
    assert "--no-pdf" in result.stdout
    assert not (tmp_path / "report.pdf").exists()