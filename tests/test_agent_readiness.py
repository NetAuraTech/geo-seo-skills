"""Tests for scripts/agent_readiness.py — issue #74.

Behavioral tests at the CLI seam (spec #1, "Testing Decisions"): input
URL → JSON output, over real HTTP to a local fixture server (no
network-level mocks, no external network). Fixtures live in
tests/fixtures/agent_readiness/ (separate from the #5 and #9 trees so
the three never collide); the raw-HTML check also exercises the #5
fetch_page fixtures (spa.html / ssr.html) served by this module's server.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "agent_readiness.py"
FIXTURE_DIR = Path(__file__).parent / "fixtures" / "agent_readiness"
FETCH_PAGE_FIXTURE_DIR = Path(__file__).parent / "fixtures" / "fetch_page"

CHECK_KEYS = ("raw_html", "interactive", "accessibility_tree", "webmcp")


def run_script(url: str):
    """Invoke agent_readiness.py as a CLI; return (CompletedProcess, parsed JSON)."""
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), url],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return proc, None
    try:
        return proc, json.loads(proc.stdout)
    except json.JSONDecodeError:
        return proc, None


@pytest.fixture(scope="module")
def readiness_server():
    """ThreadingHTTPServer for the agent-readiness fixtures.

    Serves tests/fixtures/agent_readiness/ plus the two fetch_page
    fixtures the raw-HTML check reuses (spa.html, ssr.html), and the
    mcp.json manifest at its well-known-style discovery paths.
    """
    yield from _start_server(serve_manifest=True)


@pytest.fixture(scope="module")
def bare_server():
    """A second server on the same fixtures WITHOUT the mcp.json manifest
    — the origin where the WebMCP probe finds nothing (unverified path)."""
    yield from _start_server(serve_manifest=False)


def _start_server(serve_manifest: bool):
    import http.server
    import threading

    class ReadinessHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def _serve(self, path: Path, content_type: str = "text/html; charset=utf-8"):
            body = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):  # noqa: N802
            route = self.path.split("?", 1)[0]

            # MCP manifest discovery paths (well-known style + root).
            if serve_manifest and route in ("/.well-known/mcp.json", "/mcp.json"):
                self._serve(FIXTURE_DIR / "mcp.json", "application/json")
                return

            # Fixture lookup: own tree first, then the two reused #5 fixtures.
            # The bare server must never serve the manifest file itself.
            name = route.lstrip("/")
            if not serve_manifest and name == "mcp.json":
                self.send_error(404, "Not Found")
                return
            for base in (FIXTURE_DIR, FETCH_PAGE_FIXTURE_DIR):
                target = (base / name).resolve()
                if target.is_file() and target.is_relative_to(base.resolve()):
                    self._serve(target)
                    return

            self.send_error(404, "Not Found")

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), ReadinessHandler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield httpd
    httpd.shutdown()
    httpd.server_close()
    thread.join(timeout=5)


@pytest.fixture(scope="module")
def url_for(readiness_server):
    def _url(path: str) -> str:
        return f"http://127.0.0.1:{readiness_server.server_address[1]}{path}"

    return _url


@pytest.fixture(scope="module")
def url_for_bare(bare_server):
    def _url(path: str) -> str:
        return f"http://127.0.0.1:{bare_server.server_address[1]}{path}"

    return _url


# --- CLI contract ---------------------------------------------------------------


def test_cli_outputs_json_with_four_checks(url_for):
    """agent_readiness.py <url> → JSON with all four checks, exit 0."""
    proc, data = run_script(url_for("/agent-ready.html"))
    assert proc.returncode == 0, proc.stderr
    assert isinstance(data, dict)
    for key in ("url", "status", "checks"):
        assert key in data, f"missing output key: {key}"
    for check in CHECK_KEYS:
        assert check in data["checks"], f"missing check: {check}"


def test_cli_via_runner(url_for):
    """The script is invocable through the documented runner."""
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "runner.py"),
         "agent_readiness.py", url_for("/agent-ready.html")],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert set(data["checks"]) == set(CHECK_KEYS)


def test_scheme_validation_rejects_non_http():
    """Only http/https allowed; other schemes rejected with a clear error."""
    for bad in ("file:///etc/passwd", "javascript:alert(1)", "ftp://example.com/x"):
        proc, data = run_script(bad)
        assert proc.returncode != 0
        assert data is None
        assert "scheme" in proc.stderr.lower() or "http" in proc.stderr.lower()


def test_unreachable_url_is_missing_coverage_not_zeros():
    """A fetch that cannot complete exits 2 with an error — the checks are
    never reported as zeros or estimates (repo honesty contract)."""
    proc, data = run_script("http://127.0.0.1:1/nope")
    assert proc.returncode == 2
    assert data is None
    assert "unavailable" in proc.stderr.lower()


# --- Check 1: raw HTML accessibility (measured) --------------------------------


def test_raw_html_measures_ssr_page(url_for):
    """SSR fixture: content present in raw HTML, classification quoted with
    its measurements (reuses fetch_page's measure_ssr_spa)."""
    _, data = run_script(url_for("/ssr.html"))
    raw = data["checks"]["raw_html"]
    assert raw["status"] == "measured"
    assert raw["label"] == "measured"
    ssr = raw["ssr_spa"]
    assert ssr["is_spa"] is False
    assert ssr["classification"] == "server-side rendered (SSR)"
    assert ssr["body_word_count"] > 0
    assert "raw HTML" in raw["finding"]


def test_raw_html_measures_spa_page(url_for):
    """SPA fixture: the JS-only finding is reported with the measurements —
    same evidence path as fetch_page's ssr_spa block."""
    _, data = run_script(url_for("/spa.html"))
    raw = data["checks"]["raw_html"]
    assert raw["status"] == "measured"
    ssr = raw["ssr_spa"]
    assert ssr["is_spa"] is True
    assert ssr["classification"] == "client-side (SPA)"
    assert "not execute JavaScript" in raw["finding"]


def test_raw_html_quotes_script_signal(url_for):
    """The script-tag count accompanies the classification as context."""
    _, data = run_script(url_for("/spa.html"))
    raw = data["checks"]["raw_html"]
    assert raw["script_tags"] >= 1
    assert raw["framework_root_ids"] == ["app", "root", "__next", "__nuxt"]


# --- Check 2: interactive elements (measured) -----------------------------------


def test_interactive_counts_buttons_forms_links(url_for):
    """Factual counts over the raw markup: buttons, forms, links."""
    _, data = run_script(url_for("/agent-ready.html"))
    interactive = data["checks"]["interactive"]
    assert interactive["status"] == "measured"
    assert interactive["buttons"]["count"] == 2
    assert interactive["forms"]["count"] == 1
    assert interactive["forms"]["items"][0]["action"] == "/search"
    assert interactive["forms"]["items"][0]["method"] == "get"
    assert interactive["links"]["count"] >= 2
    hrefs = [link["href"] for link in interactive["links"]["items"]]
    assert "/products" in hrefs and "/docs" in hrefs


def test_interactive_captures_aria_roles_and_labels(url_for):
    """ARIA role/label declarations on the elements are captured as found."""
    _, data = run_script(url_for("/agent-ready.html"))
    interactive = data["checks"]["interactive"]
    menu_button = next(
        b for b in interactive["buttons"]["items"] if b["text"] == "Account menu"
    )
    assert menu_button["aria_haspopup"] == "true"
    assert menu_button["aria_expanded"] == "false"
    products_link = next(
        link for link in interactive["links"]["items"]
        if link["href"] == "/products"
    )
    assert products_link["aria_label"] == "Browse all products"
    roles = {el["role"] for el in interactive["aria_role_elements"]}
    assert "status" in roles


def test_interactive_finding_does_not_claim_operability(url_for):
    """The measured finding states its boundary: raw-markup counts only,
    never an operability claim about JS-bound widgets."""
    _, data = run_script(url_for("/agent-ready.html"))
    finding = data["checks"]["interactive"]["finding"]
    assert "not" in finding and "claimed" in finding


# --- Check 3: accessibility tree (heuristic + unverified coverage) --------------


def test_accessibility_tree_is_labeled_heuristic(url_for):
    """The structural checks carry the heuristic label, never a verdict."""
    _, data = run_script(url_for("/agent-ready.html"))
    tree = data["checks"]["accessibility_tree"]
    assert tree["status"] == "heuristic"
    assert "heuristic" in tree["label"]
    assert "not a compliance verdict" in tree["label"]


def test_accessibility_tree_healthy_page_has_no_issues(url_for):
    """The labeled fixture (valid roles, labelled button, real alt, resolvable
    aria-labelledby target) produces no heuristic issues."""
    _, data = run_script(url_for("/agent-ready.html"))
    tree = data["checks"]["accessibility_tree"]
    assert tree["issues"] == []
    assert tree["summary"]["elements_with_aria_role"] >= 1


def test_accessibility_tree_flags_structural_aria_problems(url_for):
    """Each structural sanity rule fires on the problem fixture."""
    _, data = run_script(url_for("/aria-issues.html"))
    tree = data["checks"]["accessibility_tree"]
    rules = {issue["rule"] for issue in tree["issues"]}
    assert "unknown-aria-role" in rules
    assert "button-role-without-name" in rules
    assert "dangling-aria-labelledby" in rules
    assert "img-without-alt-or-label" in rules
    assert tree["issue_counts"]["unknown-aria-role"] == 1


def test_accessibility_tree_full_coverage_is_unverified_with_gap(url_for):
    """Full tree coverage is `unverified` with the tooling gap stated — the
    graceful-fallback honesty pattern, never a fabricated coverage claim."""
    _, data = run_script(url_for("/agent-ready.html"))
    coverage = data["checks"]["accessibility_tree"]["full_tree_coverage"]
    assert coverage["status"] == "unverified"
    assert "headless browser" in coverage["tooling_gap"]
    assert "extensions contract" in coverage["tooling_gap"]


# --- Check 4: WebMCP (measured when declared, unverified otherwise) -------------


def test_webmcp_detected_from_raw_html_declarations(url_for):
    """Inline registerTool declaration + mcp-server link → measured, with
    the evidence quoted and the live tool list still unverified."""
    _, data = run_script(url_for("/webmcp.html"))
    webmcp = data["checks"]["webmcp"]
    assert webmcp["status"] == "measured"
    patterns = {reg["pattern"] for reg in webmcp["registrations"]}
    assert "toolManager.registerTool" in patterns
    assert webmcp["mcp_links"][0]["href"] == "/.well-known/mcp.json"
    # The evidence window quotes the declaration (as data, bounded).
    evidence = webmcp["registrations"][0]["evidence"]
    assert "registerTool" in evidence
    assert webmcp["live_tool_list"]["status"] == "unverified"


def test_webmcp_unverified_never_zero_or_estimate(url_for_bare):
    """A page with no WebMCP declaration and no manifest on the origin:
    unverified with the capability-check reasoning stated — never "no tools"
    as a fact, never an estimate."""
    _, data = run_script(url_for_bare("/agent-ready.html"))
    webmcp = data["checks"]["webmcp"]
    assert webmcp["status"] == "unverified"
    assert webmcp["label"] == "unverified"
    finding = webmcp["finding"]
    assert "missing coverage" in finding
    assert "capability-check" in finding
    assert webmcp["live_tool_list"]["status"] == "unverified"
    # The manifest probes ran and are recorded (the 404s here are facts).
    probed = {m["url"] for m in webmcp["manifest_checks"]}
    assert any(u.endswith("/.well-known/mcp.json") for u in probed)
    assert all(m.get("found") is False for m in webmcp["manifest_checks"])


def test_webmcp_manifest_probe_finds_json_on_origin(url_for):
    """The well-known manifest paths are probed on the origin; a 200 with a
    parseable JSON body is a measured fact (found), quoted as data."""
    # The readiness server serves mcp.json at both probe paths, so every
    # page on this origin finds the manifest by probe alone.
    _, data = run_script(url_for("/agent-ready.html"))
    webmcp = data["checks"]["webmcp"]
    assert webmcp["status"] == "measured"
    assert "MCP manifest" in webmcp["finding"]
    found = [m for m in webmcp["manifest_checks"] if m.get("found")]
    assert found, f"no manifest probe found the JSON: {webmcp['manifest_checks']}"
    assert "lookup-order" in found[0]["payload_preview"]