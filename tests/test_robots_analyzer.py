"""CLI tests for scripts/robots_analyzer.py (ticket #8).

Seam: the script's public CLI — input URL, JSON output on stdout.
Each robots variant is served over real HTTP by a local stdlib server
(this module owns its servers; the shared #9 fixture server is untouched).
"""
import http.server
import json
import subprocess
import sys
import threading
from pathlib import Path


class _RobotsHandler(http.server.BaseHTTPRequestHandler):
    """Serves a single robots.txt body over HTTP (stdlib ThreadingHTTPServer).

    Local to this test module: the shared #9 fixture server (tests/server.py)
    serves tests/fixtures/site/ only, and this ticket must not modify it —
    so robots variants get their own ephemeral-port server here.
    """

    robots_body = b""

    def log_message(self, fmt, *args):
        pass

    def do_GET(self):  # noqa: N802
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(self.robots_body)))
        self.end_headers()
        self.wfile.write(self.robots_body)


class _SignalHandler(_RobotsHandler):
    """Serves a robots body plus a Content-Signal response header."""

    signal_header = "ai-train=no, search=yes"

    def do_GET(self):  # noqa: N802
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(self.robots_body)))
        self.send_header("Content-Signal", self.signal_header)
        self.end_headers()
        self.wfile.write(self.robots_body)


REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "robots_analyzer.py"
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "robots"


class _Server:
    """Ephemeral-port HTTP server wrapping a handler class."""

    def __init__(self, handler_cls):
        self._httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        self._thread = threading.Thread(
            target=self._httpd.serve_forever, name="robots-test-server", daemon=True
        )

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self._httpd.server_address[1]}"

    def start(self):
        self._thread.start()

    def stop(self):
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)


def run_analyzer(url, timeout=15):
    """Run the analyzer CLI and return (returncode, stdout, stderr)."""
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), url],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    return proc.returncode, proc.stdout, proc.stderr


def analyze_fixture(fixture_name: str) -> dict:
    """Serve one robots fixture as /robots.txt, run the CLI, return JSON."""
    _RobotsHandler.robots_body = (FIXTURES / fixture_name).read_bytes()
    server = _Server(_RobotsHandler)
    server.start()
    try:
        rc, stdout, stderr = run_analyzer(server.base_url + "/")
        assert rc == 0, stderr
        return json.loads(stdout)
    finally:
        server.stop()


def test_synced_bot_list_covers_reference_exclusions():
    """The AI_CRAWLERS list is synced from the canonical reference
    (skills/ai-crawlers/references/crawlers.md): bots the reference
    documents are present with the reference's capability class, and
    bots the reference deliberately OMITS (undocumented, never guessed)
    are absent."""
    data = analyze_fixture("robots-basic.txt")
    by_name = {b["bot"]: b for b in data["bots"]}

    # Bots the reference documents are present, with the reference's class.
    assert by_name["Google-Agent"]["capability"] == "user_triggered"
    assert by_name["Google-GeminiNotebook"]["capability"] == "user_triggered"
    assert by_name["Meta-WebIndexer"]["capability"] == "search_citability"
    assert by_name["Meta-ExternalAgent"]["capability"] == "training"
    assert by_name["Meta-ExternalFetcher"]["capability"] == "user_triggered"
    assert by_name["FacebookExternalHit"]["capability"] == "user_triggered"
    # GoogleOther is the reference's "research / internal products" bot —
    # never tagged training (the review's mis-tag finding).
    assert by_name["GoogleOther"]["capability"] != "training"

    # Bots the reference OMITS as undocumented are never guessed here.
    for omitted in ("Amazonbot", "FacebookBot", "Applebot",
                    "Applebot-Extended", "Bytespider", "cohere-ai"):
        assert omitted not in by_name, (
            f"{omitted} is omitted by the canonical reference and must "
            "not appear in the analyzer's bot list"
        )


