"""Fixture-site HTTP server for pytest (stdlib only, dynamic port).

Serves tests/fixtures/site/ over real HTTP on 127.0.0.1 with an
ephemeral (port 0) binding — no mocks, no fixed ports, no conflicts.
Tests fetch through the network stack; the server only exists to give
the fixtures URLs and the redirect endpoints.
"""
from __future__ import annotations

import http.server
import threading
from pathlib import Path

SITE_DIR = Path(__file__).parent / "fixtures" / "site"

# Redirect endpoints (paths -> target path). Served by the same server.
REDIRECT_HOPS = [
    ("/redirect-start", "/redirect-mid"),
    ("/redirect-mid", "/redirect-end"),
]
REDIRECT_LOOP = "/redirect-loop"
# Final hop target: a real (tiny) page so the chain terminates on 200.
REDIRECT_END = "/redirect-end"
REDIRECT_END_BODY = b"<!DOCTYPE html><html><head><title>Redirect end</title></head><body><p>End of chain.</p></body></html>"

# Content types the fixture server serves. mojibake.html is deliberately
# served WITHOUT a charset parameter — that is the point of the fixture.
CONTENT_TYPES = {
    ".html": "text/html",
    ".txt": "text/plain",
    ".xml": "application/xml",
}


class FixtureHandler(http.server.BaseHTTPRequestHandler):
    """Serves the fixture site; overrides do_GET/do_HEAD for redirects."""

    def log_message(self, fmt, *args):  # silence per-request stderr noise
        pass

    def _redirect(self, location: str) -> None:
        self.send_response(302)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):  # noqa: N802 (http.server naming)
        path = self.path.split("?", 1)[0]
        if path == REDIRECT_LOOP:
            # Loop: the loop target redirects back to itself.
            self._redirect(REDIRECT_LOOP)
            return
        for src, dst in REDIRECT_HOPS:
            if path == src:
                self._redirect(dst)
                return
        if path == REDIRECT_END:
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(REDIRECT_END_BODY)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(REDIRECT_END_BODY)
            return
        self._serve_file(path)

    def do_HEAD(self):  # noqa: N802
        self.do_GET()

    def _serve_file(self, path: str) -> None:
        if path == "/":
            path = "/index.html"
        target = (SITE_DIR / path.lstrip("/")).resolve()
        if not target.is_file() or not target.is_relative_to(SITE_DIR.resolve()):
            self.send_error(404, "Not Found")
            return
        suffix = target.suffix
        ctype = CONTENT_TYPES.get(suffix, "application/octet-stream")
        body = target.read_bytes()
        # Fixtures reference the server URL with a {port} placeholder
        # (sitemaps, JSON-LD @graph): substitute the actually-bound port.
        if suffix in (".xml", ".html"):
            body = body.replace(b"{port}", str(self.server.server_address[1]).encode())
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)


class FixtureServer:
    """Wrapper around ThreadingHTTPServer bound to an ephemeral port."""

    def __init__(self) -> None:
        self._httpd = http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0), FixtureHandler
        )
        self._thread = threading.Thread(
            target=self._httpd.serve_forever, name="fixture-server", daemon=True
        )

    @property
    def port(self) -> int:
        return self._httpd.server_address[1]

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def url(self, path: str) -> str:
        return f"{self.base_url}{path}"

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)