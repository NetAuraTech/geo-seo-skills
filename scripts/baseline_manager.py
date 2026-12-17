#!/usr/bin/env python3
"""baseline_manager.py — local audit baselines and like-for-like delta reports.

Stores audit results under a LOCAL data directory and compares two stored
baselines to produce a monthly delta report: score change (up/down/same, or
"omitted" when either score was omitted — never estimated), resolved
findings, detected regressions (new findings that were absent before), and
pages added/removed (when page lists are present).

Usage:
    python scripts/runner.py baseline_manager.py save --domain <domain> --audit <audit.json>
    python scripts/runner.py baseline_manager.py delta --domain <domain> [--from <YYYY-MM>] [--to <YYYY-MM>]
    python scripts/runner.py baseline_manager.py list --domain <domain>

Storage layout (LOCAL, never leaves the machine):

    ~/.geo-seo-skills/baselines/<domain>/<YYYY-MM>.json

The month file carries a `runs` array (multiple audits in one month are all
kept, ordered by audit date); the latest run of the month is the one the
delta reports compare. Override the directory with `--data-dir DIR` (also
`GEO_SEO_BASELINES_DIR`), which keeps tests and CI away from the real home.

Data directory (documented, no telemetry, no cloud sync):

  * The data lives under the user's home directory, in
    `~/.geo-seo-skills/baselines/`, and nowhere else. Nothing is uploaded,
    synced, or reported — the skill has no network component.
  * The directory survives skill updates (it is user data, not repo data).
  * Removal is manual and complete: `rm -rf ~/.geo-seo-skills/baselines`
    (or the whole `~/.geo-seo-skills` tree). The uninstaller only removes
    what its own manifest created; baselines are user data and are never
    touched by it.
  * Explicitly OUT of scope: no CRM, no prospect tracking, no proposal
    generation. Baselines are measurement records, not sales records.

Honesty contract (spec #1) and measure-protocol like-for-like rules
(skills/geo-optimizer/references/measure-protocol.md):

  * A score is never estimated. When either compared run omitted its overall
    score, the delta says "omitted" for the change and no number is printed.
  * Comparisons are like-for-like: findings are matched by their stable id
    (the join key), pages by their exact URL, and coverage/condition
    differences (unverified checks, different finding or page sets) are
    disclosed in the report header. A less-covered period never reads as a
    worse period: a finding that was simply not observed in one period is
    disclosed as not observed, never counted as a regression or a
    resolution.
  * Missing baselines are a clear error, never an empty "no change" report.

Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from _honesty import score_omission
except ImportError:  # imported as part of the `scripts` package
    from scripts._honesty import score_omission

DATA_DIR_ENV = "GEO_SEO_BASELINES_DIR"
DEFAULT_DATA_DIR = Path.home() / ".geo-seo-skills" / "baselines"
MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
OMISSION_LABEL = "omitted"

SCORE_NATURE_NOTE = (
    "Scores are a heuristic for prioritizing a checklist — never a measured "
    "model. This report compares only what both audits observed; unobserved "
    "findings or pages are disclosed, never counted as regressions."
)


def emit(payload, stream=None):
    """Print a JSON payload to stdout (single line + newline)."""
    (stream or sys.stdout).write(json.dumps(payload, ensure_ascii=False, indent=2))
    (stream or sys.stdout).write("\n")


def error_exit(payload, code=1):
    """Print a JSON error payload to stderr and exit with `code`."""
    payload = {"ok": False, **payload}
    sys.stderr.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    sys.exit(code)


# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------


def resolve_data_dir(cli_value=None) -> Path:
    """Resolve the baselines data directory (CLI flag > env var > default)."""
    if cli_value:
        return Path(cli_value).expanduser()
    env_value = os.environ.get(DATA_DIR_ENV)
    if env_value:
        return Path(env_value).expanduser()
    return DEFAULT_DATA_DIR


def normalize_domain(domain: str) -> str:
    """Normalize a domain for use as a directory name.

    Strips a scheme, leading `www.`, trailing dot and path; lowercases. The
    result is a safe single path component (anything that would escape is
    rejected by the caller).
    """
    cleaned = domain.strip().lower()
    cleaned = re.sub(r"^[a-z]+://", "", cleaned)
    cleaned = cleaned.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
    cleaned = cleaned.rstrip(".")
    if cleaned.startswith("www."):
        cleaned = cleaned[4:]
    return cleaned


def validate_domain(domain: str) -> str:
    """Return the normalized domain or raise ValueError when unusable."""
    if not domain or not domain.strip():
        raise ValueError("a non-empty --domain is required")
    normalized = normalize_domain(domain)
    if not normalized or normalized in (".", ".."):
        raise ValueError(f"unusable domain: {domain!r}")
    if any(ch in normalized for ch in ("/", "\\", "\x00")):
        raise ValueError(f"domain must not contain path separators: {domain!r}")
    if not re.match(r"^[a-z0-9]([a-z0-9.-]*[a-z0-9])?$", normalized):
        raise ValueError(f"domain contains unexpected characters: {domain!r}")
    return normalized


def domain_dir(data_dir: Path, domain: str) -> Path:
    return data_dir / validate_domain(domain)


def month_of_audit(audit: dict) -> str:
    """The YYYY-MM month a stored run belongs to (its audit date)."""
    date_text = str(audit.get("audit_date") or "")
    match = re.match(r"^(\d{4})-(\d{2})", date_text)
    if not match:
        raise ValueError(
            f"audit has no valid audit_date (expected YYYY-MM-DD): {date_text!r}"
        )
    return f"{match.group(1)}-{match.group(2)}"


def overall_score(audit: dict):
    """The overall score of an audit, or None when omitted (never estimated).

    The omission decision is the shared rule (scripts/_honesty.py, #73):
    `scores.required_unverified` present, or no overall score at all. On top
    of that rule, a stored score must be numeric to be reported here (a
    non-numeric `overall` is not a score); the renderer does not apply this
    extra guard — the difference is documented in _honesty.py, not unified.
    """
    score, _reason = score_omission(audit.get("scores") or {})
    return score if isinstance(score, (int, float)) else None


def extract_pages(audit: dict) -> list | None:
    """Page URLs of an audit, when the audit carries a page list.

    Accepted shapes: a top-level `pages` list of URL strings, a list of
    objects with a `url` key, or a `pages` object with a `urls` list. When
    the audit carries no page list at all, returns None — pages added/
    removed are then reported as "not present in the audit", never as an
    empty list that could read as "no change".
    """
    if "pages" not in audit:
        return None
    pages = audit["pages"]
    if isinstance(pages, dict):
        pages = pages.get("urls")
    if not isinstance(pages, list):
        return None
    urls = []
    for page in pages:
        if isinstance(page, str) and page.strip():
            urls.append(page.strip())
        elif isinstance(page, dict):
            url = page.get("url")
            if isinstance(url, str) and url.strip():
                urls.append(url.strip())
    return urls


def extract_condition(audit: dict) -> dict:
    """The comparison conditions worth disclosing (like-for-like header).

    Mirrors the measure protocol: what was compared, and under which
    recorded conditions. Absent conditions are disclosed as unknown, never
    silently assumed equal.
    """
    scores = audit.get("scores") or {}
    unverified = scores.get("required_unverified") or []
    conditions = {
        "audit_date": audit.get("audit_date"),
        "checks_unverified": len(unverified) if unverified else 0,
        "score_omitted": overall_score(audit) is None,
        "findings_count": len(audit.get("findings") or []),
        "pages_present": extract_pages(audit) is not None,
    }
    for key in ("locale", "surface", "settings", "model_version"):
        if key in audit:
            conditions[key] = audit[key]
    return conditions


def build_run_record(audit: dict, audit_path: Path) -> dict:
    """The stored run record: the audit plus its storage metadata."""
    record = dict(audit)
    record["stored_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    record["source_file"] = str(audit_path)
    return record


def load_month_file(path: Path) -> dict | None:
    """Load a month file, or None when it does not exist."""
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read baseline file {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"baseline file is not a JSON object: {path}")
    return data


def save_baseline(data_dir: Path, domain: str, audit_path: Path) -> dict:
    """Store an audit result under <data_dir>/<domain>/<YYYY-MM>.json.

    The month file keeps a `runs` array: every audit of the month is kept
    (the latest run of the month wins the delta comparisons, the array
    preserves the month's history).
    """
    try:
        audit = json.loads(audit_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"cannot read audit file {audit_path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid audit JSON in {audit_path}: {exc}") from exc
    if not isinstance(audit, dict):
        raise ValueError(f"audit file must contain a JSON object: {audit_path}")

    domain_norm = validate_domain(domain)
    month = month_of_audit(audit)
    run = build_run_record(audit, audit_path)

    target_dir = domain_dir(data_dir, domain_norm)
    target_dir.mkdir(parents=True, exist_ok=True)
    month_path = target_dir / f"{month}.json"

    month_file = load_month_file(month_path) or {"domain": domain_norm, "runs": []}
    runs = month_file.get("runs")
    if not isinstance(runs, list):
        runs = []
    runs.append(run)
    runs.sort(key=lambda r: str(r.get("audit_date") or ""))
    month_file = {
        "domain": domain_norm,
        "month": month,
        "runs": runs,
        "latest_run": runs[-1] if runs else None,
    }
    month_path.write_text(
        json.dumps(month_file, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    return {
        "ok": True,
        "action": "save",
        "domain": domain_norm,
        "month": month,
        "path": str(month_path),
        "runs_in_month": len(runs),
        "audit_date": run.get("audit_date"),
        "score_omitted": overall_score(audit) is None,
        "data_dir": str(data_dir),
    }


def list_baselines(data_dir: Path, domain: str) -> dict:
    """List the stored baselines (month files + run summaries) of a domain."""
    domain_norm = validate_domain(domain)
    target = domain_dir(data_dir, domain_norm)
    months = []
    if target.is_dir():
        for path in sorted(target.glob("*.json")):
            month_key = path.stem
            if not MONTH_RE.match(month_key):
                continue
            try:
                month_file = load_month_file(path)
            except ValueError as exc:
                months.append({"month": month_key, "error": str(exc)})
                continue
            runs = (month_file or {}).get("runs") or []
            latest = (month_file or {}).get("latest_run") or (runs[-1] if runs else None)
            months.append(
                {
                    "month": month_key,
                    "path": str(path),
                    "runs": len(runs),
                    "latest_audit_date": (latest or {}).get("audit_date"),
                    "latest_score_omitted": (
                        overall_score(latest) is None if latest else True
                    ),
                }
            )
    return {
        "ok": True,
        "action": "list",
        "domain": domain_norm,
        "data_dir": str(data_dir),
        "directory_exists": target.is_dir(),
        "months": months,
    }


# ---------------------------------------------------------------------------
# Delta report
# ---------------------------------------------------------------------------


def select_runs_for_comparison(month_file: dict) -> tuple[dict, list[str]]:
    """The run a month contributes to a comparison, plus disclosure notes."""
    runs = month_file.get("runs") or []
    latest = month_file.get("latest_run") or (runs[-1] if runs else None)
    notes = []
    if latest is None:
        notes.append("the month file carries no runs — nothing to compare")
    elif len(runs) > 1:
        notes.append(
            f"{len(runs)} runs stored this month; the latest run "
            f"({latest.get('audit_date')}) is the one compared"
        )
    return latest, notes


def load_baseline_for_month(data_dir: Path, domain: str, month: str) -> tuple[dict | None, list[str]]:
    """Load the latest run stored for a YYYY-MM month, with disclosure notes."""
    target = domain_dir(data_dir, domain) / f"{month}.json"
    month_file = load_month_file(target)
    if month_file is None:
        return None, []
    return select_runs_for_comparison(month_file)


def month_bounds(months: list[str]) -> tuple[str, str]:
    """Resolve the from/to months of a delta (defaults: last two stored)."""
    if len(months) >= 2:
        return months[-2], months[-1]
    if len(months) == 1:
        return None, months[0]
    return None, None


def available_months(data_dir: Path, domain: str) -> list[str]:
    target = domain_dir(data_dir, domain)
    if not target.is_dir():
        return []
    return sorted(p.stem for p in target.glob("*.json") if MONTH_RE.match(p.stem))


def findings_by_id(audit: dict) -> dict[str, dict]:
    """Findings of an audit keyed by their stable id (the comparison join key)."""
    indexed = {}
    for finding in audit.get("findings") or []:
        if not isinstance(finding, dict):
            continue
        finding_id = finding.get("id")
        if finding_id is None:
            # A finding without an id cannot be joined across periods; it is
            # kept but keyed by its title so it still shows up once.
            finding_id = f"__no-id__:{finding.get('title', '?')}"
        indexed[str(finding_id)] = finding
    return indexed


def score_change(previous, current) -> dict:
    """The score change between two runs — or an explicit omission.

    Returns {"status": "omitted"} when either side omitted its score (never
    estimated), otherwise {"status": "up"|"down"|"same", "delta": int,
    "from": int, "to": int}.
    """
    if previous is None or current is None:
        return {
            "status": OMISSION_LABEL,
            "from": previous,
            "to": current,
            "note": (
                "The overall score was omitted in at least one period "
                "(required checks unverified). A score is never estimated, "
                "so no change is reported."
            ),
        }
    delta = int(current) - int(previous)
    status = "same" if delta == 0 else ("up" if delta > 0 else "down")
    return {"status": status, "delta": delta, "from": int(previous), "to": int(current)}


def build_delta_report(data_dir: Path, domain: str, month_from: str | None, month_to: str | None) -> dict:
    """Compare two stored baselines of a domain and build the delta report."""
    months = available_months(data_dir, domain)
    if not months:
        raise ValueError(
            f"no baselines stored for domain {domain!r} in {data_dir} — "
            "save an audit first (baseline_manager.py save --domain ... --audit ...)"
        )
    if month_from and not MONTH_RE.match(month_from):
        raise ValueError(f"invalid --from month: {month_from!r} (expected YYYY-MM)")
    if month_to and not MONTH_RE.match(month_to):
        raise ValueError(f"invalid --to month: {month_to!r} (expected YYYY-MM)")
    if month_from and month_from not in months:
        raise ValueError(f"no baseline stored for {month_from} — available: {', '.join(months)}")
    if month_to and month_to not in months:
        raise ValueError(f"no baseline stored for {month_to} — available: {', '.join(months)}")
    if month_from and month_to and month_from >= month_to:
        raise ValueError(
            f"--from ({month_from}) must be earlier than --to ({month_to})"
        )

    if not month_from and not month_to:
        month_from, month_to = month_bounds(months)
    elif not month_to:
        # --from given without --to: compare against the latest stored month.
        month_to = months[-1]
        if month_from >= month_to:
            raise ValueError(
                f"--from ({month_from}) must be earlier than the latest stored month ({month_to})"
            )
    elif not month_from:
        # --to given without --from: compare against the month before it.
        earlier = [m for m in months if m < month_to]
        month_from = earlier[-1] if earlier else None
        if month_from is None:
            raise ValueError(
                f"no baseline stored before {month_to} — nothing to compare against"
            )

    previous_run, prev_notes = load_baseline_for_month(data_dir, domain, month_from)
    current_run, cur_notes = load_baseline_for_month(data_dir, domain, month_to)
    if previous_run is None or current_run is None:
        raise ValueError(
            f"missing baseline for {domain!r}: "
            f"{month_from if previous_run is None else month_to} has no stored runs"
        )

    disclosures = list(prev_notes) + list(cur_notes)

    previous_score = overall_score(previous_run)
    current_score = overall_score(current_run)
    change = score_change(previous_score, current_score)

    previous_findings = findings_by_id(previous_run)
    current_findings = findings_by_id(current_run)
    previous_ids = set(previous_findings)
    current_ids = set(current_findings)

    resolved = []
    for finding_id in sorted(previous_ids - current_ids):
        finding = previous_findings[finding_id]
        resolved.append(
            {
                "id": finding_id,
                "severity": finding.get("severity"),
                "title": finding.get("title"),
            }
        )

    regressions = []
    for finding_id in sorted(current_ids - previous_ids):
        finding = current_findings[finding_id]
        regressions.append(
            {
                "id": finding_id,
                "severity": finding.get("severity"),
                "title": finding.get("title"),
            }
        )

    # Like-for-like disclosure: a finding present on only one side is an
    # observation difference, not proof of improvement or regression. The
    # report says which periods each side was observed in.
    if previous_ids - current_ids:
        disclosures.append(
            "Resolved findings were observed in the earlier period and were "
            "not observed in the later one; a finding that was simply not "
            "re-run is a coverage difference, not proof of a fix."
        )
    if current_ids - previous_ids:
        disclosures.append(
            "Regression findings were observed in the later period and were "
            "not observed in the earlier one; they may be new or simply not "
            "covered before — the coverage difference is disclosed, not "
            "resolved either way."
        )

    pages = None
    previous_pages = extract_pages(previous_run)
    current_pages = extract_pages(current_run)
    if previous_pages is not None and current_pages is not None:
        previous_set = set(previous_pages)
        current_set = set(current_pages)
        pages = {
            "present": True,
            "added": sorted(current_set - previous_set),
            "removed": sorted(previous_set - current_set),
            "previous_count": len(previous_set),
            "current_count": len(current_set),
        }
    else:
        pages = {
            "present": False,
            "note": (
                "At least one period carries no page list; pages added/"
                "removed are not reported rather than fabricated."
            ),
        }

    conditions = {
        "previous": extract_condition(previous_run),
        "current": extract_condition(current_run),
    }
    if conditions["previous"].get("score_omitted") != conditions["current"].get(
        "score_omitted"
    ):
        disclosures.append(
            "The overall score was omitted in exactly one of the two periods; "
            "the score change is reported as 'omitted', never estimated."
        )
    if conditions["previous"].get("checks_unverified") != conditions["current"].get(
        "checks_unverified"
    ):
        disclosures.append(
            "The number of unverified checks differs between periods; the "
            "comparison is not strictly like-for-like on coverage."
        )

    return {
        "ok": True,
        "action": "delta",
        "domain": domain,
        "comparison": {"from": month_from, "to": month_to},
        "score_change": change,
        "resolved_findings": resolved,
        "regressions": regressions,
        "pages": pages,
        "coverage": {
            "previous_findings_observed": sorted(previous_ids),
            "current_findings_observed": sorted(current_ids),
        },
        "conditions": conditions,
        "disclosures": disclosures,
        "notes": SCORE_NATURE_NOTE,
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    # --data-dir is accepted both globally and after the subcommand, so the
    # flag can sit anywhere on the command line. The subcommand copies use
    # SUPPRESS defaults so they never overwrite a value the global parser
    # already captured.
    def add_data_dir(parser, default):
        parser.add_argument(
            "--data-dir",
            default=default,
            help=(
                "baselines data directory (default: ~/.geo-seo-skills/baselines; "
                f"override with {DATA_DIR_ENV})"
            ),
        )

    global_parser = argparse.ArgumentParser(add_help=False)
    add_data_dir(global_parser, None)
    sub_parser = argparse.ArgumentParser(add_help=False)
    add_data_dir(sub_parser, argparse.SUPPRESS)

    parser = argparse.ArgumentParser(
        prog="baseline_manager.py",
        parents=[global_parser],
        description=(
            "Store audit baselines locally and compare two stored months "
            "(like-for-like delta reports). No CRM, no prospect tracking, "
            "no proposal generation."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    save = sub.add_parser("save", parents=[sub_parser],
                          help="store an audit result as a baseline")
    save.add_argument("--domain", required=True, help="domain being baselined")
    save.add_argument("--audit", required=True, help="path to the audit JSON file")

    delta = sub.add_parser("delta", parents=[sub_parser],
                           help="compare two stored baselines (monthly delta)")
    delta.add_argument("--domain", required=True, help="domain to compare")
    delta.add_argument("--from", dest="month_from", default=None, help="earlier month (YYYY-MM)")
    delta.add_argument("--to", dest="month_to", default=None, help="later month (YYYY-MM)")

    listing = sub.add_parser("list", parents=[sub_parser],
                             help="list the stored baselines of a domain")
    listing.add_argument("--domain", required=True, help="domain to list")
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    data_dir = resolve_data_dir(args.data_dir)

    try:
        if args.command == "save":
            result = save_baseline(data_dir, args.domain, Path(args.audit))
        elif args.command == "delta":
            result = build_delta_report(
                data_dir, args.domain, args.month_from, args.month_to
            )
        elif args.command == "list":
            result = list_baselines(data_dir, args.domain)
        else:  # pragma: no cover — argparse enforces the command
            parser.error(f"unknown command: {args.command}")
            return 2
    except ValueError as exc:
        error_exit({"error": str(exc)})
    except OSError as exc:
        error_exit({"error": f"cannot access the data directory: {exc}"})

    emit(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())