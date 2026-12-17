#!/usr/bin/env python3
"""Sitemap crawler: site origin URL -> structured page list (JSON on stdout).

Usage:
    python scripts/runner.py sitemap_crawler.py <url> [--max-pages N]
                                                   [--rate-limit SECONDS]
                                                   [--sitemap-path PATH]

Fetches `<origin>/sitemap.xml` (falling back to `<origin>/sitemap_index.xml`),
parses `<url><loc>` entries, and emits JSON: the page list with metadata
(lastmod, changefreq, priority when present) plus skip/truncation info.

Off-domain guard: any URL whose host differs from the audited origin is
reported in `skipped` with a reason and is NEVER fetched (fixes the
predecessor's off-domain crawling, geo-seo-claude bug #102).

Stdlib only — no third-party dependencies.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

DEFAULT_MAX_PAGES = 50
DEFAULT_RATE_LIMIT = 1.0  # seconds between requests
SITEMAP_CANDIDATES = ("/sitemap.xml", "/sitemap_index.xml")
USER_AGENT = "geo-seo-skills-sitemap-crawler/1.0"
# Strip the sitemap namespace so tag matching is namespace-agnostic.
_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[1] if tag.startswith("{") else tag


def fetch(url: str, timeout: float = 15.0) -> bytes:
    """GET a URL and return the response body bytes."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def host_of(url: str) -> str:
    """Lowercased host of a URL ('' when unparseable)."""
    return (urllib.parse.urlparse(url).hostname or "").lower()


