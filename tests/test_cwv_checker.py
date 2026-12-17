"""Tests for scripts/cwv_checker.py — Core Web Vitals checker (ticket #27).

The seam is the CLI: `python scripts/runner.py cwv_checker.py <url> ...`.
CrUX is mocked with a local stdlib ThreadingHTTPServer serving canned
CrUX-shaped JSON (real API shape per https://developer.chrome.com/docs/crux/api:
POST /v1/records:queryRecord, record.metrics.<snake_case>.percentiles.p75,
CLS as a 2-decimal string). Lighthouse is mocked with a fake command that
writes canned Lighthouse-shaped JSON (seam: LIGHTHOUSE_CMD env var).

No network-level mocking libraries; no external network in these tests —
every test either points the CrUX endpoint at the local fixture, passes
--no-lighthouse, or overrides LIGHTHOUSE_CMD.
"""
from __future__ import annotations

import http.server
import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
RUNNER = REPO_ROOT / "scripts" / "runner.py"
CHECKER = REPO_ROOT / "scripts" / "cwv_checker.py"

# ---------------------------------------------------------------------------
# Canned CrUX-shaped responses (shape per developer.chrome.com/docs/crux/api)
# ---------------------------------------------------------------------------

# Real CrUX API reports p75 only; CLS is a 2-decimal string.
CRUX_GOOD = {
    "record": {
        "key": {"origin": "https://fixture.example"},
        "metrics": {
            "largest_contentful_paint": {"percentiles": {"p75": 2100}},
            "interaction_to_next_paint": {"percentiles": {"p75": 180}},
            "cumulative_layout_shift": {"percentiles": {"p75": "0.08"}},
        },
        "collectionPeriod": {
            "firstDate": {"year": 2026, "month": 11, "day": 18},
            "lastDate": {"year": 2026, "month": 12, "day": 15},
        },
    }
}

# Same but one metric poor (LCP 5200 ms > 4000) — classification check.
CRUX_MIXED = {
    "record": {
        "key": {"origin": "https://fixture.example"},
        "metrics": {
            "largest_contentful_paint": {"percentiles": {"p75": 5200}},
            "interaction_to_next_paint": {"percentiles": {"p75": 180}},
            "cumulative_layout_shift": {"percentiles": {"p75": "0.08"}},
        },
    }
}

# A record with no metrics: CrUX "no data" for this URL.
CRUX_EMPTY = {"record": {"key": {"origin": "https://fixture.example"}}}

# A response that does carry p90 (pass-through check).
CRUX_WITH_P90 = {
    "record": {
        "key": {"origin": "https://fixture.example"},
        "metrics": {
            "largest_contentful_paint": {
                "percentiles": {"p75": 2100, "p90": 3300}
            },
            "interaction_to_next_paint": {"percentiles": {"p75": 180}},
            "cumulative_layout_shift": {"percentiles": {"p75": "0.08"}},
        },
    }
}

# Canned Lighthouse-shaped output (audits with numericValue).
LIGHTHOUSE_FIXTURE = {
    "audits": {
        "largest-contentful-paint": {"numericValue": 3200.456, "score": 0.5},
        "cumulative-layout-shift": {"numericValue": 0.1873, "score": 0.6},
        "total-blocking-time": {"numericValue": 460, "score": 0.7},
        "first-contentful-paint": {"numericValue": 1200.1, "score": 0.9},
    },
    "configSettings": {"formFactor": "desktop"},
}

# ---------------------------------------------------------------------------
# Local CrUX fixture server (stdlib ThreadingHTTPServer, ephemeral port)
# ---------------------------------------------------------------------------


class CrUXFixtureHandler(http.server.BaseHTTPRequestHandler):
    """Serves the canned CrUX response currently set on the class."""

    payload: dict = {}
    status: int = 200

    def log_message(self, fmt, *args):  # silence request logging
        pass

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        self.rfile.read(length)  # drain body; shape not asserted here
        body = json.dumps(self.payload).encode()
        self.send_response(self.status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture()
def crux_server():
    """A local CrUX-API-shaped fixture server (function-scoped for control)."""
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), CrUXFixtureHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()
    thread.join(timeout=5)


