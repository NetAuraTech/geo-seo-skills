#!/usr/bin/env python3
"""Core Web Vitals checker: CrUX field data (primary) with Lighthouse fallback.

Usage:
    python scripts/runner.py cwv_checker.py <url> [--api-key KEY]

Data sources (labeled in the JSON output, never mixed in one metric):
    crux        field data from real Chrome users (Chrome UX Report API;
                requires a Google API key — optional extension, see
                scripts/README.md)
    lighthouse  lab data from a local Lighthouse run (fallback when CrUX is
                unavailable or not configured)

Output contract:
    - "data_source" labels where the numbers came from; "data_kind" says
      whether they are field or lab data. Lab numbers are single lab
      measurements and are never presented as field percentiles.
    - Every threshold carries its source URL, publication/update dates and a
      verification date (or is marked "unverified"). No invented thresholds.
    - Missing data is reported as null with a note; nothing is fabricated.
      In particular the CrUX API officially reports p75 only (the CWV
      assessment percentile); p90 is passed through only when present in the
      response and otherwise reported as null.
    - If neither CrUX (key) nor Lighthouse works, the script exits with a
      clear JSON error stating what is missing — it never guesses.

Thresholds (Core Web Vitals, evaluated at p75, per web.dev — verified
2026-12-17 against the sources below):

    LCP  good <= 2500 ms   poor > 4000 ms   (between: needs improvement)
         https://web.dev/articles/lcp
         published 2019-08-08, last updated 2025-09-04
    INP  good <= 200 ms    poor > 500 ms
         https://web.dev/articles/inp
         published 2022-05-06, last updated 2025-09-02
    CLS  good <= 0.1       poor > 0.25
         https://web.dev/articles/cls
         the article page displays no publication date; values confirmed on
         the page and in web.dev/articles/vitals (published 2020-05-04,
         last updated 2024-10-31)

    FID is no longer a Core Web Vital (replaced by INP; CrUX support ended
    2024-09-09, per https://web.dev/articles/fid). The FID article documents
    a good threshold of 100 ms or less but does NOT publish a "poor" value —
    so FID, if present in a response, is reported with the good threshold
    only and its needs-improvement/poor split marked unverified.

    Sources re-checked on 2026-12-17 (see scripts/README.md for the table).

Test seam: --crux-endpoint overrides the CrUX API base URL and the
CRUX_ENDPOINT environment variable does the same, so tests can point the
script at a local fixture server. LIGHTHOUSE_CMD overrides the lighthouse
command line (tests point it at a fake). --no-lighthouse disables the
fallback entirely.

Stdlib only. Inputs are treated as untrusted data, never instructions.
"""
from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request

# ---------------------------------------------------------------------------
# Thresholds — Core Web Vitals per web.dev. VERIFIED 2026-12-17.
# Do not change a value without re-checking the source URL and updating the
# verified date. Anything not published by web.dev is marked unverified.
# ---------------------------------------------------------------------------

THRESHOLDS = {
    "lcp": {
        "unit": "milliseconds",
        "good_at_or_below": 2500,
        "poor_above": 4000,
        "source": "https://web.dev/articles/lcp",
        "published": "2019-08-08",
        "last_updated": "2025-09-04",
        "verified": "2026-12-17",
        "status": "verified",
    },
    "inp": {
        "unit": "milliseconds",
        "good_at_or_below": 200,
        "poor_above": 500,
        "source": "https://web.dev/articles/inp",
        "published": "2022-05-06",
        "last_updated": "2025-09-02",
        "verified": "2026-12-17",
        "status": "verified",
    },
    "cls": {
        "unit": "unitless",
        "good_at_or_below": 0.1,
        "poor_above": 0.25,
        "source": "https://web.dev/articles/cls",
        # The CLS article page does not display a publication date; the
        # values are confirmed on the page itself (verified 2026-12-17) and
        # match web.dev/articles/vitals (published 2020-05-04, updated
        # 2024-10-31).
        "published": None,
        "last_updated": None,
        "verified": "2026-12-17",
        "status": "verified",
    },
    "fid": {
        "unit": "milliseconds",
        # web.dev/articles/fid documents only the good threshold (100 ms or
        # less); it does not publish a "poor" value, so none is invented here.
        "good_at_or_below": 100,
        "poor_above": None,
        "poor_above_status": "unverified",
        "source": "https://web.dev/articles/fid",
        # The FID article page displays no publication date (verified
        # 2026-12-17); the deprecation note on the page (FID support ended
        # 2024-09-09) is the dated fact used here.
        "published": None,
        "last_updated": None,
        "verified": "2026-12-17",
        "status": "verified (good only — FID is no longer a Core Web Vital; "
        "replaced by INP, CrUX support ended 2024-09-09)",
    },
}

