"""E2E smoke test: full audit pipeline on the local fixture site (ticket #37).

Exercises the entire seo-audit workflow programmatically — the script chain
that the markdown skill orchestrates:

    fetch_page.py  →  robots_analyzer.py  →  citability_scorer.py
                  →  sitemap_crawler.py
                  →  (build audit JSON from the run's real output)
                  →  render_report.py  →  report_generator.py (HTML; PDF when
                                           pandoc + headless Chrome present)

Against the local fixture site (tests/server.py, no external network):
the fixture server is the session-scoped `fixture_server` fixture from
tests/conftest.py — this test never fetches anything off 127.0.0.1.

What it verifies (acceptance criteria of ticket #37):
  * the pipeline runs end-to-end against the fixture site over HTTP;
  * the three deliverables are produced: Markdown report, styled HTML,
    and (when pandoc + Chrome are available) a PDF — skipped otherwise,
    matching report_generator.py's graceful-fallback contract;
  * every score in the audit JSON is a plausible 0-100 integer (no NaN,
    no None leaking into the rendered output);
  * the rendered Markdown and HTML contain no leftover `{{PLACEHOLDER}}`;
  * the honesty contract holds: unverified checks (robots.txt missing on
    the fixture site, CWV not run) are recorded as `required_unverified`,
    which makes the renderer omit the overall score rather than estimate it.

Run locally:
    pytest tests/test_e2e_audit.py -v            # with the rest of the suite
    pytest tests/test_e2e_audit.py -v -m optional   # explicit marker filter

The test is marked `@pytest.mark.optional` so CI can deselect it
(`pytest -m "not optional"`) until the fixture site stabilizes.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = REPO_ROOT / "scripts"

pytestmark = pytest.mark.optional

# PDF generation needs pandoc + headless Chrome; absent → the generator's
# documented graceful fallback (styled HTML only). Same probe as
# tests/test_report_generator.py.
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


def run_script(name: str, *args: str) -> dict:
    """Run a repo script as a subprocess and parse its JSON stdout.

    Returns the parsed JSON plus the exit code (some scripts signal honest
    outcomes with non-zero codes: robots_analyzer returns 2 when robots.txt
    is missing — a 404 is a valid audit input, not a crash).
    """
    completed = subprocess.run(
        [sys.executable, str(SCRIPTS / name), *args],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert completed.stdout.strip(), f"{name} produced no stdout: {completed.stderr}"
    return {
        "exit": completed.returncode,
        "data": json.loads(completed.stdout),
        "stderr": completed.stderr,
    }


def build_audit_json(fixture_url: str, run: dict) -> dict:
    """Assemble the audit JSON (shape: templates/report/README.md) from the
    real script outputs of this run. Values are derived from the fixture —
    never copied from the sample fixtures."""
    fetch = run["fetch"]["data"]
    robots = run["robots"]["data"]
    citability = run["citability"]["data"]
    crawl = run["crawl"]["data"]

    site = fixture_url.split("://", 1)[1]
    audit_date = "2026-12-17"

    # --- scores, all derived from this run -------------------------------
    # AI crawler access: robots.txt was not served (404) — every bot status
    # is honest "unverified", so the category carries no score (—), never a
    # fabricated number.
    robots_present = robots.get("fetched", False)
    if robots_present:
        blocked = [b for b in robots.get("bots", []) if b["status"].startswith("BLOCKED")]
        ai_score = max(0, 100 - 15 * len(blocked))
        ai_checks_total = len(robots.get("bots", []))
        ai_checks_passed = ai_checks_total - len(blocked)
        ai_category = {
            "name": "AI Crawler Access",
            "score": ai_score,
            "checks_passed": ai_checks_passed,
            "checks_total": ai_checks_total,
        }
        unverified = []
    else:
        ai_category = {"name": "AI Crawler Access", "checks_passed": 0, "checks_total": 0}
        unverified = [
            "AI crawler access — robots.txt was not served (HTTP "
            f"{robots.get('status_code')}, per-bot statuses unverified)"
        ]

    # Crawlability & indexability: sitemap crawl ran, off-domain guard held.
    pages = crawl.get("pages", [])
    on_domain = [p for p in pages if p["url"].startswith(fixture_url)]
    off_domain_skipped = [s for s in crawl.get("skipped", []) if "off-domain" in s.get("reason", "")]
    crawl_ok = bool(on_domain) and not crawl.get("truncated")
    crawlability = {
        "name": "Crawlability & Indexability",
        "score": 85 if crawl_ok else 50,
        "checks_passed": len(on_domain),
        "checks_total": max(len(on_domain), 1),
    }

    # Citability: mean readiness score over the scored passages.
    passages = citability.get("passages", [])
    if passages:
        mean_score = round(sum(p["score"] for p in passages) / len(passages))
        citability_category = {
            "name": "Citability",
            "score": mean_score,
            "checks_passed": sum(1 for p in passages if p["score"] >= 60),
            "checks_total": len(passages),
        }
    else:
        citability_category = {"name": "Citability", "checks_passed": 0, "checks_total": 0}
        unverified.append("Citability — no passage could be scored on this page")

    # On-page: title + headings + charset checks from fetch_page output.
    on_page_checks = {
        "title present": bool(fetch.get("title")),
        "h1 present": bool(fetch.get("headings", {}).get("h1")),
        "charset detected": bool(fetch.get("charset")),
    }
    passed = sum(1 for ok in on_page_checks.values() if ok)
    onpage = {
        "name": "On-page",
        "score": round(100 * passed / len(on_page_checks)),
        "checks_passed": passed,
        "checks_total": len(on_page_checks),
    }

    # Content quality & structured data are checklist-only on this branch
    # (seo-content / schema-markup skills pending): score omitted (—).
    checklist_only = [
        {"name": "Content Quality", "checks_passed": 0, "checks_total": 0},
        {"name": "Structured Data", "checks_passed": 0, "checks_total": 0},
    ]

    # Core Web Vitals: never run (no CrUX key, no local Lighthouse) — an
    # honest `unverified` entry, never a zero.
    unverified.append("Core Web Vitals — no CrUX key or local Lighthouse available")

    # Overall score: omitted whenever any required check is unverified —
    # the renderer enforces this; we mirror it here so the JSON is honest
    # by construction.
    overall = None if unverified else 70

    scores = {
        "heuristic": True,
        "categories": [ai_category, crawlability, citability_category, onpage] + checklist_only,
    }
    if overall is not None:
        scores["overall"] = overall
    if unverified:
        scores["required_unverified"] = unverified

    # --- findings: each one cites an observed fact from this run ----------
    findings = [
        {
            "id": "F-001",
            "severity": "high",
            "category": "AI Crawler Access",
            "title": "robots.txt not served — AI crawler access unverified",
            "description": (
                f"The audited origin returned HTTP {robots.get('status_code')} for "
                f"{robots.get('robots_url')}: no robots.txt could be read, so every "
                "bot status (training vs search crawlers) stays unverified rather "
                "than guessed."
            ),
            "recommendation": (
                "Serve a robots.txt at the origin and re-run the audit so per-bot "
                "statuses can be reported factually."
            ),
        },
        {
            "id": "F-002",
            "severity": "medium",
            "category": "Crawlability & Indexability",
            "title": "Sitemap index served at a non-standard path",
            "description": (
                f"The crawler found no sitemap at the standard candidates "
                f"(sitemap.xml, sitemap_index.xml); the audit used the explicit "
                f"path {run['crawl_args'].get('sitemap_path')} instead."
                if run["crawl"]["exit"] == 1
                else f"The sitemap was located at {crawl.get('sitemap_url')}."
            ),
            "recommendation": (
                "Expose the sitemap at /sitemap.xml (or list it in robots.txt) so "
                "crawlers discover it without an explicit path."
            ),
        },
    ]
    if off_domain_skipped:
        findings.append(
            {
                "id": "F-003",
                "severity": "low",
                "category": "Crawlability & Indexability",
                "title": "Off-domain URLs in the sitemap were skipped (guard held)",
                "description": (
                    f"{len(off_domain_skipped)} sitemap URL(s) point off the audited "
                    "origin; the crawler's off-domain guard skipped them without "
                    "fetching — correct behavior, recorded for transparency."
                ),
                "recommendation": "No action needed: this is the guard working as specified.",
            }
        )
    if not fetch.get("canonical"):
        findings.append(
            {
                "id": "F-004",
                "severity": "low",
                "category": "On-page",
                "title": "No canonical URL declared",
                "description": "The homepage declares no <link rel=\"canonical\">.",
                "recommendation": "Add a self-referencing canonical to every page.",
            }
        )

    # --- action plan: dependency-ordered (gate fixes first) ---------------
    action_plan = [
        {
            "rank": 1,
            "title": "Serve robots.txt so AI crawler access can be verified",
            "impact": "high",
            "effort": "low",
            "dependencies": [],
        },
        {
            "rank": 2,
            "title": "Expose the sitemap at the standard /sitemap.xml path",
            "impact": "medium",
            "effort": "low",
            "dependencies": [],
        },
        {
            "rank": 3,
            "title": "Add self-referencing canonical URLs",
            "impact": "low",
            "effort": "low",
            "dependencies": [2],
        },
    ]

    return {
        "site": site,
        "audit_date": audit_date,
        "scores": scores,
        "findings": findings,
        "action_plan": action_plan,
    }


@pytest.fixture()
def audit_run(fixture_server, tmp_path):
    """Run the full audit pipeline against the fixture site; return the
    run context (URLs, script outputs, audit JSON, output paths)."""
    url = fixture_server.base_url
    # The fixture site serves its sitemap at /sitemap-index.xml — the
    # crawler takes it via --sitemap-path (standard candidates 404 by design).
    crawl_args = {"sitemap_path": "/sitemap-index.xml"}

    fetch = run_script("fetch_page.py", url)
    robots = run_script("robots_analyzer.py", url)
    citability = run_script("citability_scorer.py", url)
    crawl = run_script(
        "sitemap_crawler.py", url, "--rate-limit", "0.0",
        "--sitemap-path", crawl_args["sitemap_path"],
    )
    # robots_analyzer exits 2 when robots.txt is missing (a 404 is a valid,
    # honest audit input); sitemap_crawler exits 1 when no sitemap was found
    # at the standard candidates (we passed an explicit path, so rc must be 0).
    assert fetch["exit"] == 0, fetch["stderr"]
    assert robots["exit"] in (0, 2), robots["stderr"]
    assert citability["exit"] == 0, citability["stderr"]
    assert crawl["exit"] == 0, crawl["stderr"]

    audit = build_audit_json(url, {
        "fetch": fetch, "robots": robots, "citability": citability, "crawl": crawl,
        "crawl_args": crawl_args,
    })

    audit_path = tmp_path / "audit.json"
    audit_path.write_text(json.dumps(audit, indent=2), encoding="utf-8")
    report_md = tmp_path / "seo-audit-report.md"
    render = subprocess.run(
        [sys.executable, str(SCRIPTS / "render_report.py"), str(audit_path),
         "--output", str(report_md)],
        capture_output=True, text=True, timeout=60,
    )
    assert render.returncode == 0, render.stderr

    generate = subprocess.run(
        [sys.executable, str(SCRIPTS / "report_generator.py"), str(report_md)],
        capture_output=True, text=True, timeout=300,
    )
    assert generate.returncode == 0, generate.stderr

    return {
        "url": url,
        "fetch": fetch["data"],
        "robots": robots["data"],
        "citability": citability["data"],
        "crawl": crawl["data"],
        "audit": audit,
        "tmp_path": tmp_path,
        "audit_path": audit_path,
        "report_md": report_md,
        "report_html": tmp_path / "seo-audit-report.html",
        "report_pdf": tmp_path / "seo-audit-report.pdf",
        "generate_stdout": generate.stdout,
    }


# ---------------------------------------------------------------------------
# The pipeline runs (over real HTTP against the local fixture only)
# ---------------------------------------------------------------------------


def test_audit_pipeline_runs_on_fixture_site(audit_run):
    """The script chain completes end-to-end against the local fixture site."""
    audit = audit_run["audit"]
    assert audit["site"] == "127.0.0.1" or audit["site"].startswith("127.0.0.1:")
    # Every specialist script produced output for this run.
    assert audit_run["fetch"]["title"] == "Fixture site index"
    assert isinstance(audit_run["robots"]["bots"], list)
    assert isinstance(audit_run["citability"]["passages"], list)
    assert audit_run["crawl"]["pages"], "sitemap crawl listed no pages"


# ---------------------------------------------------------------------------
# Output files: Markdown, HTML, PDF (skipif when pandoc/Chrome absent)
# ---------------------------------------------------------------------------


def test_markdown_report_written(audit_run):
    """render_report.py produced a non-empty Markdown report."""
    md = audit_run["report_md"].read_text(encoding="utf-8")
    assert md.strip()
    assert "# " in md  # the template's H1 title survived


def test_html_report_written(audit_run):
    """report_generator.py always produces the styled HTML (stdlib path)."""
    html_path = audit_run["report_html"]
    assert html_path.is_file(), audit_run["generate_stdout"]
    document = html_path.read_text(encoding="utf-8")
    assert "<!DOCTYPE html>" in document
    assert "<style>" in document  # inline CSS from templates/report/report.css


@pytest.mark.skipif(
    not PDF_TOOLS_AVAILABLE,
    reason="PDF requires pandoc + headless Chrome (graceful fallback otherwise)",
)
def test_pdf_report_written(audit_run):
    """With pandoc + Chrome present, the PDF is produced (%PDF magic)."""
    pdf_path = audit_run["report_pdf"]
    assert pdf_path.is_file(), audit_run["generate_stdout"]
    assert pdf_path.stat().st_size > 0
    assert pdf_path.read_bytes()[:4] == b"%PDF"


def test_pdf_skip_message_when_tools_absent(audit_run):
    """Without pandoc/Chrome: the generator's documented fallback message."""
    if PDF_TOOLS_AVAILABLE:
        pytest.skip("pandoc + Chrome present — PDF expected, not skipped")
    assert not audit_run["report_pdf"].exists()
    assert "PDF generation requires pandoc + Chrome" in audit_run["generate_stdout"]