@pytest.fixture()
def fake_lighthouse(tmp_path):
    """A fake `lighthouse` command: writes canned JSON to --output-path.

    Seam: LIGHTHOUSE_CMD env var lets tests point the checker at this
    script instead of probing for a real Lighthouse install.
    """
    fixture = tmp_path / "lh_fixture.json"
    fixture.write_text(json.dumps(LIGHTHOUSE_FIXTURE))
    fake = tmp_path / "fake_lighthouse.py"
    fake.write_text(
        "import os, shutil, sys\n"
        "out = None\n"
        "for arg in sys.argv[1:]:\n"
        "    if arg.startswith('--output-path='):\n"
        "        out = arg.split('=', 1)[1]\n"
        "if out is None:\n"
        "    sys.exit('fake lighthouse: no --output-path given')\n"
        "shutil.copyfile(os.environ['FAKE_LH_FIXTURE'], out)\n"
    )
    return {
        "LIGHTHOUSE_CMD": f"{sys.executable} {fake}",
        "FAKE_LH_FIXTURE": str(fixture),
    }


def run_checker(*args, env_extra=None):
    """Invoke the checker through the runner CLI seam."""
    env = dict(os.environ)
    # Hermetic: never let a developer's real key or a real lighthouse leak in.
    env.pop("GOOGLE_API_KEY", None)
    env.pop("CRUX_ENDPOINT", None)
    env.pop("LIGHTHOUSE_CMD", None)
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, str(RUNNER), "cwv_checker.py", *args],
        capture_output=True,
        text=True,
        env=env,
        cwd=REPO_ROOT,
        timeout=120,
    )


def run_checker_json(*args, env_extra=None):
    result = run_checker(*args, env_extra=env_extra)
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError:
        raise AssertionError(
            f"stdout is not JSON: {result.stdout!r}\nstderr: {result.stderr!r}"
        )
    return result, payload


# ---------------------------------------------------------------------------
# Usage
# ---------------------------------------------------------------------------


def test_usage_without_url():
    result = run_checker("--no-lighthouse")
    assert result.returncode == 2
    assert "usage" in (result.stdout + result.stderr).lower()


# ---------------------------------------------------------------------------
# CrUX happy path (field data)
# ---------------------------------------------------------------------------


def test_crux_happy_path_reports_field_metrics(crux_server):
    CrUXFixtureHandler.payload = CRUX_GOOD
    CrUXFixtureHandler.status = 200

    result, payload = run_checker_json(
        "https://fixture.example/",
        "--api-key",
        "fake-key",
        "--crux-endpoint",
        crux_server,
        "--no-lighthouse",
    )
    assert result.returncode == 0, result.stderr

    # Source is labeled and never mixed with lab data.
    assert payload["data_source"] == "crux"
    assert payload["data_kind"] == "field"

    # LCP, INP, CLS present at p75 (CrUX's official aggregation).
    metrics = payload["metrics"]
    assert metrics["lcp"]["p75"] == 2100
    assert metrics["inp"]["p75"] == 180
    assert metrics["cls"]["p75"] == 0.08  # CLS string parsed to float

    # p90: CrUX's official API reports p75 only — reported as null with a
    # note, never fabricated.
    assert metrics["lcp"]["p90"] is None
    assert "p75" in payload.get("percentiles_note", "")

    # All three good (2100 <= 2500, 180 <= 200, 0.08 <= 0.1) => overall good.
    assert metrics["lcp"]["rating"] == "good"
    assert metrics["inp"]["rating"] == "good"
    assert metrics["cls"]["rating"] == "good"
    assert payload["overall"] == "good"

    # CrUX collection period is passed through for honesty about the window.
    assert "collection_period" in payload
    assert payload["collection_period"]["firstDate"]["year"] == 2026


def test_crux_mixed_ratings_and_overall(crux_server):
    CrUXFixtureHandler.payload = CRUX_MIXED
    CrUXFixtureHandler.status = 200

    _, payload = run_checker_json(
        "https://fixture.example/",
        "--api-key",
        "fake-key",
        "--crux-endpoint",
        crux_server,
        "--no-lighthouse",
    )
    metrics = payload["metrics"]
    assert metrics["lcp"]["rating"] == "poor"  # 5200 > 4000
    assert metrics["inp"]["rating"] == "good"
    # One poor metric => overall poor (page fails CWV if any metric is poor).
    assert payload["overall"] == "poor"


def test_crux_p90_passed_through_when_present(crux_server):
    CrUXFixtureHandler.payload = CRUX_WITH_P90
    CrUXFixtureHandler.status = 200

    _, payload = run_checker_json(
        "https://fixture.example/",
        "--api-key",
        "fake-key",
        "--crux-endpoint",
        crux_server,
        "--no-lighthouse",
    )
    assert payload["metrics"]["lcp"]["p90"] == 3300