def test_cli_basic_fixture_per_bot_statuses():
    data = analyze_fixture("robots-basic.txt")

    bots = data["bots"]
    assert isinstance(bots, list)
    by_name = {b["bot"]: b for b in bots}

    # Bot from the hardcoded AI-crawler list, blocked by its own group.
    gpt = by_name["GPTBot"]
    assert gpt["status"] == "BLOCKED"
    assert gpt["capability"] == "training"

    # Bots not named: the "*" group governs them; Disallow: /private/
    # is path-scoped, so the effective policy is PARTIAL.
    claude = by_name["ClaudeBot"]
    assert claude["status"] == "PARTIAL"
    assert claude["capability"] == "training"

    # Per-bot entries carry the governed capability, never conflated.
    capabilities = {b["bot"]: b["capability"] for b in bots}
    assert capabilities["OAI-SearchBot"] == "search_citability"
    assert capabilities["ChatGPT-User"] == "user_triggered"
    assert capabilities["Claude-SearchBot"] == "search_citability"
    assert capabilities["Claude-User"] == "user_triggered"
    assert capabilities["Google-Extended"] == "training"

    # Full hardcoded bot list (T2 reference, ticket #6 — synced-from note).
    assert set(by_name) == {
        "GPTBot", "OAI-SearchBot", "ChatGPT-User",
        "ClaudeBot", "Claude-SearchBot", "Claude-User",
        "PerplexityBot", "Perplexity-User",
        "Googlebot", "Google-Extended", "GoogleOther",
        "Google-Agent", "Google-GeminiNotebook",
        "Meta-WebIndexer", "Meta-ExternalAgent",
        "Meta-ExternalFetcher", "FacebookExternalHit",
        "CCBot",
    }

    # Flags and top-level shape.
    assert data["cloudflare_managed"] is False
    assert "content_signals" in data
    assert "sitemaps" in data
    assert data["errors"] == []
    assert data["robots_url"].endswith("/robots.txt")
    assert data["fetched"] is True


def test_cloudflare_managed_flag():
    """Cloudflare-managed robots: the managed-content marker sets the flag,
    and per-bot statuses still reflect the managed blocks."""
    data = analyze_fixture("robots-cloudflare-managed.txt")
    assert data["cloudflare_managed"] is True
    by_name = {b["bot"]: b for b in data["bots"]}
    assert by_name["GPTBot"]["status"] == "BLOCKED"
    assert by_name["ClaudeBot"]["status"] == "BLOCKED"
    # Wildcard group fully open (empty Disallow): ALLOWED, not blocked.
    assert by_name["PerplexityBot"]["status"] == "ALLOWED"


def test_wildcard_group_partial_and_specific():
    """Wildcard-disallow makes unmentioned bots PARTIAL (path-constrained);
    a bot with its own specific group is evaluated on that group only."""
    data = analyze_fixture("robots-wildcard-partial.txt")
    by_name = {b["bot"]: b for b in data["bots"]}

    # Googlebot has a specific group disallowing one path: PARTIAL.
    assert by_name["Googlebot"]["status"] == "PARTIAL"
    # Unmentioned bots fall under the wildcard group: one disallowed path,
    # one allowed path -> PARTIAL (path-scoped, not a full block).
    assert by_name["GPTBot"]["status"] == "PARTIAL"
    assert by_name["ClaudeBot"]["status"] == "PARTIAL"


def test_wildcard_full_block_is_blocked_by_wildcard():
    """A `*` group with Disallow: / and no specific group for the bot:
    BLOCKED_BY_WILDCARD (distinct from a named-group BLOCKED)."""
    data = analyze_fixture("robots-wildcard-full.txt")
    by_name = {b["bot"]: b for b in data["bots"]}
    assert by_name["GPTBot"]["status"] == "BLOCKED_BY_WILDCARD"
    assert by_name["Googlebot"]["status"] == "BLOCKED_BY_WILDCARD"


