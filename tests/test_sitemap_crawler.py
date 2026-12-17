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