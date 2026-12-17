"""Tests for scripts/schema_validator.py — ticket #25.

Behavioral tests at the CLI seam (spec #1, "Testing Decisions"): input
URL-or-file → JSON report on stdout. No internal function structure is
asserted; no network-level mocks — the URL input goes over real HTTP to a
local ThreadingHTTPServer serving tests/fixtures/schema/. Fixtures live in
tests/fixtures/schema/ (separate from #9's site fixtures and #5's
fetch_page fixtures; none of those files are touched).
"""
from __future__ import annotations

import http.server
import json
import subprocess
import sys
import threading
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "schema_validator.py"
FIXTURE_DIR = Path(__file__).parent / "fixtures" / "schema"


def run_cli(target: str):
    """Invoke schema_validator.py as a CLI; return (proc, parsed JSON or None)."""
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), target],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        payload = None
    return proc, payload


@pytest.fixture(scope="module")
def schema_server():
    """Local ThreadingHTTPServer for schema_validator's fixtures (ephemeral port)."""

    class SchemaHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def do_GET(self):  # noqa: N802
            path = self.path.split("?", 1)[0]
            target = (FIXTURE_DIR / path.lstrip("/")).resolve()
            if not target.is_file() or not target.is_relative_to(FIXTURE_DIR.resolve()):
                self.send_error(404, "Not Found")
                return
            body = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), SchemaHandler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield httpd.server_address[1]
    httpd.shutdown()
    httpd.server_close()
    thread.join(timeout=5)


# --- Slice 1: extraction — all ld+json scripts, @graph flattening ----------


def test_graph_and_list_extraction(schema_server):
    """@graph entities and top-level list entities are each their own entity."""
    url = f"http://127.0.0.1:{schema_server}/graph.html"
    proc, data = run_cli(url)
    assert proc.returncode == 0, proc.stderr
    types = [e["type"] for e in data["entities"]]
    # @graph flattening: Organization, WebSite, Article each standalone...
    assert {"Organization", "WebSite", "Article"} <= set(types)
    # ...plus a top-level JSON array (list input) flattened too.
    assert {"Person", "FAQPage"} <= set(types)


def test_file_input_extraction():
    """Local HTML file path input works the same as URL input."""
    proc, data = run_cli(str(FIXTURE_DIR / "graph.html"))
    assert proc.returncode == 0, proc.stderr
    types = [e["type"] for e in data["entities"]]
    assert set(types) == {"Organization", "WebSite", "Article", "Person", "FAQPage"}


# --- Slice 2: validation — required properties per type ---------------------


def test_valid_article():
    """A complete Article reports status 'valid' with no errors."""
    proc, data = run_cli(str(FIXTURE_DIR / "article-valid.html"))
    assert proc.returncode == 0, proc.stderr
    assert len(data["entities"]) == 1
    entity = data["entities"][0]
    assert entity["type"] == "Article"
    assert entity["status"] == "valid"
    assert entity["errors"] == []
    assert entity["hollow"] is False
    assert data["summary"]["valid"] == 1


def test_invalid_product():
    """An invalid Product (required properties wrong-typed) is 'invalid' with
    reasons; hollow markup for missing required properties is covered
    separately."""
    proc, data = run_cli(str(FIXTURE_DIR / "product-invalid.html"))
    assert proc.returncode == 0, proc.stderr
    entity = data["entities"][0]
    assert entity["type"] == "Product"
    assert entity["status"] == "invalid"
    reasons = " ".join(entity["errors"])
    assert "image" in reasons
    assert data["summary"]["invalid"] == 1


def test_missing_required_property_is_incomplete():
    """A Product without image/offers at all is 'incomplete' (hollow)."""
    html = """<!DOCTYPE html><html><head>
<script type="application/ld+json">
{"@type": "Product", "name": "Widget"}
</script></head><body>Widget</body></html>"""
    target = FIXTURE_DIR / "_tmp_missing.html"
    target.write_text(html, encoding="utf-8")
    try:
        proc, data = run_cli(str(target))
        assert proc.returncode == 0, proc.stderr
        entity = data["entities"][0]
        assert entity["status"] == "incomplete"
        assert entity["hollow"] is True
        reasons = " ".join(entity["errors"])
        assert "image" in reasons and "offers" in reasons
    finally:
        target.unlink()


# --- Slice 3: data type checks ----------------------------------------------