def test_content_signal_in_robots_body():
    """Content-Signal: directive inside robots body is parsed with
    key/value validation (IETF draft content-signals)."""
    data = analyze_fixture("robots-signal-sitemap.txt")
    assert data["content_signals"] == {"ai-train": "no", "search": "yes"}
    assert data["content_signal_warnings"] == []


def test_content_signal_unknown_key_warns():
    """Unknown Content-Signal keys pass through but carry a warning."""
    data = analyze_fixture("robots-signal-unknown.txt")
    assert data["content_signals"]["ai-train"] == "no"
    assert data["content_signals"]["mystery-key"] == "yes"
    assert any("mystery-key" in w for w in data["content_signal_warnings"])


def test_sitemap_extraction_with_split_label():
    """Sitemap: lines parse defensively — including the case where the
    label splits "http" across lines and a URL wraps onto the next one."""
    data = analyze_fixture("robots-sitemap-split.txt")
    sitemaps = data["sitemaps"]
    # Label split across lines ("Sitem" / "ap: ...").
    assert "https://example.com/sitemap-index.xml" in sitemaps
    # "Sitemap:" alone, URL wrapped onto the next line.
    assert "https://example.com/sitemap-news.xml" in sitemaps
    # Scheme split across lines ("htt" / "ps://...").
    assert "https://example.com/split-scheme.xml" in sitemaps


def test_network_error_is_clear_error_json():
    """An unreachable origin: clear error JSON on stdout, exit code 2."""
    rc, stdout, stderr = run_analyzer("http://127.0.0.1:1/")
    data = json.loads(stdout)
    assert rc == 2
    assert data["fetched"] is False
    assert data["errors"], "network error must be reported in errors[]"
    assert any("127.0.0.1" in e for e in data["errors"])
    by_name = {b["bot"]: b for b in data["bots"]}
    assert all(b["status"] == "NOT_MENTIONED" for b in data["bots"])


def test_404_empty_policy():
    """An origin that answers 404 for /robots.txt: empty policy, all bots
    NOT_MENTIONED, no errors, exit 0 (404 is a valid answer)."""
    # A server that 404s everything (no /robots.txt route).
    class _NotFoundHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def do_GET(self):  # noqa: N802
            self.send_error(404, "Not Found")

    server = _Server(_NotFoundHandler)
    server.start()
    try:
        rc, stdout, stderr = run_analyzer(server.base_url + "/")
        data = json.loads(stdout)
        assert rc == 0, stderr
        assert data["fetched"] is False
        assert data["status_code"] == 404
        assert data["errors"] == []
        assert data["sitemaps"] == []
        assert data["cloudflare_managed"] is False
        by_name = {b["bot"]: b for b in data["bots"]}
        assert all(b["status"] == "NOT_MENTIONED" for b in data["bots"])
        assert len(data["bots"]) == 18
    finally:
        server.stop()


def test_invalid_url_is_clear_error():
    """A non-URL argument: clear error on stderr, exit 2, no traceback."""
    rc, stdout, stderr = run_analyzer("not-a-url")
    assert rc == 2
    assert "error" in stderr.lower()
    assert stdout == ""


def test_read_only_never_writes():
    """The analyzer only GETs: the served file is never modified. (The
    analyzer has no write path at all — it opens one GET per run.)"""
    _RobotsHandler.robots_body = (FIXTURES / "robots-basic.txt").read_bytes()
    before = (FIXTURES / "robots-basic.txt").read_bytes()
    server = _Server(_RobotsHandler)
    server.start()
    try:
        rc, stdout, stderr = run_analyzer(server.base_url + "/")
        assert rc == 0, stderr
        after = (FIXTURES / "robots-basic.txt").read_bytes()
        assert before == after, "fixture file changed — analyzer must be read-only"
    finally:
        server.stop()


