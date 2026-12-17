#!/usr/bin/env python3
"""lint_stats.py — honesty-contract stats lint.

Scans ``skills/*/references/*.md`` in the given repo root (default: the
parent of this script's directory) and fails (exit 1) when a
statistic-looking number appears without an adjacent source marker.

Marker format (the honesty contract):

    [source: <url>, <YYYY-MM-DD>, <status>]

- ``<url>``        the source URL the number comes from (``http(s)://...``).
- ``<YYYY-MM-DD>`` the publication date of that source.
- ``<status>``     re-verification status: ``verified`` or ``not-re-verified``.

Every sourced statistic must be followed by a marker on the same line.
A marker that is malformed (missing date, unknown status) does not count
as a source.

What counts as a statistic: a standalone number (integer or decimal,
optionally with % or thousands separators) that is NOT one of the
exempted non-statistic patterns:

- version numbers: a number directly attached to a name with ``/`` or
  ``v``/``V`` prefix (e.g. ``GPTBot/1.4``, ``HTTP/1.1``, ``v2``,
  ``Chrome/131.0.0.0``, ``CCBot/2.0``).
- date fragments: ``YYYY``, ``YYYY-MM-DD`` (the marker's own date too).
- HTTP status codes: 3-digit codes in an HTTP context (``429``, ``5xx``,
  ``HTTP 429``) — matched as bare codes following "HTTP" or "status".
- port numbers and IP/CIDR fragments.
- numbers inside ``User-agent``-style example strings are exempt because
  they are version numbers or paths.

Documented in ``skills/ai-crawlers/references/crawlers.md`` (header).

Usage:

    python3 scripts/runner.py lint_stats.py [repo_root]

Exit codes: 0 = no unsourced statistics, 1 = at least one violation,
2 = usage/error.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

VALID_STATUSES = ("verified", "not-re-verified")

MARKER_RE = re.compile(
    r"\[source:\s*(?P<url>https?://[^\s,\]]+),\s*"
    r"(?P<date>\d{4}-\d{2}-\d{2}),\s*"
    r"(?P<status>[a-z-]+)\s*\]"
)

# A statistic-looking number: standalone, possibly %, possibly separated
# by thousands. Lookbehind/lookahead keep version-ish and word-attached
# numbers out.
NUMBER_RE = re.compile(
    r"""(?<![\w./-])              # not glued to a word, slash, dot, or dash
        \d[\d,]*(?:\.\d+)?%?      # the number itself
        (?![\w./-])               # nothing word-ish right after
    """,
    re.VERBOSE,
)

# Exemption patterns: spans of a line that are NOT statistics.
EXEMPTIONS = [
    # Full valid or invalid-looking source markers (checked separately;
    # their date/status parts are exempt, see markers handling below).
    # Version numbers: Name/1.4, HTTP/1.1, v2, Chrome/131.0.0.0, CCBot/2.0
    re.compile(r"\b[A-Za-z][\w.-]*/\d[\w.]*"),          # foo/1.2.3
    re.compile(r"\bv\d[\w.]*\b", re.IGNORECASE),        # v2, v2.1
    # Dates: 2026-12-17, and bare years in prose
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    re.compile(r"\b(19|20)\d{2}\b"),                    # bare years 1900-2099
    # HTTP status codes: "HTTP 429", "429" after "status", bare 4xx/5xx
    re.compile(r"\bHTTP\s*/?\s*\d[\d.]*", re.IGNORECASE),
    re.compile(r"\b(?:status|code)\s*:?\s*\d{3}\b", re.IGNORECASE),
    # IPs and CIDRs
    re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}(?:/\d{1,2})?\b"),
    # Structural numbers (taxonomy: docs/reviews/epistemic-honesty-review.md,
    # axis 1 triage rule — these categories are exempt in skill files too):
    # step numbers ("Step 3", "step 3", "steps 1-2", "steps 4–6")
    re.compile(r"\b[Ss]teps?\s+\d[\d–-]*"),
    re.compile(r"\bsteps\s+\d[\d–-]*\s*[–-]\s*\d"),
    # ticket and spec refs ("#25", "(ticket #4)", "spec #1")
    re.compile(r"#\d+"),
    re.compile(r"\bspec\s+#\d+"),
    # RFC / standard numbers ("RFC 9309")
    re.compile(r"\bRFC\s+\d+"),
    # HTTP status codes as prose nouns ("a 404", "the 301", "A 404 simply",
    # "301 vs 302")
    re.compile(r"\b(?:a|the)\s+\d{3}\b", re.IGNORECASE),
    re.compile(r"\b\d{3}\s+vs\s+\d{3}\b"),
    # exit codes ("exit code 0", "exits 0", "Exit code 0 on success, 2 when")
    re.compile(r"\bexit(?:s|ed)?\s+(?:code\s+)?\d+\b", re.IGNORECASE),
    re.compile(r"\bcode\s+\d+(?:\s*,\s*\d+)*\b", re.IGNORECASE),
    re.compile(r",\s*\d+\s+when\b"),
    # day-window names ("30/60/90") and day ranges ("Days 0–30")
    re.compile(r"\b\d{2}/\d{2}/\d{2}\b"),
    re.compile(r"\bDays\s+\d[\d–-]*"),
    # pattern numbers ("pattern 1", "patterns (1–5)", "applied (1–5)")
    re.compile(r"\bpatterns?\s+\(?\d"),
    re.compile(r"\(\d[–-]\d\)"),
    # run counters ("3 of 4 captured runs", "run 2 failed")
    re.compile(r"\b\d+\s+of\s+\d+\s+(?:capt\s+)?runs?\b"),
    re.compile(r"\brun\s+\d+\b", re.IGNORECASE),
    # numbered table rows ("| 1 |") and list items ("1. ", "1) ")
    re.compile(r"\|\s*\d+\s*\|"),
    re.compile(r"^\s*\d+[.)]\s"),
    # counterexamples quoted inside a forbidding sentence ("75% visibility"
    # alone is not; "+40% citations" is fabrication)
    re.compile(r"\"[^\"]*\d+%[^\"]*\"\s+alone"),
    re.compile(r"\(\"[^\"]*\d+%[^\"]*\"\s+is"),
    # example output formats ("11 of 14 checks verified")
    re.compile(r"\d+\s+of\s+\d+\s+checks\b"),
    re.compile(r"\"[^\"]*\d+ of \d+[^\"]*\""),
    # user-story refs ("user stories 18–19")
    re.compile(r"\bstories\s+\d[\d–-]*"),
    # code-context numbers: inside backticks, after "key:", around >/<
    re.compile(r"`[^`]*\d+[^`]*`"),
    re.compile(r"\w+\s*:\s*\d+"),
    re.compile(r"[><]=?\s*\d+"),
    # ordinal step reference at line start ("1's fetch")
    re.compile(r"^\d+'s\b"),
    # the skill's own labeled heuristic thresholds, stated as such
    re.compile(r"\bfewer than\s+\d+\b"),
    re.compile(r"\broughly\s+\d+\s+words?\b"),
]


def exempt_spans(line: str) -> list[tuple[int, int]]:
    """Return (start, end) spans of the line that are exempt from the lint."""
    spans: list[tuple[int, int]] = []
    for pattern in EXEMPTIONS:
        for match in pattern.finditer(line):
            spans.append((match.start(), match.end()))
    return spans


def in_spans(pos: int, end: int, spans: list[tuple[int, int]]) -> bool:
    return any(s < end and pos < e for s, e in spans)


def lint_file(path: Path) -> list[str]:
    """Return one violation message per unsourced statistic in `path`."""
    violations: list[str] = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        marker_spans = [
            (m.start(), m.end()) for m in MARKER_RE.finditer(line)
        ]
        valid_markers = [
            (s, e)
            for s, e in marker_spans
            if MARKER_RE.match(line[s:e]).group("status") in VALID_STATUSES
        ]
        # Exempt marker interiors (URLs, dates, statuses) from scrutiny.
        spans = exempt_spans(line) + list(marker_spans)
        for match in NUMBER_RE.finditer(line):
            s, e = match.start(), match.end()
            if in_spans(s, e, spans):
                continue
            # A number is satisfied if a valid source marker appears on the
            # same line after it (markers trail the statistic they source).
            if any(ms >= s and ms < e for ms, _ in valid_markers):
                continue
            if any(ms >= e for ms, _ in valid_markers):
                continue
            violations.append(
                f"{path}:{lineno}: unsourced statistic {match.group(0)!r} — "
                f"add [source: <url>, <YYYY-MM-DD>, "
                f"<verified|not-re-verified>] after it"
            )
    return violations


def find_reference_files(root: Path) -> list[Path]:
    return sorted((root / "skills").glob("*/references/*.md"))


def find_skill_files(root: Path) -> list[Path]:
    """Skill entry points and workflows — the spec's non-negotiable #1
    covers "any Skill or reference", so the lint extends here too. The
    structural-number exemptions (step numbers, ticket refs, HTTP codes,
    RFC numbers, version numbers, dates — taxonomy triaged in
    docs/reviews/epistemic-honesty-review.md, axis 1) keep this a hard
    gate, not a noisy one."""
    skills_dir = root / "skills"
    files = sorted(skills_dir.glob("*/SKILL.md"))
    files += sorted(skills_dir.glob("*/WORKFLOW*.md"))
    return files


def main(argv: list[str]) -> int:
    root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent
    files = find_reference_files(root) + find_skill_files(root)
    if not files:
        # Nothing to scan is not an error: the contract only binds files
        # that exist.
        print("lint_stats: no skills/*/references/*.md or skills/*/SKILL.md|WORKFLOW*.md files found; nothing to check.")
        return 0
    violations: list[str] = []
    for path in files:
        violations.extend(lint_file(path))
    if violations:
        print("lint_stats: FAIL — unsourced statistics found:", file=sys.stderr)
        for violation in violations:
            print(f"  {violation}", file=sys.stderr)
        return 1
    print(f"lint_stats: OK — {len(files)} file(s) checked (references + skill entry points + workflows), all statistics sourced.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))