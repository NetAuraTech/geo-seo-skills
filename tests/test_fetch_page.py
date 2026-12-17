"""Tests for scripts/fetch_page.py — ticket #5.

Behavioral tests at the CLI seam (spec #1, "Testing Decisions"): input
URL → JSON output. No internal function structure is asserted; no
network-level mocks — everything goes over real HTTP to the local
fixture server. Fixtures live in tests/fixtures/fetch_page/ (separate
from tests/fixtures/site/ to avoid colliding with the #9 harness).
"""
from __future__ import annotations

import json
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "fetch_page.py"
FIXTURE_DIR = Path(__file__).parent / "fixtures" / "fetch_page"


def run_script(url: str):
    """Invoke fetch_page.py as a CLI; return (CompletedProcess, parsed JSON)."""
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
def fetch_page_server():
    """A second ThreadingHTTPServer for fetch_page's own fixtures.

    Serves tests/fixtures/fetch_page/ with per-path Content-Type control
    (charset parameter or not) and custom security headers, which the
    shared #9 fixture server deliberately does not do.
    """
    import http.server
    import threading

    class FetchPageHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def do_GET(self):  # noqa: N802
            path = self.path.split("?", 1)[0]

            if path == "/redirect-chain-start":
                self.send_response(301)
                self.send_header("Location", "/redirect-chain-mid")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if path == "/redirect-chain-mid":
                self.send_response(302)
                self.send_header("Location", "/redirect-chain-end")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if path == "/redirect-chain-end":
                body = b"<!DOCTYPE html><html><head><title>Chain end</title></head><body>End.</body></html>"
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if path == "/redirect-loop":
                self.send_response(302)
                self.send_header("Location", "/redirect-loop")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if path == "/security-headers.html":
                body = (FIXTURE_DIR / "security-headers.html").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header(
                    "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
                )
                self.send_header(
                    "Content-Security-Policy", "default-src 'self'"
                )
                self.send_header("X-Frame-Options", "DENY")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
                self.send_header("Permissions-Policy", "geolocation=()")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if path == "/mojibake-latin1.html":
                # latin-1 bytes WITH the charset declared in the header —
                # header-driven detection path.
                body = (FIXTURE_DIR / "mojibake-latin1.html").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=iso-8859-1")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if path == "/extraction.html":
                body = (FIXTURE_DIR / "extraction.html").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            # Default: serve a file from the fixture dir as utf-8 html.
            target = (FIXTURE_DIR / path.lstrip("/")).resolve()
            fixture_root = FIXTURE_DIR.resolve()
            if not target.is_file() or not target.is_relative_to(fixture_root):
                self.send_error(404, "Not Found")
                return
            body = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FetchPageHandler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield httpd
    httpd.shutdown()
    httpd.server_close()
    thread.join(timeout=5)


@pytest.fixture(scope="module")
def fp_url(fetch_page_server):
    def _url(path: str) -> str:
        return f"http://127.0.0.1:{fetch_page_server.server_address[1]}{path}"

    return _url


# --- CLI contract --------------------------------------------------------------


def test_cli_outputs_json(fp_url):
    """fetch_page.py <url> → structured JSON on stdout, exit 0."""
    proc, data = run_script(fp_url("/extraction.html"))
    assert proc.returncode == 0, proc.stderr
    assert isinstance(data, dict)
    for key in (
        "url",
        "status",
        "charset",
        "title",
        "meta",
        "canonical",
        "headings",
        "links",
        "images",
        "jsonld",
        "security_headers",
        "redirect_chain",
        "ssr_spa",
        "word_count",
    ):
        assert key in data, f"missing output key: {key}"


def test_cli_via_runner(fp_url):
    """The script is invocable through the documented runner."""
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "runner.py"),
         "fetch_page.py", fp_url("/extraction.html")],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["title"] == "Extraction fixture page"


# --- extraction ----------------------------------------------------------------


def test_extraction_title_meta_canonical(fp_url):
    """title, meta (name + property), canonical."""
    _, data = run_script(fp_url("/extraction.html"))
    assert data is not None
    assert data["title"] == "Extraction fixture page"
    meta = data["meta"]
    meta_str = json.dumps(meta, ensure_ascii=False)
    # name-based meta
    assert "description" in meta_str
    assert "A page exercising extraction." in meta_str
    # property-based (OpenGraph) meta
    assert "og:title" in meta_str
    assert "Extraction fixture — OG" in meta_str
    # canonical
    assert data["canonical"] == "https://example.com/extraction"


def test_extraction_headings_h1_to_h6(fp_url):
    """Headings H1-H6 extracted per level."""
    _, data = run_script(fp_url("/extraction.html"))
    headings = data["headings"]
    # Every level 1..6 present in the fixture
    assert set(headings.keys()) == {"h1", "h2", "h3", "h4", "h5", "h6"}
    assert headings["h1"] == ["Main heading"]
    assert headings["h3"] == ["Third level", "Another third"]