def crawl(base_url: str, *, max_pages: int, rate_limit: float,
          sitemap_path: str | None = None) -> tuple[dict, int]:
    """Crawl the site's sitemap(s); return the structured result document.

    Never fetches anything whose host differs from the audited origin.
    """
    parsed = urllib.parse.urlparse(base_url)
    if parsed.scheme not in ("http", "https") or not host_of(base_url):
        raise ValueError(f"not an http(s) URL: {base_url!r}")
    origin = f"{parsed.scheme}://{parsed.netloc}"
    origin_host = host_of(origin)

    pages: list[dict] = []
    skipped: list[dict] = []
    sitemap_urls_checked: list[str] = []
    truncated = False
    last_request = 0.0

    def throttled_get(url: str) -> bytes | None:
        """Rate-limited GET; returns None (never raises) on HTTP errors."""
        nonlocal last_request
        wait = rate_limit - (time.monotonic() - last_request)
        if wait > 0:
            time.sleep(wait)
        try:
            body = fetch(url)
        except (urllib.error.URLError, OSError) as exc:
            skipped.append({"url": url, "reason": f"fetch failed: {exc}"})
        else:
            last_request = time.monotonic()
            return body
        return None

    def record_entry(loc: str, meta: dict, source: str) -> None:
        nonlocal truncated
        host = host_of(loc)
        if host != origin_host:
            skipped.append({
                "url": loc,
                "reason": "off-domain: host {!r} differs from audited origin {!r}"
                          " — skipped, not fetched".format(host, origin_host),
                "found_in": source,
            })
            return
        if len(pages) >= max_pages:
            truncated = True
            skipped.append({
                "url": loc,
                "reason": f"max-pages cap reached ({max_pages}) — page not listed",
                "found_in": source,
            })
            return
        pages.append({
            "url": loc,
            "source": source,
            "lastmod": meta.get("lastmod"),
            "changefreq": meta.get("changefreq"),
            "priority": meta.get("priority"),
        })

    def parse_urlset(body: bytes, source: str) -> None:
        nonlocal truncated
        try:
            root = ET.fromstring(body)
        except ET.ParseError as exc:
            skipped.append({"url": source, "reason": f"XML parse error: {exc}"})
            return
        for url_el in root:
            if _strip_ns(url_el.tag) != "url":
                continue
            meta = {}
            for child in url_el:
                name = _strip_ns(child.tag)
                if name in ("lastmod", "changefreq", "priority"):
                    meta[name] = (child.text or "").strip() or None
            for loc_el in url_el:
                if _strip_ns(loc_el.tag) == "loc":
                    loc = (loc_el.text or "").strip()
                    if loc:
                        record_entry(loc, meta, source)

    def parse_index(body: bytes, source: str) -> None:
        """Handle a sitemap index: fetch each child sitemap (same off-domain guard)."""
        nonlocal truncated
        try:
            root = ET.fromstring(body)
        except ET.ParseError as exc:
            skipped.append({"url": source, "reason": f"XML parse error: {exc}"})
            return
        for sitemap_el in root:
            if _strip_ns(sitemap_el.tag) != "sitemap":
                continue
            child_loc = next(
                ((c.text or "").strip() for c in sitemap_el
                 if _strip_ns(c.tag) == "loc"),
                "",
            )
            if not child_loc:
                continue
            child_host = host_of(child_loc)
            if child_host != origin_host:
                # The off-domain guard applies to index children, not just pages.
                skipped.append({
                    "url": child_loc,
                    "reason": "off-domain: child sitemap host {!r} differs from "
                              "audited origin {!r} — skipped, not fetched"
                              .format(child_host, origin_host),
                    "found_in": source,
                })
                continue
            sitemap_urls_checked.append(child_loc)
            child_body = throttled_get(child_loc)
            if child_body is not None:
                parse_sitemap(child_body, child_loc)
            if truncated:
                return

    def parse_sitemap(body: bytes, source: str) -> None:
        """Dispatch one sitemap document: index -> children, else treat as urlset."""
        try:
            root = ET.fromstring(body)
        except ET.ParseError as exc:
            skipped.append({"url": source, "reason": f"XML parse error: {exc}"})
            return
        if _strip_ns(root.tag) == "sitemapindex":
            parse_index(body, source)
        else:
            parse_urlset(body, source)

    # Locate the sitemap: explicit path, or the standard candidates.
    candidates = (sitemap_path,) if sitemap_path else SITEMAP_CANDIDATES
    sitemap_url = None
    body = None
    for candidate in candidates:
        url = origin + (candidate if candidate.startswith("/") else "/" + candidate)
        sitemap_urls_checked.append(url)
        body = throttled_get(url)
        if body is not None:
            sitemap_url = url
            break
    if sitemap_url is None:
        return {
            "origin": origin,
            "error": "no sitemap found (tried: "
                     + ", ".join(origin + c for c in candidates) + ")",
            "sitemaps_checked": sitemap_urls_checked,
            "pages": pages,
            "skipped": skipped,
            "truncated": truncated,
        }, 1

    parse_sitemap(body, sitemap_url)
    return {
        "origin": origin,
        "sitemap_url": sitemap_url,
        "sitemaps_checked": sitemap_urls_checked,
        "pages": pages,
        "skipped": skipped,
        "truncated": truncated,
    }, 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="sitemap_crawler.py",
        description="Crawl a site's sitemap and emit the page list as JSON "
                    "(off-domain URLs are skipped, never fetched).",
    )
    parser.add_argument("url", help="audited site origin URL, e.g. https://example.com")
    parser.add_argument("--max-pages", type=int, default=DEFAULT_MAX_PAGES,
                        help=f"maximum number of pages to list (default {DEFAULT_MAX_PAGES})")
    parser.add_argument("--rate-limit", type=float, default=DEFAULT_RATE_LIMIT,
                        help=f"seconds between requests (default {DEFAULT_RATE_LIMIT})")
    parser.add_argument("--sitemap-path", default=None,
                        help="explicit sitemap path (default: try "
                             "/sitemap.xml then /sitemap_index.xml)")
    args = parser.parse_args(argv)

    try:
        result, code = crawl(args.url, max_pages=args.max_pages,
                             rate_limit=args.rate_limit,
                             sitemap_path=args.sitemap_path)
    except ValueError as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 2
    print(json.dumps(result, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))