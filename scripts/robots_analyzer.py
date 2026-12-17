#!/usr/bin/env python3
"""Analyze a site's robots.txt: per-bot AI-crawler status, Cloudflare-managed
detection, Content-Signal (IETF draft) parsing, and sitemap extraction.

Usage:
    python scripts/runner.py robots_analyzer.py <url>

The <url> is the site root (http(s)://host[/path]); the script fetches
<origin>/robots.txt — read-only, it never rewrites or posts anything.
Output is a single JSON document on stdout; process exit code is 0 on
success and 2 when robots.txt could not be fetched.
"""
from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

FETCH_TIMEOUT = 15

# AI crawlers to report on, grouped by the capability each one governs.
# Synced from the canonical crawler reference
# (skills/ai-crawlers/references/crawlers.md, ticket #6): the reference
# wins — this list mirrors its bot entries and capability classes exactly,
# including the bots it deliberately OMITS as undocumented (Amazonbot,
# Applebot, Applebot-Extended, Bytespider, cohere-ai, FacebookBot are NOT
# here: a bot the reference omits is never guessed here) and the documented
# Meta bots it lists (Meta-WebIndexer, Meta-ExternalAgent,
# Meta-ExternalFetcher, FacebookExternalHit). Capabilities:
# search_citability / training / user_triggered.
AI_CRAWLERS: list[tuple[str, str]] = [
    ("GPTBot", "training"),
    ("OAI-SearchBot", "search_citability"),
    ("ChatGPT-User", "user_triggered"),
    ("ClaudeBot", "training"),
    ("Claude-SearchBot", "search_citability"),
    ("Claude-User", "user_triggered"),
    ("PerplexityBot", "search_citability"),
    ("Perplexity-User", "user_triggered"),
    ("Googlebot", "search_citability"),
    ("Google-Extended", "training"),
    ("GoogleOther", "research/internal-products"),
    ("Google-Agent", "user_triggered"),
    ("Google-GeminiNotebook", "user_triggered"),
    ("Meta-WebIndexer", "search_citability"),
    ("Meta-ExternalAgent", "training"),
    ("Meta-ExternalFetcher", "user_triggered"),
    ("FacebookExternalHit", "user_triggered"),
    ("CCBot", "training"),
]

CLOUDFLARE_MANAGED_MARKER = re.compile(
    r"^\s*#\s*begin\s+cloudflare\s+managed\s+content", re.IGNORECASE | re.MULTILINE
)


def origin_of(url: str) -> str:
    """Return the scheme://host[:port] origin of *url* (path dropped)."""
    parts = urllib.parse.urlsplit(url)
    if not parts.scheme or not parts.netloc:
        raise ValueError(f"not an absolute http(s) URL: {url!r}")
    return f"{parts.scheme}://{parts.netloc}"