def test_extraction_links_internal_external(fp_url):
    """Links split internal (same host) vs external (other host)."""
    _, data = run_script(fp_url("/extraction.html"))
    links = data["links"]
    internal_hrefs = [l["href"] for l in links["internal"]]
    external_hrefs = [l["href"] for l in links["external"]]
    # Same-host absolute + root-relative are internal
    assert any(h.endswith("/about") for h in internal_hrefs)
    assert "/contact" in internal_hrefs
    # Other host is external
    assert any("example.org" in h for h in external_hrefs)
    # Fragments / javascript: / mailto: are skipped
    assert not any(h.startswith("#") for h in internal_hrefs + external_hrefs)
    assert not any(h.startswith("javascript:") for h in internal_hrefs + external_hrefs)
    assert not any(h.startswith("mailto:") for h in internal_hrefs + external_hrefs)


def test_extraction_images_attributes(fp_url):
    """Images carry src, alt, width, height, loading."""
    _, data = run_script(fp_url("/extraction.html"))
    images = data["images"]
    assert len(images) == 2
    photo = next(i for i in images if i["src"] == "/img/photo.jpg")
    assert photo == {
        "src": "/img/photo.jpg",
        "alt": "A photo",
        "width": "800",
        "height": "600",
        "loading": "lazy",
    }
    logo = next(i for i in images if i["src"] == "/img/logo.png")
    assert logo["alt"] == ""
    assert logo["width"] is None


# --- JSON-LD @graph ------------------------------------------------------------


def test_jsonld_graph_flattened_entities(fp_url):
    """@graph flattening: each entity is its own block with its @type."""
    _, data = run_script(fp_url("/jsonld-graph.html"))
    blocks = data["jsonld"]
    assert isinstance(blocks, list)
    # The fixture's @graph holds 3 entities: Organization, WebPage, Article
    # (plus a separate plain Product block — checked in its own test)
    types = [b.get("@type") for b in blocks]
    assert types[:3] == ["Organization", "WebPage", "Article"]
    # No @graph wrapper survives flattening
    assert all("@graph" not in b for b in blocks)
    # Entity content is preserved
    org = next(b for b in blocks if b["@type"] == "Organization")
    assert org["name"] == "Fetch Page Org"


def test_jsonld_top_level_object_not_graph(fp_url):
    """A plain (non-@graph) JSON-LD object is returned as one block."""
    _, data = run_script(fp_url("/jsonld-plain.html"))
    blocks = data["jsonld"]
    assert len(blocks) == 1
    assert blocks[0]["@type"] == "Person"
    assert blocks[0]["name"] == "Plain Author"


def test_jsonld_list_of_entities(fp_url):
    """A JSON-LD top-level LIST is handled: each item becomes a block."""
    _, data = run_script(fp_url("/jsonld-list.html"))
    blocks = data["jsonld"]
    types = [b.get("@type") for b in blocks]
    assert types == ["FAQPage", "BreadcrumbList"]


def test_jsonld_multiple_script_blocks(fp_url):
    """Multiple <script type=application/ld+json> blocks are all extracted."""
    _, data = run_script(fp_url("/jsonld-graph.html"))
    # The fixture has 2 blocks: one @graph + one plain Product
    types = [b.get("@type") for b in data["jsonld"]]
    assert "Product" in types


# --- SSR/SPA detection ---------------------------------------------------------


def test_spa_detected_client_side(fp_url):
    """SPA fixture: empty #root div → client-side only classification."""
    _, data = run_script(fp_url("/spa.html"))
    ssr = data["ssr_spa"]
    assert ssr["is_spa"] is True
    assert ssr["root_text_length"] < 50
    assert ssr["root_word_count"] < 200


def test_ssr_detected_server_side(fp_url):
    """SSR fixture: > 50 chars rendered text, no framework div → SSR."""
    _, data = run_script(fp_url("/ssr.html"))
    ssr = data["ssr_spa"]
    assert ssr["is_spa"] is False
    assert ssr["body_text_length"] > 50


def test_spa_measurement_before_decomposition(fp_url):
    """The measurement happens BEFORE non-content elements are decomposed:
    a page whose #app div holds the ONLY substantial text (plus nav/footer
    that a decomposition pass would remove) must still measure that text."""
    _, data = run_script(fp_url("/spa-with-chrome.html"))
    ssr = data["ssr_spa"]
    # #app contains 60+ chars of text; nav/footer would be decomposed away
    # in a content-extraction pass — the measurement must see them.
    assert ssr["root_text_length"] >= 50
    assert ssr["is_spa"] is False  # root div has enough text → not client-only


# --- charset --------------------------------------------------------------------


def test_charset_from_content_type_header(fp_url):
    """Charset declared in the Content-Type header is honored (no mojibake)."""
    _, data = run_script(fp_url("/mojibake-latin1.html"))
    # Header says iso-8859-1; the bytes are latin-1 → "Café" decodes cleanly
    assert "\ufffd" not in data["title"]
    assert "Café" in data["title"]


