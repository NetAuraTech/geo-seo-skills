"""Shared pytest helpers: fetch/parse/assert on the fixture site.

The fixture server itself is the session-scoped `fixture_server` fixture
defined in tests/conftest.py. Fetch uses stdlib urllib (no third-party
HTTP dependency): the tests really go over the network stack to the local
fixture server — no network-level mocks anywhere in this repo's test
suite (see spec #1, "Testing Decisions").
"""
from __future__ import annotations

import urllib.error
import urllib.request
from html.parser import HTMLParser

from tests.server import FixtureServer


class _TextExtractor(HTMLParser):
    """Collects visible text, optionally excluding hidden/off-screen subtrees."""

    def __init__(self, skip_hidden: bool = False) -> None:
        super().__init__(convert_charrefs=True)
        self.chunks: list[str] = []
        self._skip_hidden = skip_hidden
        self._hidden_depth = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if self._skip_hidden and tag == "div":
            style = (attrs.get("style") or "").replace(" ", "").lower()
            if "left:-9999px" in style or "display:none" in style:
                self._hidden_depth += 1

    def handle_endtag(self, tag):
        if self._skip_hidden and tag == "div" and self._hidden_depth > 0:
            self._hidden_depth -= 1

    def handle_data(self, data):
        if not (self._skip_hidden and self._hidden_depth > 0):
            self.chunks.append(data)

    def text(self) -> str:
        return " ".join("".join(self.chunks).split())


def visible_text(html: str, *, skip_hidden: bool = False) -> str:
    """Visible text of an HTML document (hidden/off-screen subtrees optional)."""
    p = _TextExtractor(skip_hidden=skip_hidden)
    p.feed(html)
    return p.text()


def root_div_text(html: str, root_ids=("app", "root", "__next", "__nuxt")) -> str:
    """Text inside the first SPA root div (#app/#root/__next/__nuxt), '' if none."""

    class _RootText(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.inside = 0
            self.chunks: list[str] = []

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == "div" and attrs.get("id") in root_ids:
                self.inside += 1

        def handle_endtag(self, tag):
            if tag == "div" and self.inside > 0:
                self.inside -= 1

        def handle_data(self, data):
            if self.inside > 0:
                self.chunks.append(data)

    p = _RootText()
    p.feed(html)
    return " ".join("".join(p.chunks).split())


def fetch(server: FixtureServer, path: str) -> "FetchResult":
    """GET a fixture path over real HTTP; returns status/headers/body/url."""
    url = server.url(path)
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            return FetchResult(
                url=resp.url,
                status=resp.status,
                headers=dict(resp.headers),
                body=resp.read(),
            )
    except urllib.error.HTTPError as e:
        return FetchResult(url=url, status=e.code, headers=dict(e.headers), body=e.read())


def fetch_text(server: FixtureServer, path: str) -> "FetchResult":
    """GET with latin-1 (byte-preserving) decode — safe for mojibake fixtures."""
    r = fetch(server, path)
    r.text = r.body.decode("latin-1")
    return r


def fetch_json(server: FixtureServer, path: str) -> "FetchResult":
    """GET with utf-8 decode (for JSON-LD pages and XML sitemaps)."""
    r = fetch(server, path)
    r.text = r.body.decode("utf-8")
    return r


class FetchResult:
    def __init__(self, url: str, status: int, headers: dict, body: bytes):
        self.url = url
        self.status = status
        self.headers = headers
        self.body = body
        self.text = ""  # filled by fetch_text/fetch_json

    def json(self):
        import json

        return json.loads(self.text)


def redirect_chain(server: FixtureServer, path: str, max_hops: int = 10):
    """Follow redirects manually (no auto-follow): list of (status, location)."""

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    opener = urllib.request.build_opener(NoRedirect)
    chain = []
    url = server.url(path)
    for _ in range(max_hops):
        try:
            resp = opener.open(url, timeout=10)
            resp.close()
            chain.append((resp.status, None))
            break
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 303, 307, 308):
                chain.append((e.code, e.headers.get("Location")))
                url = server.base_url + e.headers.get("Location", "/")
            else:
                chain.append((e.code, None))
                break
    return chain