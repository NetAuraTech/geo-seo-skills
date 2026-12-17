"""CLI tests for scripts/sitemap_crawler.py — the "scripts seam" from the spec.

The crawler is tested as a black box through `python scripts/runner.py
sitemap_crawler.py <url> ...`: inputs are a site origin URL + flags, the
output is structured JSON on stdout (page list with metadata, skipped
off-domain URLs with reasons, cap/truncation info). Sitemaps are served by a
module-local ThreadingHTTPServer over real HTTP (the #9 fixture site has no
plain urlset, and the shared server/harness is off-limits for this ticket).
Each fixture subdirectory under tests/fixtures/sitemap/ is served as its own
site origin.
"""

from __future__ import annotations

import http.server
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
RUNNER = REPO_ROOT / "scripts" / "runner.py"
SITEMAP_ROOT = Path(__file__).parent / "fixtures" / "sitemap"


class SitemapFileHandler(http.server.BaseHTTPRequestHandler):
    """Serves a fixture directory with {port} substitution."""

    root = SITEMAP_ROOT  # per-server class attribute (see SitemapServer)

    def log_message(self, fmt, *args):  # silence per-request stderr noise
        pass

    def do_GET(self):  # noqa: N802 (http.server naming)
        root = type(self).root.resolve()
        target = (root / self.path.lstrip("/")).resolve()
        if not target.is_file() or not target.is_relative_to(root):
            self.send_error(404, "Not Found")
            return
        body = target.read_bytes().replace(
            b"{port}", str(self.server.server_address[1]).encode()
        )
        self.send_response(200)
        self.send_header("Content-Type", "application/xml")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class SitemapServer:
    """ThreadingHTTPServer on an ephemeral port serving one fixture directory."""

    def __init__(self, fixture_dir: Path) -> None:
        handler = type("Handler", (SitemapFileHandler,), {"root": fixture_dir})
        self._httpd = http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0), handler
        )
        self._thread = threading.Thread(
            target=self._httpd.serve_forever,
            name=f"sitemap-server-{fixture_dir.name}",
            daemon=True,
        )

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self._httpd.server_address[1]}"

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)


@pytest.fixture
def site(tmp_path):
    """Serve one named fixture subdirectory as a site; stops after the test."""
    def _serve(fixture_name: str):
        server = SitemapServer(SITEMAP_ROOT / fixture_name)
        server.start()
        return server
    servers = []

    def factory(fixture_name: str):
        server = _serve(fixture_name)
        servers.append(server)
        return server

    yield factory
    for server in servers:
        server.stop()