def test_charset_sniffing_fallback_no_mojibake(fixture_server):
    """No charset anywhere (header + meta): content sniffing recovers the
    intended text — the exact mojibake bug from the predecessor repo."""
    _, data = run_script(fixture_server.url("/mojibake.html"))
    assert "\ufffd" not in data["title"], f"mojibake in title: {data['title']!r}"
    # The fixture's intended text (latin-1 bytes): "Café naïve — mojibake fixture"
    assert "Café" in data["title"]
    assert "naïve" in data["title"]


def test_charset_utf8_pages_still_work(fixture_server):
    """Normal utf-8 pages with declared charset keep working."""
    _, data = run_script(fixture_server.url("/cjk.html"))
    assert "CJK" in data["title"]


# --- CJK word counting ----------------------------------------------------------


def test_cjk_word_count_is_character_based(fixture_server):
    """CJK text counts characters individually (not space-split).

    The fixture page mixes English and Japanese. Space-split would see
    almost nothing in the Japanese paragraphs; per-character counting
    sees every token. The count must exceed 20 (the fixture has ~100 CJK
    chars) and exceed the pure space-split count by a wide margin.
    """
    _, data = run_script(fixture_server.url("/cjk.html"))
    wc = data["word_count"]
    # Space-split on the whole page text would count ~15-20 tokens; the
    # CJK-aware count adds every CJK character individually.
    assert wc > 100, f"CJK-aware count too low: {wc}"


def test_latin_word_count_space_split(fp_url):
    """Non-CJK text still counts whitespace-split words."""
    html = (
        "<!DOCTYPE html><html><head><title>Eng</title></head>"
        "<body><p>one two three four five six seven eight nine ten</p>"
        "</body></html>"
    )
    (FIXTURE_DIR / "english.html").write_text(html)
    try:
        _, data = run_script(fp_url("/english.html"))
        # 1 title word + 10 body words
        assert data["word_count"] >= 10
    finally:
        (FIXTURE_DIR / "english.html").unlink()


# --- redirect chain --------------------------------------------------------------


def test_redirect_chain_traced_per_hop(fp_url):
    """Two hops (301, 302) then 200: chain has status + URL per hop."""
    _, data = run_script(fp_url("/redirect-chain-start"))
    chain = data["redirect_chain"]
    assert len(chain) == 3
    statuses = [h["status"] for h in chain]
    assert statuses == [301, 302, 200]
    # Every hop records the URL it was fetched from
    assert chain[0]["url"].endswith("/redirect-chain-start")
    assert chain[1]["url"].endswith("/redirect-chain-mid")
    assert chain[2]["url"].endswith("/redirect-chain-end")
    # Final page is the chain end
    assert data["title"] == "Chain end"
    assert data["url"].endswith("/redirect-chain-end")


def test_redirect_loop_detected(fp_url):
    """A redirect to itself is detected as a loop, not followed forever."""
    proc, data = run_script(fp_url("/redirect-loop"))
    assert proc.returncode != 0
    combined = (proc.stdout + proc.stderr).lower()
    assert "loop" in combined


# --- security headers -------------------------------------------------------------


def test_security_headers_extracted(fp_url):
    """HSTS, CSP, X-Frame-Options, X-Content-Type-Options, Referrer-Policy,
    Permissions-Policy are extracted from the response."""
    _, data = run_script(fp_url("/security-headers.html"))
    headers = data["security_headers"]
    assert headers["Strict-Transport-Security"] == "max-age=31536000; includeSubDomains"
    assert headers["Content-Security-Policy"] == "default-src 'self'"
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert headers["Permissions-Policy"] == "geolocation=()"


def test_security_headers_absent_is_empty_dict(fp_url):
    """No security headers in the response → empty dict, not missing key."""
    _, data = run_script(fp_url("/extraction.html"))
    assert data["security_headers"] == {}


# --- scheme validation ---------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_url",
    [
        "file:///etc/passwd",
        "javascript:alert(1)",
        "ftp://example.com/file",
        "data:text/html,<script>alert(1)</script>",
        "not-a-url",
    ],
)
def test_scheme_validation_rejects_non_http(bad_url):
    """Only http/https allowed; other schemes rejected with a clear error."""
    proc, data = run_script(bad_url)
    assert proc.returncode != 0
    assert data is None
    assert "scheme" in proc.stderr.lower() or "http" in proc.stderr.lower()


def test_scheme_validation_accepts_http_and_https(fp_url):
    """http:// and https:// pass validation (connection failure ≠ scheme error)."""
    proc, _ = run_script(fp_url("/extraction.html"))
    assert proc.returncode == 0, proc.stderr
    # https to a non-routable host: fails at the network layer, not scheme
    proc2, _ = run_script("https://127.0.0.1:1/")
    assert proc2.returncode != 0
    assert "scheme" not in proc2.stderr.lower()