def test_content_signal_response_header():
    """The Content-Signal response header is parsed with validation."""
    _SignalHandler.robots_body = b"User-agent: *\nDisallow: /tmp/\n"
    _SignalHandler.signal_header = "ai-train=no, search=yes"
    server = _Server(_SignalHandler)
    server.start()
    try:
        rc, stdout, stderr = run_analyzer(server.base_url + "/")
        data = json.loads(stdout)
        assert rc == 0, stderr
        assert data["content_signals"] == {"ai-train": "no", "search": "yes"}
        assert data["content_signal_warnings"] == []
    finally:
        server.stop()


def test_content_signal_bad_value_warns():
    """A non yes/no value is passed through but carries a warning."""
    _SignalHandler.robots_body = b"User-agent: *\nDisallow: /tmp/\n"
    _SignalHandler.signal_header = "ai-train=maybe"
    server = _Server(_SignalHandler)
    server.start()
    try:
        rc, stdout, stderr = run_analyzer(server.base_url + "/")
        data = json.loads(stdout)
        assert rc == 0, stderr
        assert data["content_signals"]["ai-train"] == "maybe"
        assert any("ai-train" in w for w in data["content_signal_warnings"])
    finally:
        server.stop()


def test_multi_agent_group_and_case_insensitive():
    """One group naming several bots; user-agent matching is
    case-insensitive; a specific group beats the wildcard."""
    data = analyze_fixture("robots-multi-agent.txt")
    by_name = {b["bot"]: b for b in data["bots"]}

    # "gptbot" (lowercase) matches GPTBot: full disallow -> BLOCKED.
    assert by_name["GPTBot"]["status"] == "BLOCKED"
    # Same group also names ClaudeBot -> BLOCKED.
    assert by_name["ClaudeBot"]["status"] == "BLOCKED"
    # Google-Extended has its own group: path-scoped -> PARTIAL.
    assert by_name["Google-Extended"]["status"] == "PARTIAL"
    # Everyone else: wildcard group, path-scoped -> PARTIAL.
    assert by_name["PerplexityBot"]["status"] == "PARTIAL"


def test_wildcard_in_rule_paths():
    """`*` wildcards inside Allow/Disallow paths are parsed; the bots with
    wildcard rules get path-scoped (PARTIAL) status, not full blocks."""
    data = analyze_fixture("robots-wildcard-paths.txt")
    by_name = {b["bot"]: b for b in data["bots"]}

    # GPTBot: /tmp/* disallow + /tmp/public/ allow -> path-scoped.
    assert by_name["GPTBot"]["status"] == "PARTIAL"
    # ClaudeBot: /*-preview disallow -> path-scoped.
    assert by_name["ClaudeBot"]["status"] == "PARTIAL"
    # Others: wildcard group with empty Disallow -> ALLOWED.
    assert by_name["PerplexityBot"]["status"] == "ALLOWED"


def test_site_fixture_cloudflare_robots():
    """The #9 site fixture robots-cloudflare.txt content: Cloudflare-managed
    flag true, named AI bots blocked by their own groups."""
    site_robots = (
        Path(__file__).resolve().parent / "fixtures" / "site" / "robots-cloudflare.txt"
    )
    _RobotsHandler.robots_body = site_robots.read_bytes()
    server = _Server(_RobotsHandler)
    server.start()
    try:
        rc, stdout, stderr = run_analyzer(server.base_url + "/")
        assert rc == 0, stderr
        data = json.loads(stdout)
    finally:
        server.stop()
    assert data["cloudflare_managed"] is True
    by_name = {b["bot"]: b for b in data["bots"]}
    assert by_name["GPTBot"]["status"] == "BLOCKED"
    assert by_name["ClaudeBot"]["status"] == "BLOCKED"
    # The wildcard group is fully open (empty Disallow): ALLOWED for others.
    assert by_name["PerplexityBot"]["status"] == "ALLOWED"