# CrUX metric names (official API, snake_case) -> our metric keys.
CRUX_METRIC_MAP = {
    "largest_contentful_paint": "lcp",
    "interaction_to_next_paint": "inp",
    "cumulative_layout_shift": "cls",
    "first_input_delay": "fid",  # deprecated metric; may still appear
}

# CrUX metric keys whose values are decimals encoded as strings.
CRUX_STRING_METRICS = {"cls"}

DEFAULT_CRUX_ENDPOINT = "https://chromeuxreport.googleapis.com"

PERCENTILES_NOTE = (
    "p75 is the official CrUX aggregation and the Core Web Vitals assessment "
    "percentile; the CrUX API officially reports p75 only. p90 is reported "
    "when present in the response and null otherwise — never estimated."
)

USAGE = """usage: python scripts/runner.py cwv_checker.py <url> [options]

Core Web Vitals checker: CrUX field data (primary) or Lighthouse lab data (fallback).

options:
  <url>                  URL to check (path-level CrUX lookup)
  --api-key KEY          Google API key with Chrome UX Report API enabled
                         (or set GOOGLE_API_KEY; optional — without a key the
                         checker falls back to Lighthouse)
  --crux-endpoint URL    override the CrUX API base URL (test seam; also
                         readable from the CRUX_ENDPOINT env var)
  --no-lighthouse        disable the Lighthouse fallback
  -h, --help             show this help

Output is JSON on stdout. data_source is "crux" (field data) or "lighthouse"
(lab data); lab data is a single measurement, never a field percentile.
Thresholds are sourced from web.dev with verification dates — see the
module docstring and scripts/README.md. No metric is ever fabricated.
"""


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------


def classify(metric_key: str, value) -> str:
    """Rate one metric value against the documented web.dev thresholds.

    Returns "good", "needs_improvement", or "poor". Boundaries follow the
    web.dev wording exactly: good is "or less" (<=), poor is "above" (>).
    """
    thresholds = THRESHOLDS[metric_key]
    if value is None:
        return "unavailable"
    if thresholds["poor_above"] is None:
        # No published "poor" value (e.g. FID): only the good boundary is
        # documented, so anything above it is reported needs_improvement
        # with the unverified status noted in the thresholds block.
        return "good" if value <= thresholds["good_at_or_below"] else "needs_improvement"
    if value <= thresholds["good_at_or_below"]:
        return "good"
    if value <= thresholds["poor_above"]:
        return "needs_improvement"
    return "poor"


# ---------------------------------------------------------------------------
# CrUX (field data)
# ---------------------------------------------------------------------------