# ---------------------------------------------------------------------------
# Scores: plausible ranges, no NaN/None leaking, honesty contract
# ---------------------------------------------------------------------------


def _walk_scores(node, path=""):
    """Yield (path, value) for every numeric leaf under a scores-like dict."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _walk_scores(value, f"{path}.{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _walk_scores(value, f"{path}[{i}]")
    elif isinstance(node, (int, float)) and not isinstance(node, bool):
        yield path, node


def test_scores_plausible_ranges(audit_run):
    """Every score in the audit JSON is an integer in 0-100; no NaN/inf."""
    import math

    for path, value in _walk_scores(audit_run["audit"]["scores"]):
        assert isinstance(value, int), f"{path}: score {value!r} is not an int"
        assert not math.isnan(float(value)) and math.isfinite(float(value)), (
            f"{path}: score is not finite"
        )
        assert 0 <= value <= 100, f"{path}: score {value} outside 0-100"


def test_category_scores_have_counts(audit_run):
    """Scored categories carry checks_passed/checks_total; unscored ones
    omit the score (—), never invent a number."""
    for category in audit_run["audit"]["scores"]["categories"]:
        if "score" in category:
            assert 0 <= category["score"] <= 100
            assert category["checks_total"] >= 0
            assert 0 <= category["checks_passed"] <= category["checks_total"]
        else:
            assert "checks_passed" not in category or category.get("checks_passed") is not None


def test_unverified_checks_recorded_honestly(audit_run):
    """Checks that could not run (robots.txt 404, CWV) are recorded as
    required_unverified — and the overall score is omitted, never estimated."""
    scores = audit_run["audit"]["scores"]
    unverified = scores.get("required_unverified", [])
    assert unverified, "the fixture run has at least one unverified check (robots.txt, CWV)"
    assert any("robots.txt" in u for u in unverified)
    assert any("Core Web Vitals" in u for u in unverified)
    assert "overall" not in scores, (
        "overall score must be omitted while required checks are unverified"
    )


def test_citability_scores_in_range(audit_run):
    """Per-passage readiness scores from citability_scorer.py are 0-100."""
    for passage in audit_run["citability"]["passages"]:
        score = passage["score"]
        assert isinstance(score, (int, float))
        assert 0 <= score <= 100, f"passage score {score} outside 0-100"


# ---------------------------------------------------------------------------
# Rendered output: no leftover placeholders, no NaN/None leaking
# ---------------------------------------------------------------------------


def test_markdown_no_leftover_placeholders(audit_run):
    """No template placeholder survives into the rendered Markdown."""
    md = audit_run["report_md"].read_text(encoding="utf-8")
    assert "{{" not in md and "}}" not in md
    assert "nan" not in md.lower().split()  # bare "nan" token
    assert "None" not in md


def test_html_no_leftover_placeholders(audit_run):
    """No template placeholder survives into the generated HTML."""
    document = audit_run["report_html"].read_text(encoding="utf-8")
    assert "{{" not in document and "}}" not in document
    # No NaN/None leaking into the rendered document.
    body = document.lower()
    assert ">nan<" not in body
    assert ">none<" not in body


def test_markdown_honesty_labels_present(audit_run):
    """The renderer's honesty contract survives end-to-end: heuristic label
    and the omitted-score section with its explanation."""
    md = audit_run["report_md"].read_text(encoding="utf-8")
    assert "heuristic" in md.lower()
    assert "Omitted" in md  # required checks unverified → score omitted
    # The omitted section lists the unverified checks.
    assert "Core Web Vitals" in md