def test_crux_endpoint_from_env_var(crux_server):
    """CRUX_ENDPOINT env var is a documented seam for pointing at a fixture."""
    CrUXFixtureHandler.payload = CRUX_GOOD
    CrUXFixtureHandler.status = 200

    _, payload = run_checker_json(
        "https://fixture.example/",
        "--api-key",
        "fake-key",
        "--no-lighthouse",
        env_extra={"CRUX_ENDPOINT": crux_server},
    )
    assert payload["data_source"] == "crux"


# ---------------------------------------------------------------------------
# Lighthouse fallback (lab data)
# ---------------------------------------------------------------------------


def test_crux_error_falls_back_to_lighthouse(crux_server, fake_lighthouse):
    CrUXFixtureHandler.payload = {"error": {"code": 500, "message": "boom"}}
    CrUXFixtureHandler.status = 500

    result, payload = run_checker_json(
        "https://fixture.example/",
        "--api-key",
        "fake-key",
        "--crux-endpoint",
        crux_server,
        env_extra=fake_lighthouse,
    )
    assert result.returncode == 0, result.stderr
    assert payload["data_source"] == "lighthouse"
    assert payload["data_kind"] == "lab"

    metrics = payload["metrics"]
    # Lab data carries a single value, not percentiles — never mixed.
    assert metrics["lcp"]["value"] == pytest.approx(3200.456)
    assert metrics["cls"]["value"] == pytest.approx(0.1873)
    assert "p75" not in metrics["lcp"]

    # INP is not lab-measurable: reported as unavailable with the TBT proxy,
    # never fabricated.
    assert metrics["inp"]["value"] is None
    assert "tbt_proxy" in metrics
    assert metrics["tbt_proxy"]["value"] == pytest.approx(460)

    # Lab overall: LCP is "needs_improvement" in the fixture (3200ms > 2500ms),
    # so the overall is "needs_improvement" even though INP is unavailable.
    # The overall_note explains that INP is excluded from the lab assessment.
    assert payload["overall"] == "needs_improvement"
    assert "inp" in payload["overall_note"].lower()


def test_lighthouse_only_when_no_key(crux_server, fake_lighthouse):
    """Without an API key the checker goes straight to the lighthouse fallback."""
    result, payload = run_checker_json(
        "https://fixture.example/",
        env_extra=fake_lighthouse,
    )
    assert result.returncode == 0, result.stderr
    assert payload["data_source"] == "lighthouse"


# ---------------------------------------------------------------------------
# Both unavailable: clear error, no fabrication
# ---------------------------------------------------------------------------


def test_no_key_no_lighthouse_clear_json_error():
    result, payload = run_checker_json(
        "https://fixture.example/", "--no-lighthouse"
    )
    assert result.returncode == 1
    assert "error" in payload
    # The ticket's required phrasing: what is missing.
    assert "requires crux api key or lighthouse" in payload["error"].lower()


def test_crux_unreachable_no_lighthouse_clear_error():
    """CrUX key present but endpoint unreachable => fallback message, not crash."""
    result, payload = run_checker_json(
        "https://fixture.example/",
        "--api-key",
        "fake-key",
        "--crux-endpoint",
        "http://127.0.0.1:1",  # connection refused, instantly
        "--no-lighthouse",
    )
    assert result.returncode == 1
    assert "requires crux api key or lighthouse" in payload["error"].lower()


def test_crux_no_data_record_falls_back_message(crux_server):
    """CrUX answers but has no metrics for this URL => clear fallback message."""
    CrUXFixtureHandler.payload = CRUX_EMPTY
    CrUXFixtureHandler.status = 200

    result, payload = run_checker_json(
        "https://fixture.example/",
        "--api-key",
        "fake-key",
        "--crux-endpoint",
        crux_server,
        "--no-lighthouse",
    )
    assert result.returncode == 1
    assert "requires crux api key or lighthouse" in payload["error"].lower()


def test_lighthouse_missing_reports_clearly(fake_lighthouse):
    """A LIGHTHOUSE_CMD that fails (exit != 0) => clear message, no crash."""
    env = dict(fake_lighthouse)
    env["LIGHTHOUSE_CMD"] = f"{sys.executable} -c 'import sys; sys.exit(3)'"
    result, payload = run_checker_json(
        "https://fixture.example/", env_extra=env
    )
    assert result.returncode == 1
    assert "requires crux api key or lighthouse" in payload["error"].lower()


# ---------------------------------------------------------------------------
# Thresholds: documented, sourced, dated — never invented
# ---------------------------------------------------------------------------