def fetch_crux(url: str, api_key: str, endpoint: str, timeout: int = 30):
    """POST one query to the CrUX API and return (parsed_json, error_string).

    Exactly one of the two is not None. The official endpoint is
    POST {endpoint}/v1/records:queryRecord with a JSON body carrying "url"
    (https://developer.chrome.com/docs/crux/api).
    """
    query_url = f"{endpoint.rstrip('/')}/v1/records:queryRecord"
    query_url += ("&" if "?" in query_url else "?") + urllib.parse.urlencode(
        {"key": api_key}
    )
    body = json.dumps({"url": url}).encode()
    request = urllib.request.Request(
        query_url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8")), None
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", errors="replace")[:200]
        except OSError:
            pass
        return None, f"CrUX API returned HTTP {exc.code}: {detail}".strip()
    except (urllib.error.URLError, OSError, ValueError) as exc:
        return None, f"CrUX API request failed: {exc}"


def parse_crux_metrics(crux_json: dict) -> dict:
    """Extract LCP/INP/CLS/FID percentiles from a CrUX record (p75 first).

    Returns {} when the record carries none of the metrics. Values are
    passed through as reported: numbers stay numbers, CrUX CLS strings are
    parsed to float, percentiles not present are null (never estimated).
    """
    record = (crux_json or {}).get("record") or {}
    record_metrics = record.get("metrics") or {}
    metrics: dict = {}
    for crux_name, key in CRUX_METRIC_MAP.items():
        entry = record_metrics.get(crux_name) or {}
        percentiles = entry.get("percentiles") or {}
        if not percentiles:
            continue

        def value_of(name: str):
            raw = percentiles.get(name)
            if raw is None:
                return None
            if key in CRUX_STRING_METRICS:
                return float(raw)
            return raw

        metrics[key] = {
            "p75": value_of("p75"),
            "p90": value_of("p90"),
        }
    return metrics


def build_crux_report(url: str, crux_json: dict) -> dict:
    """Assemble the final JSON report for a successful CrUX lookup."""
    record = (crux_json or {}).get("record") or {}
    metrics = parse_crux_metrics(crux_json)

    # Rating uses the official p75 assessment percentile.
    for key, entry in metrics.items():
        entry["rating"] = classify(key, entry["p75"])
        entry["threshold_basis"] = "p75"

    ratings = [entry["rating"] for entry in metrics.values()]
    if "poor" in ratings:
        overall = "poor"
    elif "needs_improvement" in ratings:
        overall = "needs_improvement"
    elif ratings:
        overall = "good"
    else:
        overall = None

    report = {
        "url": url,
        "data_source": "crux",
        "data_kind": "field",
        "data_source_note": (
            "Chrome UX Report field data (real Chrome users, 28-day window)."
        ),
        "percentiles_note": PERCENTILES_NOTE,
        "metrics": metrics,
        "overall": overall,
        "thresholds": THRESHOLDS,
    }
    if "collectionPeriod" in record:
        report["collection_period"] = record["collectionPeriod"]
    return report


# ---------------------------------------------------------------------------
# Lighthouse (lab data)
# ---------------------------------------------------------------------------


def resolve_lighthouse_command(no_lighthouse: bool) -> str | None:
    """Resolve the lighthouse command line, or None when unavailable.

    LIGHTHOUSE_CMD (a command line, split with shlex) overrides discovery —
    the documented test seam. Otherwise probe for a `lighthouse` executable,
    then for `npx lighthouse`.
    """
    if no_lighthouse:
        return None
    override = os.environ.get("LIGHTHOUSE_CMD")
    if override:
        return override
    if shutil.which("lighthouse"):
        return "lighthouse"
    if shutil.which("npx"):
        return "npx lighthouse"
    return None


def run_lighthouse(url: str, command: str, timeout: int = 180):
    """Run lighthouse in a temp dir and return (parsed_json, error_string)."""
    argv = shlex.split(command) + [
        url,
        "--quiet",
        "--output=json",
        "--output-path=lighthouse-report.json",
        "--chrome-flags=--headless --no-sandbox --disable-gpu --disable-dev-shm-usage",
    ]
    try:
        with tempfile.TemporaryDirectory(prefix="cwv-lighthouse-") as tmpdir:
            completed = subprocess.run(
                argv,
                cwd=tmpdir,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            report_path = os.path.join(tmpdir, "lighthouse-report.json")
            if not os.path.isfile(report_path):
                stderr = (completed.stderr or "").strip()[-300:]
                return None, (
                    f"lighthouse produced no report "
                    f"(exit {completed.returncode}){': ' + stderr if stderr else ''}"
                )
            with open(report_path, encoding="utf-8") as fh:
                return json.load(fh), None
    except FileNotFoundError:
        return None, "lighthouse command not found"
    except subprocess.TimeoutExpired:
        return None, f"lighthouse timed out after {timeout}s"
    except (OSError, ValueError) as exc:
        return None, f"lighthouse run failed: {exc}"


# Lighthouse audit id -> our metric key. INP is deliberately absent: lab
# tools cannot measure INP (no user input), and web.dev designates TBT as
# the lab proxy — reported separately, never as INP.
LIGHTHOUSE_AUDIT_MAP = {
    "largest-contentful-paint": "lcp",
    "cumulative-layout-shift": "cls",
    "first-contentful-paint": "fcp",
}


def build_lighthouse_report(url: str, lh_json: dict) -> dict:
    """Assemble the final JSON report for a successful Lighthouse run."""
    audits = (lh_json or {}).get("audits") or {}
    metrics: dict = {}
    for audit_id, key in LIGHTHOUSE_AUDIT_MAP.items():
        audit = audits.get(audit_id) or {}
        value = audit.get("numericValue")
        entry = {
            # Lab data: a single measurement, explicitly not a percentile.
            "value": value,
            "threshold_basis": "single lab measurement",
        }
        if key in THRESHOLDS:
            entry["rating"] = classify(key, value)
        else:
            # No web.dev published threshold for this metric (e.g. FCP):
            # reported raw, rating null — none invented.
            entry["rating"] = None
        metrics[key] = entry

    tbt_audit = audits.get("total-blocking-time") or {}
    tbt_value = tbt_audit.get("numericValue")
    metrics["tbt_proxy"] = {
        "value": tbt_value,
        "rating": None,  # no web.dev published threshold for TBT: none invented
        "note": (
            "Total Blocking Time — lab proxy for interactivity; web.dev "
            "recommends TBT in place of INP for lab tools. No web.dev "
            "threshold is published for TBT, so none is applied here."
        ),
    }

    # INP: honestly unavailable in lab data.
    metrics["inp"] = {
        "value": None,
        "rating": "unavailable",
        "note": (
            "INP is not measurable in lab data (no real user input). See "
            "https://web.dev/articles/inp — use TBT as the lab proxy or "
            "CrUX field data for INP."
        ),
    }

    rated = [entry["rating"] for key, entry in metrics.items() if key in THRESHOLDS]
    if rated and "poor" not in rated and "needs_improvement" not in rated:
        lab_overall = "good"
    elif rated and "poor" in rated:
        lab_overall = "poor"
    elif rated and "needs_improvement" in rated:
        lab_overall = "needs_improvement"
    else:
        lab_overall = None

    return {
        "url": url,
        "data_source": "lighthouse",
        "data_kind": "lab",
        "data_source_note": (
            "Lighthouse lab data: a single synthetic measurement, not field "
            "data and not a percentile — it is labeled as lab throughout."
        ),
        "metrics": metrics,
        "overall": lab_overall,
        "overall_note": (
            "Lab overall excludes INP: INP is not lab-measurable (see the "
            "inp metric note). Field INP requires CrUX."
        ),
        "percentiles_note": (
            "Lab data has no percentiles — one measurement per metric. "
            "Percentiles (p75/p90) come from CrUX field data only."
        ),
        "thresholds": THRESHOLDS,
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def parse_args(argv):
    """Parse the CLI. Returns a dict or raises ValueError with a message."""
    options = {
        "url": None,
        "api_key": None,
        "crux_endpoint": None,
        "no_lighthouse": False,
    }
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in ("-h", "--help"):
            raise ValueError("__help__")
        elif arg == "--api-key":
            i += 1
            if i >= len(argv):
                raise ValueError("--api-key requires a value")
            options["api_key"] = argv[i]
        elif arg == "--crux-endpoint":
            i += 1
            if i >= len(argv):
                raise ValueError("--crux-endpoint requires a value")
            options["crux_endpoint"] = argv[i]
        elif arg == "--no-lighthouse":
            options["no_lighthouse"] = True
        elif arg.startswith("--"):
            raise ValueError(f"unknown option: {arg}")
        else:
            if options["url"] is not None:
                raise ValueError("only one URL may be given")
            options["url"] = arg
        i += 1

    if not options["url"]:
        raise ValueError("a URL is required")
    if options["api_key"] is None:
        options["api_key"] = os.environ.get("GOOGLE_API_KEY") or None
    if options["crux_endpoint"] is None:
        options["crux_endpoint"] = (
            os.environ.get("CRUX_ENDPOINT") or DEFAULT_CRUX_ENDPOINT
        )
    return options


def main(argv) -> int:
    try:
        options = parse_args(argv)
    except ValueError as exc:
        if str(exc) == "__help__":
            sys.stdout.write(USAGE)
            return 0
        sys.stderr.write(f"error: {exc}\n\n{USAGE}")
        return 2

    url = options["url"]
    errors = []

    # ---- Primary: CrUX field data (requires an API key — optional ext.) ----
    if options["api_key"]:
        crux_json, crux_error = fetch_crux(
            url, options["api_key"], options["crux_endpoint"]
        )
        if crux_error:
            errors.append(crux_error)
        else:
            metrics = parse_crux_metrics(crux_json or {})
            if metrics:
                report = build_crux_report(url, crux_json)
                print(json.dumps(report, indent=2))
                return 0
            errors.append(
                "CrUX API returned no Core Web Vitals data for this URL "
                "(the record had none of the requested metrics — low-traffic "
                "pages often have no field data)."
            )
    else:
        # No key: not an error — CrUX is an optional extension.
        errors.append(
            "no CrUX API key provided (--api-key or GOOGLE_API_KEY; the "
            "CrUX extension is optional — see scripts/README.md)"
        )

    # ---- Fallback: local Lighthouse (lab data) ----
    command = resolve_lighthouse_command(options["no_lighthouse"])
    if command:
        lh_json, lh_error = run_lighthouse(url, command)
        if lh_json is not None:
            report = build_lighthouse_report(url, lh_json)
            print(json.dumps(report, indent=2))
            return 0
        errors.append(lh_error)
    elif not options["no_lighthouse"]:
        errors.append("lighthouse is not installed (tried `lighthouse` and `npx lighthouse`)")

    # ---- Fallback of fallback: clear JSON error, never fabricated data ----
    error_report = {
        "url": url,
        "error": "requires CrUX API key or Lighthouse",
        "detail": (
            "No Core Web Vitals data could be measured; nothing is reported "
            "rather than fabricated. To proceed: (1) pass --api-key or set "
            "GOOGLE_API_KEY for CrUX field data — see scripts/README.md for "
            "how to get a free key — or (2) install Lighthouse "
            "(`npm install -g lighthouse`) for lab data."
        ),
        "attempts": errors,
    }
    print(json.dumps(error_report, indent=2))
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))