def test_data_type_checks():
    """Wrong data types (name not a string, image not a URL) are errors."""
    proc, data = run_cli(str(FIXTURE_DIR / "product-invalid.html"))
    assert proc.returncode == 0, proc.stderr
    reasons = " | ".join(data["entities"][0]["errors"])
    assert "name" in reasons and "string" in reasons
    assert "image" in reasons and "URL" in reasons


def test_date_and_number_types():
    """datePublished must parse as a date; numeric fields must be numbers."""
    html = """<!DOCTYPE html><html><head>
<script type="application/ld+json">
{
  "@type": "VideoObject",
  "name": "Clip",
  "uploadDate": "not-a-date",
  "duration": "long"
}
</script></head><body>Video</body></html>"""
    target = FIXTURE_DIR / "_tmp_types.html"
    target.write_text(html, encoding="utf-8")
    try:
        proc, data = run_cli(str(target))
        assert proc.returncode == 0, proc.stderr
        reasons = " | ".join(data["entities"][0]["errors"])
        assert "uploadDate" in reasons
        assert "duration" in reasons
        assert data["entities"][0]["status"] == "invalid"
    finally:
        target.unlink()


# --- Slice 4: hollow markup detection ---------------------------------------


def test_hollow_markup_detected():
    """@type present but required properties empty/missing → incomplete + hollow."""
    proc, data = run_cli(str(FIXTURE_DIR / "hollow.html"))
    assert proc.returncode == 0, proc.stderr
    by_type = {e["type"]: e for e in data["entities"]}
    product = by_type["Product"]
    assert product["status"] == "incomplete"
    assert product["hollow"] is True
    business = by_type["LocalBusiness"]
    assert business["status"] == "incomplete"
    assert business["hollow"] is True
    assert data["summary"]["incomplete"] == 2


# --- Slice 5: malformed JSON handling ---------------------------------------


def test_malformed_json_recorded_per_block():
    """Malformed JSON is recorded with block index and message; never crashes."""
    proc, data = run_cli(str(FIXTURE_DIR / "malformed.html"))
    assert proc.returncode == 0, proc.stderr
    assert len(data["errors"]) == 1
    err = data["errors"][0]
    assert err["block_index"] == 0
    assert err["message"]
    # The valid block after the malformed one is still processed.
    assert [e["type"] for e in data["entities"]] == ["WebSite"]


# --- Slice 6: JSON output shape + heuristic label ---------------------------


def test_json_output_shape(schema_server):
    """Report carries entities, types, validation status, errors, and the
    heuristic label."""
    url = f"http://127.0.0.1:{schema_server}/graph.html"
    proc, data = run_cli(url)
    assert proc.returncode == 0, proc.stderr
    for key in ("source", "entities", "errors", "summary", "disclaimer"):
        assert key in data
    assert data["disclaimer"].lower().startswith("heuristic")
    entity = data["entities"][0]
    for key in ("type", "status", "errors", "hollow"):
        assert key in entity
    assert entity["status"] in ("valid", "invalid", "incomplete")


def test_unknown_type_still_reported():
    """An @type outside the curated map is reported (no required-property
    validation) but not an error."""
    html = """<!DOCTYPE html><html><head>
<script type="application/ld+json">
{"@type": "Recipe", "name": "Pancakes"}
</script></head><body>Recipe</body></html>"""
    target = FIXTURE_DIR / "_tmp_unknown.html"
    target.write_text(html, encoding="utf-8")
    try:
        proc, data = run_cli(str(target))
        assert proc.returncode == 0, proc.stderr
        entity = data["entities"][0]
        assert entity["type"] == "Recipe"
        assert entity["status"] == "valid"
    finally:
        target.unlink()


def test_no_schema_found():
    """A page without any ld+json reports zero entities, exit 0."""
    html = "<!DOCTYPE html><html><head><title>Bare</title></head><body>Hi</body></html>"
    target = FIXTURE_DIR / "_tmp_bare.html"
    target.write_text(html, encoding="utf-8")
    try:
        proc, data = run_cli(str(target))
        assert proc.returncode == 0, proc.stderr
        assert data["entities"] == []
        assert data["errors"] == []
    finally:
        target.unlink()


def test_usage_error():
    """No argument → usage on stderr, non-zero exit."""
    proc = subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0
    assert "usage" in proc.stderr.lower()


def test_via_runner():
    """The CLI is invocable through scripts/runner.py."""
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "runner.py"),
         "schema_validator.py", str(FIXTURE_DIR / "article-valid.html")],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["entities"][0]["type"] == "Article"