def test_thresholds_carry_source_and_date(crux_server):
    CrUXFixtureHandler.payload = CRUX_GOOD
    CrUXFixtureHandler.status = 200

    _, payload = run_checker_json(
        "https://fixture.example/",
        "--api-key",
        "fake-key",
        "--crux-endpoint",
        crux_server,
        "--no-lighthouse",
    )
    thresholds = payload["thresholds"]
    for name in ("lcp", "inp", "cls"):
        entry = thresholds[name]
        assert entry["status"] == "verified", name
        assert entry["source"].startswith("https://web.dev/"), name
        # Every threshold carries a verification date (or is marked unverified).
        assert entry["verified"] and entry["verified"] != "unverified", name


def test_threshold_values_match_web_dev_docs(crux_server):
    """Values checked against web.dev articles on 2026-12-17 (see README)."""
    CrUXFixtureHandler.payload = CRUX_GOOD
    CrUXFixtureHandler.status = 200

    _, payload = run_checker_json(
        "https://fixture.example/",
        "--api-key",
        "fake-key",
        "--crux-endpoint",
        crux_server,
        "--no-lighthouse",
    )
    thresholds = payload["thresholds"]
    assert thresholds["lcp"]["good_at_or_below"] == 2500  # ms, web.dev/articles/lcp
    assert thresholds["lcp"]["poor_above"] == 4000
    assert thresholds["inp"]["good_at_or_below"] == 200  # ms, web.dev/articles/inp
    assert thresholds["inp"]["poor_above"] == 500
    assert thresholds["cls"]["good_at_or_below"] == 0.1  # unitless, web.dev/articles/cls
    assert thresholds["cls"]["poor_above"] == 0.25


def _crux_payload_with(lcp_ms: int) -> dict:
    return {
        "record": {
            "metrics": {
                "largest_contentful_paint": {"percentiles": {"p75": lcp_ms}},
                "interaction_to_next_paint": {"percentiles": {"p75": 180}},
                "cumulative_layout_shift": {"percentiles": {"p75": "0.08"}},
            }
        }
    }


def test_rating_boundaries_match_web_dev_wording(crux_server):
    """web.dev: good is 'or less' (<=); poor is 'above' (>).

    LCP p75: 2500 => good, 4000 => needs_improvement, 4001 => poor.
    INP p75: 200 => good, 500 => needs_improvement, 501 => poor.
    CLS p75: 0.1 => good, 0.25 => needs_improvement, 0.26 => poor.
    """
    CrUXFixtureHandler.status = 200

    def classify(lcp=None, inp=None, cls=None):
        metrics = {}
        if lcp is not None:
            metrics["largest_contentful_paint"] = {"percentiles": {"p75": lcp}}
        if inp is not None:
            metrics["interaction_to_next_paint"] = {"percentiles": {"p75": inp}}
        if cls is not None:
            metrics["cumulative_layout_shift"] = {"percentiles": {"p75": cls}}
        CrUXFixtureHandler.payload = {"record": {"metrics": metrics}}
        _, payload = run_checker_json(
            "https://fixture.example/",
            "--api-key",
            "fake-key",
            "--crux-endpoint",
            crux_server,
            "--no-lighthouse",
        )
        return payload["metrics"]

    # LCP boundaries (ms)
    assert classify(lcp=2500)["lcp"]["rating"] == "good"
    assert classify(lcp=4000)["lcp"]["rating"] == "needs_improvement"
    assert classify(lcp=4001)["lcp"]["rating"] == "poor"
    # INP boundaries (ms)
    assert classify(inp=200)["inp"]["rating"] == "good"
    assert classify(inp=500)["inp"]["rating"] == "needs_improvement"
    assert classify(inp=501)["inp"]["rating"] == "poor"
    # CLS boundaries (unitless, 2-decimal strings like CrUX reports)
    assert classify(cls="0.1")["cls"]["rating"] == "good"
    assert classify(cls="0.25")["cls"]["rating"] == "needs_improvement"
    assert classify(cls="0.26")["cls"]["rating"] == "poor"


# ---------------------------------------------------------------------------
# Honesty contract on the script itself
# ---------------------------------------------------------------------------


def test_script_documents_threshold_sources_in_header():
    """The script header carries the threshold sources (source + date)."""
    text = CHECKER.read_text()
    assert "https://web.dev/articles/lcp" in text
    assert "https://web.dev/articles/inp" in text
    assert "https://web.dev/articles/cls" in text


def test_docs_explain_how_to_get_a_crux_api_key():
    """scripts/README.md documents the optional CrUX API key setup."""
    readme = REPO_ROOT / "scripts" / "README.md"
    assert readme.is_file(), "scripts/README.md is required by ticket #27"
    text = readme.read_text().lower()
    assert "crux" in text
    assert "api key" in text or "api-key" in text
    assert "console.cloud.google.com" in text