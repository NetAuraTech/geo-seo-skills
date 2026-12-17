#!/usr/bin/env python3
"""
schema_validator.py — Detect and validate JSON-LD schema markup (#25).

Usage:
    python scripts/schema_validator.py <url-or-file>
    python scripts/runner.py schema_validator.py <url-or-file>

Input is a URL (fetched with stdlib urllib) or a local HTML file path.
Extracts every <script type="application/ld+json"> block, flattens @graph
(same approach as fetch_page.py: each entity becomes its own block with its
@type), then validates each entity against a small, explicit, curated map
of Schema.org types (required properties + data-type checks where the
vocabulary is clear). This is a HEURISTIC validator, not a full Schema.org
engine — the report says so.

Per entity: status valid / invalid / incomplete with reasons. Hollow markup
(@type present but required properties empty/missing) is flagged. Malformed
JSON blocks are recorded per block (index + message) and never crash the run.

JSON report on stdout:
    {
      "source": "...",
      "disclaimer": "... heuristic ...",
      "entities": [{"type", "status", "errors", "hollow", "data"}],
      "errors": [{"block_index", "message"}],   # malformed JSON blocks
      "summary": {"entities", "valid", "invalid", "incomplete", "parse_errors"}
    }
"""
import json
import re
import sys
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

# ---------------------------------------------------------------------------
# Curated Schema.org map — heuristic, small and explicit on purpose.
# "required": properties that must be present AND non-empty.
# "optional_any": at least one of these must be present (missing all is an
# error) — used for "offers or description" style rules.
# "types": property name -> expected data type ("string", "url", "date",
# "number"). Only checked when the vocabulary is clear.
# ---------------------------------------------------------------------------

REQUIRED_SCHEMA = {
    "Article": {
        "required": ["headline", "author", "datePublished"],
        "types": {
            "headline": "string",
            "datePublished": "date",
        },
    },
    "Product": {
        "required": ["name", "image", "offers"],
        "types": {
            "name": "string",
            "image": "url",
        },
    },
    "Organization": {
        "required": ["name", "url"],
        "types": {
            "name": "string",
            "url": "url",
        },
    },
    "LocalBusiness": {
        "required": ["name", "address"],
        "types": {
            "name": "string",
        },
    },
    "FAQPage": {
        "required": ["mainEntity"],
        "types": {},
    },
    "SoftwareApplication": {
        "required": ["name"],
        "optional_any": [["offers", "description"]],
        "types": {
            "name": "string",
        },
    },
    "WebSite": {
        "required": ["name", "url"],
        "types": {
            "name": "string",
            "url": "url",
        },
    },
    "Person": {
        "required": ["name"],
        "types": {
            "name": "string",
        },
    },
    "BreadcrumbList": {
        "required": ["itemListElement"],
        "types": {},
    },
    "VideoObject": {
        "required": ["name"],
        "optional_any": [["uploadDate", "duration"]],
        "types": {
            "name": "string",
            "uploadDate": "date",
            "duration": "iso-duration",
        },
    },
}

URL_RE = re.compile(r"^https?://\S+$", re.IGNORECASE)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}")
ISO_DATETIME_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}"
)
ISO_DURATION_RE = re.compile(r"^P\d+Y\d+M\d+D|^PT(\d+H)?(\d+M)?(\d+S)?$")

DISCLAIMER = (
    "Heuristic validator: a small, explicit map of Schema.org required "
    "properties and data types — not a full Schema.org validation engine."
)


# ---------------------------------------------------------------------------
# Extraction (same @graph-flattening approach as fetch_page.py)
# ---------------------------------------------------------------------------


class LdJsonExtractor(HTMLParser):
    """Collect raw text of every <script type="application/ld+json"> block."""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.blocks = []
        self._in_jsonld = False
        self._buffer = []

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            attrs = dict(attrs)
            if (attrs.get("type") or "").strip().lower() == "application/ld+json":
                self._in_jsonld = True
                self._buffer = []

    def handle_endtag(self, tag):
        if tag == "script" and self._in_jsonld:
            self.blocks.append("".join(self._buffer))
            self._in_jsonld = False

    def handle_data(self, data):
        if self._in_jsonld:
            self._buffer.append(data)


def extract_blocks(html):
    """Return the raw text of every ld+json script block, in document order."""
    parser = LdJsonExtractor()
    parser.feed(html)
    parser.close()
    return parser.blocks


def flatten_jsonld(data):
    """
    Flatten JSON-LD: expand @graph arrays so each entity becomes its own
    block. Handles lists and nested objects (same contract as fetch_page.py,
    extended to recurse into nested @graph wrappers).
    """
    if isinstance(data, list):
        result = []
        for item in data:
            result.extend(flatten_jsonld(item))
        return result

    if isinstance(data, dict):
        if "@graph" in data:
            return flatten_jsonld(data["@graph"])
        return [data]

    return [data]


def is_entity(node):
    """True if the node is a JSON-LD entity (a dict with an @type)."""
    return isinstance(node, dict) and "@type" in node


def entity_types(node):
    """Return the list of @type values of an entity (handles lists)."""
    t = node.get("@type")
    if isinstance(t, list):
        return [str(x) for x in t]
    return [str(t)]


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


def is_empty(value):
    """Empty string, None, or empty container → hollow value."""
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip() == ""
    if isinstance(value, (list, dict)):
        return len(value) == 0
    return False