def run_crawler(base_url: str, *extra_args: str) -> subprocess.CompletedProcess:
    """Invoke the crawler through the runner as a CLI; return CompletedProcess."""
    return subprocess.run(
        [
            sys.executable,
            str(RUNNER),
            "sitemap_crawler.py",
            base_url,
            "--rate-limit",
            "0",
            *extra_args,
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )


def run_json(base_url: str, *extra_args: str) -> dict:
    """Run the crawler and return the parsed JSON stdout document."""
    result = run_crawler(base_url, *extra_args)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_simple_sitemap_lists_pages_with_metadata(site):
    """A plain <urlset> served at /sitemap.xml yields pages with metadata."""
    server = site("simple")
    doc = run_json(server.base_url)

    pages = doc["pages"]
    assert len(pages) == 3
    by_url = {p["url"]: p for p in pages}
    base = server.base_url

    home = by_url[f"{base}/index.html"]
    assert home["lastmod"] == "2026-01-10"
    assert home["changefreq"] == "daily"
    assert home["priority"] == "1.0"

    about = by_url[f"{base}/about.html"]
    assert about["lastmod"] == "2026-02-02"
    assert about["changefreq"] is None
    assert about["priority"] is None

    pricing = by_url[f"{base}/pricing"]
    assert pricing["lastmod"] is None


def test_sitemap_index_falls_back_and_fetches_child_sitemaps(site):
    """With no /sitemap.xml, /sitemap_index.xml is used and children are crawled."""
    server = site("index")
    doc = run_json(server.base_url)
    base = server.base_url

    assert doc["sitemap_url"] == f"{base}/sitemap_index.xml"
    assert f"{base}/child-one.xml" in doc["sitemaps_checked"]
    assert f"{base}/child-two.xml" in doc["sitemaps_checked"]

    urls = {p["url"] for p in doc["pages"]}
    assert urls == {f"{base}/index.html", f"{base}/docs/intro", f"{base}/contact"}
    # Metadata survived the index -> child hop.
    by_url = {p["url"]: p for p in doc["pages"]}
    assert by_url[f"{base}/index.html"]["lastmod"] == "2026-01-15"
    assert by_url[f"{base}/docs/intro"]["priority"] == "0.8"
    assert not doc["truncated"]


def test_off_domain_urls_are_skipped_with_reason_and_never_fetched(site):
    """Headline guard: URLs on another host are reported as skipped, not crawled."""
    server = site("index")
    doc = run_json(server.base_url)

    reasons = {s["url"]: s["reason"] for s in doc["skipped"]}
    off_domain = "https://cdn.example.com/off-domain-page.html"
    assert off_domain in reasons
    assert "off-domain" in reasons[off_domain].lower()
    # The off-domain URL is reported but never listed as a page.
    assert off_domain not in {p["url"] for p in doc["pages"]}


def test_off_domain_index_child_is_never_fetched(site):
    """The off-domain guard applies to sitemap-index children, not just pages."""
    server = site("offdomain")
    doc = run_json(server.base_url)

    reasons = {s["url"]: s["reason"] for s in doc["skipped"]}
    evil_child = "https://evil.example.net/malicious-sitemap.xml"
    assert evil_child in reasons
    assert "off-domain" in reasons[evil_child].lower()
    # The evil child must not appear among fetched sitemaps.
    assert evil_child not in doc["sitemaps_checked"]

    # The in-domain child was still crawled; its lookalike-host URL was skipped.
    assert {p["url"] for p in doc["pages"]} == {f"{server.base_url}/index.html"}
    lookalike = "http://sub.127.0.0.1.evil.example.net/lookalike"
    assert lookalike in reasons
    assert "off-domain" in reasons[lookalike].lower()


def test_origin_with_trailing_path_still_works(site):
    """A URL past the origin (e.g. https://example.com/blog) still anchors the crawl."""
    server = site("simple")
    doc = run_json(server.base_url + "/blog/")

    assert doc["origin"] == server.base_url
    assert len(doc["pages"]) == 3


def test_max_pages_cap_truncates_with_truncated_flag(site):
    """--max-pages caps the page list; dropped pages are reported, flag set."""
    server = site("cap")
    doc = run_json(server.base_url, "--max-pages", "3")

    assert len(doc["pages"]) == 3
    assert [p["url"] for p in doc["pages"]] == [
        f"{server.base_url}/page-01",
        f"{server.base_url}/page-02",
        f"{server.base_url}/page-03",
    ]
    assert doc["truncated"] is True
    dropped = {s["url"] for s in doc["skipped"] if "cap" in s["reason"]}
    assert dropped == {
        f"{server.base_url}/page-04",
        f"{server.base_url}/page-05",
        f"{server.base_url}/page-06",
        f"{server.base_url}/page-07",
        f"{server.base_url}/page-08",
        f"{server.base_url}/page-09",
        f"{server.base_url}/page-10",
    }


def test_no_cap_truncation_flag_when_under_the_limit(site):
    """A sitemap smaller than the cap is reported complete, not truncated."""
    server = site("cap")
    doc = run_json(server.base_url)

    assert len(doc["pages"]) == 10
    assert doc["truncated"] is False


def test_rate_limit_spaces_out_requests(site):
    """--rate-limit enforces a minimum gap between HTTP requests (index + 2 children)."""
    server = site("index")
    started = time.monotonic()
    doc = run_json(server.base_url, "--rate-limit", "0.4")
    elapsed = time.monotonic() - started

    # 3 requests (index + child-one + child-two) => at least 2 gaps of 0.4s.
    assert elapsed >= 0.8, f"rate limit not honored: {elapsed:.2f}s for 3 requests"
    assert len(doc["pages"]) == 3