def fetch_robots(url: str, timeout: int = FETCH_TIMEOUT) -> "tuple[int | None, str, dict[str, str], str | None]":
    """Fetch <origin>/robots.txt. Read-only GET.

    Returns (status, body, headers, error):
      - (200, body, headers, None) on success
      - (404, "", {}, None) when the file does not exist (not an error)
      - (None, "", {}, "message") on network/other errors
    """
    robots_url = origin_of(url).rstrip("/") + "/robots.txt"
    req = urllib.request.Request(robots_url, headers={"User-Agent": "robots-analyzer/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            charset = resp.headers.get_content_charset() or "utf-8"
            body = resp.read().decode(charset, errors="replace")
            return resp.status, body, dict(resp.headers.items()), None
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return 404, "", {}, None
        return None, "", {}, f"HTTP {exc.code} fetching {robots_url}"
    except (urllib.error.URLError, OSError) as exc:
        return None, "", {}, f"could not fetch {robots_url}: {exc.reason if isinstance(exc, urllib.error.URLError) else exc}"


def parse_robot_groups(body: str) -> "list[dict]":
    """Parse User-agent/Allow/Disallow/Crawl-delay groups out of a robots body.

    Returns a list of {"user_agent": str, "rules": [(allow|disallow, path)]}.
    Unknown directives are ignored (RFC 9309 only defines these fields);
    comment lines are stripped. Parsing is lenient, never fatal.
    """
    groups: list[dict] = []
    current: dict | None = None  # group being accumulated
    for raw_line in body.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        field, _, value = line.partition(":")
        field = field.strip().lower()
        value = value.strip()
        if field == "user-agent":
            # A new user-agent after rules started means a new group;
            # additional user-agents before any rule join the current group.
            if current is not None:
                if current["rules"]:
                    groups.append(current)
                    current = {"user_agent": value, "rules": []}
                else:
                    current.setdefault("more_agents", []).append(value)
            else:
                current = {"user_agent": value, "rules": []}
        elif field in ("allow", "disallow") and current is not None:
            current["rules"].append((field, value))
        # Rules before any user-agent, Crawl-delay, Sitemap, unknown fields:
        # ignored (RFC 9309 treats them as absent).
    if current is not None:
        groups.append(current)
    return [g for g in groups if g["rules"]]


def _path_matches_rule(path: str, rule_path: str) -> bool:
    """True when *path* is covered by the rule path (RFC 9309 §2.2.2).

    Supports the two path features RFC 9309 defines: "*" (any sequence)
    and the "$" end-anchor. Matching is case-sensitive (RFC 9309 §2.2.1).
    An empty rule path matches nothing.
    """
    if not rule_path:
        return False
    if rule_path.endswith("$"):
        return path == rule_path[:-1]
    if "*" in rule_path:
        pattern = re.escape(rule_path).replace(r"\*", ".*")
        return re.fullmatch(pattern, path) is not None
    return path.startswith(rule_path)


def _effective_rule(rules: "list[tuple[str, str]]", path: str) -> "str | None":
    """RFC 9309 longest-match: the deepest matching rule wins for *path*.

    Returns "allow", "disallow", or None when no rule matches (the path
    is then allowed by default). Ties on path length resolve to disallow
    (RFC 9309 §2.2.2: "the rule with the longest path length wins"; when
    two rules match with equal length, Disallow takes precedence).
    """
    best_len = -1
    best_kind: "str | None" = None
    for kind, rule_path in rules:
        if not rule_path:
            continue  # empty Allow/Disallow is ignored
        if _path_matches_rule(path, rule_path):
            if len(rule_path) > best_len:
                best_len = len(rule_path)
                best_kind = kind
            elif len(rule_path) == best_len and kind == "disallow":
                best_kind = "disallow"  # tie: disallow wins
    return best_kind


def _concrete_path(rule_path: str) -> "str | None":
    """A concrete path that *rule_path* matches, for probing.

    Replaces each "*" with a concrete sequence and strips the "$"
    anchor: "/*-preview" -> "/x-preview", "/tmp/*" -> "/tmp/x",
    "/x$" -> "/x". The replacement keeps the rule's fixed prefix and
    suffix so the probe actually matches the rule. Returns None for
    empty rule paths.
    """
    if not rule_path:
        return None
    p = rule_path[:-1] if rule_path.endswith("$") else rule_path
    if "*" in p:
        p = p.replace("*", "x")
    if not p.startswith("/"):
        p = "/" + p
    return p


def _probe_paths(rules: "list[tuple[str, str]]") -> "list[str]":
    """Paths to probe when evaluating a rule set: the site root plus one
    concrete path per rule (each rule's boundary)."""
    probes = ["/"]
    for _, rule_path in rules:
        concrete = _concrete_path(rule_path)
        if concrete and concrete not in probes:
            probes.append(concrete)
    return probes


def _governing_group(groups: "list[dict]", bot: str) -> "tuple[dict | None, bool]":
    """Return (group, named) — the group governing *bot* per RFC 9309.

    The most specific match wins: a group that names the bot (case-
    insensitive, on any of its user-agent lines) governs it; otherwise
    the "*" group governs; otherwise no group does. *named* says whether
    the bot was explicitly mentioned (needed for BLOCKED vs
    BLOCKED_BY_WILDCARD).
    """
    bot_lower = bot.lower()
    wildcard = None
    for group in groups:
        agents = [group["user_agent"]] + group.get("more_agents", [])
        for agent in agents:
            agent = agent.strip()
            if agent == "*":
                if wildcard is None:
                    wildcard = group
                break
            if agent.lower() == bot_lower:
                return group, True
    return wildcard, False


def bot_status(groups: "list[dict]", bot: str) -> str:
    """Effective robots.txt status for *bot* (effective-policy semantics).

    Evaluates the governing group's rules with RFC 9309 longest-match on
    probe paths (root + one path per rule boundary):

      - BLOCKED:            every probed path is disallowed (full block).
      - BLOCKED_BY_WILDCARD: same, but only via the "*" group (bot not named).
      - PARTIAL:            some probed paths disallowed, some allowed.
      - ALLOWED:            no disallow rules govern the bot at all.
      - NOT_MENTIONED:      no group governs the bot (no matching group and
                            no "*" group; also the 404 / empty-policy case).
    """
    group, named = _governing_group(groups, bot)
    if group is None:
        return "NOT_MENTIONED"
    rules = group["rules"]
    disallows = [rp for kind, rp in rules if kind == "disallow" and rp]
    if not disallows:
        # Explicitly unconstrained: empty Disallow or Allow-only rules.
        return "ALLOWED"
    probes = _probe_paths(rules)
    allowed = [_effective_rule(rules, p) != "disallow" for p in probes]
    if all(allowed):
        return "ALLOWED"  # no probe path is actually disallowed
    if not any(allowed):
        return "BLOCKED" if named else "BLOCKED_BY_WILDCARD"
    return "PARTIAL"


DIRECTIVE_RE = re.compile(
    r"^\s*(user-agent|allow|disallow|crawl-delay|sitemap|host|clean-param)\s*:",
    re.IGNORECASE,
)


def extract_sitemaps(body: str) -> "list[str]":
    """Collect Sitemap: values, parsed defensively (line-based).

    Handles the tricky real-world cases:
      - "Sitemap: <url>"                (normal)
      - "Sitemap:" with <url> wrapped onto the next line
      - the label split across lines ("Sitem" / "ap: <url>")
      - the scheme split across lines ("Sitemap: htt" / "p://<url>")
      - two URLs on consecutive lines (stop at the second one)
    Collection stops at any directive line, at a token that starts a new
    scheme, or at end of file. Whitespace inside a URL never occurs, so
    scheme-split fragments are re-joined with no separator.
    """
    lines = [line.split("#", 1)[0].rstrip() for line in body.splitlines()]

    # Re-join a "Sitemap" label split across two lines ("Sitem" / "ap: ...").
    joined: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        # Is this line a proper prefix of "sitemap" (case-insensitive)?
        if (
            line
            and len(line) < len("sitemap")
            and "sitemap".lower().startswith(line.lower())
            and i + 1 < len(lines)
        ):
            rest = "sitemap"[len(line):]  # the missing tail of the word
            nxt = lines[i + 1].strip()
            if nxt.lower().startswith(rest + ":"):
                joined.append(line + nxt)
                i += 2
                continue
        joined.append(lines[i])
        i += 1

    sitemaps: list[str] = []
    seen = set()

    def _collect(idx: int, first: str) -> "tuple[str, int]":
        """Join split fragments for one Sitemap value; returns (url, next_idx)."""
        value = first.strip()
        tail = idx + 1
        # Scheme split across lines ("htt" / "p://..."): keep joining raw
        # fragments (no separator) until the scheme is complete.
        while "://" not in value and tail < len(joined):
            nxt = joined[tail].strip()
            if not nxt or DIRECTIVE_RE.match(nxt):
                break
            value += nxt
            tail += 1
        # URL wrapped onto the next line ("Sitemap:" alone, or a complete
        # value followed by a bare URL line): take the first token.
        if "://" not in value and tail < len(joined):
            nxt = joined[tail].strip()
            if nxt and not DIRECTIVE_RE.match(nxt):
                value = nxt.split()[0]
                tail += 1
        elif value:
            value = value.split()[0]
        return value, tail

    idx = 0
    while idx < len(joined):
        line = joined[idx]
        match = re.match(r"^\s*sitemap\s*:\s*(.*)$", line, re.IGNORECASE)
        if not match:
            idx += 1
            continue
        value, next_idx = _collect(idx, match.group(1))
        if value and value not in seen:
            seen.add(value)
            sitemaps.append(value)
        idx = next_idx
    return sitemaps


def parse_content_signals(*sources: "str | None") -> "tuple[dict, list]":
    """Parse Content-Signal key/value pairs (IETF draft content-signals).

    Sources are tried in order: the Content-Signal response header first,
    then "Content-Signal:" lines inside the robots body. Format:
    "ai-train=no, search=yes" — comma-separated key=value pairs.
    Known keys are validated (yes/no); unknown keys are passed through
    with a warning entry. Returns (signals, warnings).
    """
    known = {"ai-train", "search", "usemcp"}
    signals: dict = {}
    warnings: list = []
    for source in sources:
        if not source:
            continue
        for raw in re.split(r"[,\n]", source):
            raw = raw.strip()
            if not raw:
                continue
            key, sep, value = raw.partition("=")
            key = key.strip().lower()
            value = value.strip().lower()
            if not sep or not key:
                warnings.append(f"malformed content-signal entry: {raw!r}")
                continue
            if key not in known:
                warnings.append(f"unknown content-signal key: {key!r}")
            if value not in ("yes", "no"):
                warnings.append(
                    f"content-signal {key!r} value must be yes/no, got {value!r}"
                )
            signals[key] = value
    return signals, warnings


def analyze(url: str, timeout: int = FETCH_TIMEOUT) -> dict:
    """Full analysis of <url>'s robots.txt; returns the JSON-ready dict."""
    errors: list = []
    robots_url = origin_of(url).rstrip("/") + "/robots.txt"
    status_code, body, headers, fetch_error = fetch_robots(url, timeout=timeout)
    fetched = status_code == 200
    if fetch_error:
        errors.append(fetch_error)
        return _empty_result(url, robots_url, status_code, errors)
    if status_code == 404:
        # No robots.txt: every bot is unconstrained (NOT_MENTIONED).
        return _empty_result(url, robots_url, 404, errors)

    groups = parse_robot_groups(body)
    bots = [
        {
            "bot": bot,
            "capability": cap,
            "status": bot_status(groups, bot),
        }
        for bot, cap in AI_CRAWLERS
    ]
    cloudflare_managed = bool(CLOUDFLARE_MANAGED_MARKER.search(body))
    signals, signal_warnings = parse_content_signals(
        headers.get("Content-Signal"), _content_signal_lines(body)
    )
    sitemaps = extract_sitemaps(body)
    return {
        "url": url,
        "robots_url": robots_url,
        "fetched": fetched,
        "status_code": status_code,
        "cloudflare_managed": cloudflare_managed,
        "bots": bots,
        "content_signals": signals,
        "content_signal_warnings": signal_warnings,
        "sitemaps": sitemaps,
        "errors": errors,
    }


def _empty_result(url: str, robots_url: str, status_code, errors: list) -> dict:
    """Result when robots.txt could not be read: all bots NOT_MENTIONED."""
    return {
        "url": url,
        "robots_url": robots_url,
        "fetched": False,
        "status_code": status_code,
        "cloudflare_managed": False,
        "bots": [
            {"bot": bot, "capability": cap, "status": "NOT_MENTIONED"}
            for bot, cap in AI_CRAWLERS
        ],
        "content_signals": {},
        "content_signal_warnings": [],
        "sitemaps": [],
        "errors": errors,
    }


def _content_signal_lines(body: str) -> "str | None":
    """Join all "Content-Signal:" lines from a robots body, or None."""
    lines = [
        line.split(":", 1)[1].strip()
        for line in body.splitlines()
        if re.match(r"^\s*content-signal\s*:", line, re.IGNORECASE)
    ]
    return ", ".join(lines) if lines else None


def main(argv: "list[str]") -> int:
    if len(argv) != 1:
        sys.stderr.write("usage: python scripts/runner.py robots_analyzer.py <url>\n")
        return 2
    try:
        result = analyze(argv[0])
    except ValueError as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 2
    json.dump(result, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0 if result["fetched"] or result["status_code"] == 404 else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))