def check_data_type(prop, value, expected):
    """Return an error message if `value` violates the expected type, else None."""
    if expected == "string":
        if not isinstance(value, str):
            return (
                f"'{prop}' must be a string, got {type(value).__name__}"
            )
        if is_empty(value):
            return f"'{prop}' is an empty string"
    elif expected == "url":
        if not isinstance(value, str) or not URL_RE.match(value):
            return (
                f"'{prop}' must be a URL (http/https), "
                f"got {value!r}"
            )
    elif expected == "date":
        if not isinstance(value, str) or not (
            DATE_RE.match(value) or ISO_DATETIME_RE.match(value)
        ):
            return (
                f"'{prop}' must be a date (YYYY-MM-DD), got {value!r}"
            )
    elif expected == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return (
                f"'{prop}' must be a number, got {type(value).__name__}"
            )
    elif expected == "iso-duration":
        if not isinstance(value, str) or not ISO_DURATION_RE.match(value):
            return (
                f"'{prop}' must be an ISO 8601 duration (e.g. PT3M), "
                f"got {value!r}"
            )
    return None


def validate_entity(node):
    """
    Validate one flattened entity against the curated map.

    Returns (status, errors, hollow) where status is one of
    "valid" / "invalid" / "incomplete":

    - invalid: present values violate the expected data types, or an
      "any of" rule is unmet.
    - incomplete: @type present but required properties empty/missing
      (hollow markup) — no data-type violation.
    - valid: all required properties present and non-empty, types OK.
    """
    rule = None
    for t in entity_types(node):
        if t in REQUIRED_SCHEMA:
            rule = REQUIRED_SCHEMA[t]
            break
    if rule is None:
        # Type outside the curated map: nothing to validate against.
        return "valid", [], False

    errors = []
    hollow = False

    # Required properties: missing or empty → incomplete (hollow markup).
    for prop in rule["required"]:
        if prop not in node or is_empty(node[prop]):
            errors.append(f"missing required property '{prop}'")
            hollow = True

    # "At least one of" rules (e.g. SoftwareApplication: offers or description).
    for group in rule.get("optional_any", []):
        if all(
            prop not in node or is_empty(node[prop]) for prop in group
        ):
            errors.append(
                "requires at least one of: "
                + ", ".join(f"'{p}'" for p in group)
            )

    # Data-type checks on present, non-empty values only (missing/empty are
    # already reported above as hollow).
    for prop, expected in rule.get("types", {}).items():
        if prop not in node or is_empty(node[prop]):
            continue
        message = check_data_type(prop, node[prop], expected)
        if message:
            errors.append(message)

    type_errors = [
        e for e in errors
        if "must be" in e or "requires at least one of" in e
    ]
    if type_errors:
        return "invalid", errors, hollow
    if hollow:
        return "incomplete", errors, hollow
    return "valid", errors, hollow


# ---------------------------------------------------------------------------
# Input: URL or local file
# ---------------------------------------------------------------------------


def read_source(target):
    """
    Read the input: a URL (stdlib urllib) or a local file path.
    Returns the HTML text. Raises ValueError for unknown/unreadable input.
    """
    parsed = urlparse(target)
    if parsed.scheme in ("http", "https"):
        req = urllib.request.Request(
            target, headers={"User-Agent": "Mozilla/5.0 (compatible; GeoSeoBot/1.0)"}
        )
        with urllib.request.urlopen(req, timeout=15) as response:
            raw = response.read()
        return raw.decode("utf-8", errors="replace")

    path = Path(target)
    if not path.is_file():
        raise ValueError(f"not a readable file or http(s) URL: {target}")
    return path.read_text(encoding="utf-8", errors="replace")


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------


def validate_document(html):
    """
    Extract and validate all JSON-LD in an HTML document.
    Returns the JSON-ready report dict (without "source").
    """
    blocks = extract_blocks(html)
    entities = []
    parse_errors = []

    for index, raw in enumerate(blocks):
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, ValueError) as exc:
            # Record the parse error per block; never crash the run.
            parse_errors.append({"block_index": index, "message": str(exc)})
            continue
        for node in flatten_jsonld(data):
            if not is_entity(node):
                continue
            status, errors, hollow = validate_entity(node)
            entities.append({
                "type": ", ".join(entity_types(node)),
                "status": status,
                "errors": errors,
                "hollow": hollow,
                "data": node,
            })

    summary = {
        "entities": len(entities),
        "valid": sum(1 for e in entities if e["status"] == "valid"),
        "invalid": sum(1 for e in entities if e["status"] == "invalid"),
        "incomplete": sum(1 for e in entities if e["status"] == "incomplete"),
        "parse_errors": len(parse_errors),
    }
    return {
        "disclaimer": DISCLAIMER,
        "entities": entities,
        "errors": parse_errors,
        "summary": summary,
    }


def main(argv):
    if len(argv) != 2:
        print(
            "usage: python scripts/schema_validator.py <url-or-file>",
            file=sys.stderr,
        )
        return 1

    target = argv[1]
    try:
        html = read_source(target)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Error: fetching {target}: {exc}", file=sys.stderr)
        return 1

    report = validate_document(html)
    report_ordered = {"source": target}
    report_ordered.update(report)
    print(json.dumps(report_ordered, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))