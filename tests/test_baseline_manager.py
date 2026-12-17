"""Tests for the baseline manager (spec seam: scripts/baseline_manager.py).

The manager is tested as a CLI: audit JSON files in, JSON payloads out, all
stored under a tmp_path data directory — the real ~/.geo-seo-skills is never
touched (every test passes --data-dir pointing at tmp_path).

Covered (ticket #24 acceptance criteria):
  * baseline created (save then list)
  * delta report generated (score change + resolved + regression detected)
  * regression detection
  * omitted-score handling (delta says "omitted", never estimates)
  * missing baseline (clear error)
  * like-for-like disclosure (coverage differences are stated)
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
BASELINE_MANAGER = REPO_ROOT / "scripts" / "baseline_manager.py"
RUNNER = REPO_ROOT / "scripts" / "runner.py"


def run_manager(*args, data_dir, runner=False):
    """Invoke baseline_manager.py as a CLI with an isolated --data-dir."""
    script = RUNNER if runner else BASELINE_MANAGER
    prefix = [str(RUNNER), "baseline_manager.py"] if runner else [str(BASELINE_MANAGER)]
    cmd = [sys.executable, *prefix, *args, "--data-dir", str(data_dir)]
    return subprocess.run(cmd, capture_output=True, text=True)


def write_audit(path: Path, *, site="example.com", audit_date="2026-11-15",
                overall=70, unverified=None, findings=None, pages=None):
    """Write a minimal audit JSON file and return its path."""
    audit = {"site": site, "audit_date": audit_date}
    scores = {"heuristic": True}
    if unverified:
        scores["required_unverified"] = unverified
    if overall is not None and not unverified:
        scores["overall"] = overall
    audit["scores"] = scores
    if findings is not None:
        audit["findings"] = findings
    if pages is not None:
        audit["pages"] = pages
    path.write_text(json.dumps(audit, indent=2), encoding="utf-8")
    return path


def finding(finding_id, title, severity="high"):
    return {
        "id": finding_id,
        "severity": severity,
        "category": "test",
        "title": title,
        "description": "test finding",
        "recommendation": "test recommendation",
    }


# ---------------------------------------------------------------------------
# save + list: baseline created, organized by domain + date
# ---------------------------------------------------------------------------


def test_save_then_list_creates_baseline(tmp_path):
    """save stores the audit under <domain>/<YYYY-MM>.json; list shows it."""
    data_dir = tmp_path / "baselines"
    audit = write_audit(
        tmp_path / "audit.json",
        audit_date="2026-11-15",
        findings=[finding("F-001", "First finding")],
    )

    result = run_manager("save", "--domain", "example.com", "--audit", str(audit),
                         data_dir=data_dir)
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["ok"] is True
    assert payload["domain"] == "example.com"
    assert payload["month"] == "2026-11"
    stored = Path(payload["path"])
    assert stored.is_file()
    assert stored == data_dir / "example.com" / "2026-11.json"
    stored_data = json.loads(stored.read_text(encoding="utf-8"))
    assert stored_data["domain"] == "example.com"
    assert len(stored_data["runs"]) == 1
    assert stored_data["runs"][0]["scores"]["overall"] == 70

    listed = run_manager("list", "--domain", "example.com", data_dir=data_dir)
    assert listed.returncode == 0, listed.stderr
    listing = json.loads(listed.stdout)
    assert listing["ok"] is True
    assert listing["months"][0]["month"] == "2026-11"
    assert listing["months"][0]["runs"] == 1
    assert listing["months"][0]["latest_audit_date"] == "2026-11-15"


def test_save_keeps_multiple_runs_of_a_month(tmp_path):
    """Multiple audits in one month are all kept in the runs array."""
    data_dir = tmp_path / "baselines"
    first = write_audit(tmp_path / "a1.json", audit_date="2026-11-05", overall=60,
                        findings=[finding("F-001", "Old finding")])
    second = write_audit(tmp_path / "a2.json", audit_date="2026-11-20", overall=75,
                         findings=[])
    for audit in (first, second):
        result = run_manager("save", "--domain", "example.com", "--audit", str(audit),
                             data_dir=data_dir)
        assert result.returncode == 0, result.stderr

    stored = json.loads((data_dir / "example.com" / "2026-11.json").read_text())
    assert len(stored["runs"]) == 2
    assert stored["latest_run"]["scores"]["overall"] == 75


def test_list_unknown_domain_is_empty_not_an_error(tmp_path):
    """Listing a domain with no baselines returns an empty listing (ok)."""
    data_dir = tmp_path / "baselines"
    result = run_manager("list", "--domain", "nowhere.example", data_dir=data_dir)
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["ok"] is True
    assert payload["months"] == []


# ---------------------------------------------------------------------------
# delta: score change + resolved + regression detected
# ---------------------------------------------------------------------------


def test_delta_report_score_change_resolved_and_regression(tmp_path):
    """The delta compares two months: score up, one resolved, one regression."""
    data_dir = tmp_path / "baselines"
    november = write_audit(
        tmp_path / "nov.json",
        audit_date="2026-11-15",
        overall=60,
        findings=[
            finding("F-001", "Robots blocks AI crawlers", "critical"),
            finding("F-002", "Thin product content"),
            finding("F-003", "Redirect chains"),
        ],
    )
    december = write_audit(
        tmp_path / "dec.json",
        audit_date="2026-12-15",
        overall=72,
        findings=[
            finding("F-002", "Thin product content"),
            finding("F-004", "Missing sameAs links", "low"),
        ],
    )
    for audit in (november, december):
        assert run_manager("save", "--domain", "example.com", "--audit", str(audit),
                           data_dir=data_dir).returncode == 0

    result = run_manager("delta", "--domain", "example.com",
                         "--from", "2026-11", "--to", "2026-12", data_dir=data_dir)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["ok"] is True
    assert report["comparison"] == {"from": "2026-11", "to": "2026-12"}

    # Score change: 60 -> 72 is an improvement.
    change = report["score_change"]
    assert change["status"] == "up"
    assert change["delta"] == 12
    assert change["from"] == 60
    assert change["to"] == 72

    # Resolved: F-001 and F-003 were observed in November, not in December.
    resolved_ids = [f["id"] for f in report["resolved_findings"]]
    assert "F-001" in resolved_ids
    assert "F-003" in resolved_ids
    assert "F-002" not in resolved_ids  # still present in both periods

    # Regression: F-004 is new in December.
    regression_ids = [f["id"] for f in report["regressions"]]
    assert "F-004" in regression_ids
    assert "F-001" not in regression_ids


def test_delta_score_down_and_same(tmp_path):
    """The delta reports down and same score changes correctly."""
    data_dir = tmp_path / "baselines"
    march = write_audit(tmp_path / "m.json", audit_date="2026-03-10", overall=80,
                        findings=[])
    april = write_audit(tmp_path / "ap.json", audit_date="2026-04-10", overall=70,
                        findings=[])
    may = write_audit(tmp_path / "my.json", audit_date="2026-05-10", overall=70,
                      findings=[])
    for audit in (march, april, may):
        run_manager("save", "--domain", "example.com", "--audit", str(audit),
                    data_dir=data_dir)

    down = run_manager("delta", "--domain", "example.com",
                       "--from", "2026-03", "--to", "2026-04", data_dir=data_dir)
    report = json.loads(down.stdout)
    assert report["score_change"]["status"] == "down"
    assert report["score_change"]["delta"] == -10

    same = run_manager("delta", "--domain", "example.com",
                       "--from", "2026-04", "--to", "2026-05", data_dir=data_dir)
    report = json.loads(same.stdout)
    assert report["score_change"]["status"] == "same"
    assert report["score_change"]["delta"] == 0


def test_delta_defaults_to_latest_two_months(tmp_path):
    """Without --from/--to, the delta compares the last two stored months."""
    data_dir = tmp_path / "baselines"
    for month, day, overall in (("2026-10", "05", 50), ("2026-11", "05", 65),
                                ("2026-12", "05", 70)):
        audit = write_audit(tmp_path / f"a{month}.json",
                            audit_date=f"{month}-{day}", overall=overall, findings=[])
        run_manager("save", "--domain", "example.com", "--audit", str(audit),
                    data_dir=data_dir)

    result = run_manager("delta", "--domain", "example.com", data_dir=data_dir)
    report = json.loads(result.stdout)
    assert report["comparison"] == {"from": "2026-11", "to": "2026-12"}
    assert report["score_change"]["delta"] == 5


# ---------------------------------------------------------------------------
# pages added / removed
# ---------------------------------------------------------------------------


def test_delta_reports_pages_added_and_removed(tmp_path):
    """When page lists are present, the delta reports added/removed pages."""
    data_dir = tmp_path / "baselines"
    november = write_audit(
        tmp_path / "nov.json",
        audit_date="2026-11-15", overall=60, findings=[],
        pages=["https://example.com/", "https://example.com/old-pricing"],
    )
    december = write_audit(
        tmp_path / "dec.json",
        audit_date="2026-12-15", overall=68, findings=[],
        pages=["https://example.com/", "https://example.com/new-pricing"],
    )
    for audit in (november, december):
        run_manager("save", "--domain", "example.com", "--audit", str(audit),
                    data_dir=data_dir)

    report = json.loads(
        run_manager("delta", "--domain", "example.com",
                    "--from", "2026-11", "--to", "2026-12", data_dir=data_dir).stdout
    )
    assert report["pages"]["present"] is True
    assert report["pages"]["added"] == ["https://example.com/new-pricing"]
    assert report["pages"]["removed"] == ["https://example.com/old-pricing"]


def test_delta_pages_absent_is_disclosed_not_fabricated(tmp_path):
    """Without page lists in an audit, pages are 'not present', never empty."""
    data_dir = tmp_path / "baselines"
    november = write_audit(tmp_path / "nov.json", audit_date="2026-11-15",
                           overall=60, findings=[])
    december = write_audit(tmp_path / "dec.json", audit_date="2026-12-15",
                           overall=65, findings=[],
                           pages=["https://example.com/"])
    for audit in (november, december):
        run_manager("save", "--domain", "example.com", "--audit", str(audit),
                    data_dir=data_dir)

    report = json.loads(
        run_manager("delta", "--domain", "example.com",
                    "--from", "2026-11", "--to", "2026-12", data_dir=data_dir).stdout
    )
    assert report["pages"]["present"] is False
    assert "added" not in report["pages"]


# ---------------------------------------------------------------------------
# honesty contract: omitted score never estimated; like-for-like disclosure
# ---------------------------------------------------------------------------


def test_delta_omitted_score_is_never_estimated(tmp_path):
    """When a period omitted its score, the delta says 'omitted' — no number."""
    data_dir = tmp_path / "baselines"
    november = write_audit(
        tmp_path / "nov.json",
        audit_date="2026-11-15",
        overall=None,
        unverified=["Server-side rendering status — unverified"],
        findings=[finding("F-001", "Some finding")],
    )
    december = write_audit(
        tmp_path / "dec.json",
        audit_date="2026-12-15",
        overall=68,
        findings=[finding("F-001", "Some finding")],
    )
    for audit in (november, december):
        run_manager("save", "--domain", "example.com", "--audit", str(audit),
                    data_dir=data_dir)

    report = json.loads(
        run_manager("delta", "--domain", "example.com",
                    "--from", "2026-11", "--to", "2026-12", data_dir=data_dir).stdout
    )
    change = report["score_change"]
    assert change["status"] == "omitted"
    assert "delta" not in change  # no fabricated number
    assert change["from"] is None
    assert change["to"] == 68
    assert "never estimated" in change["note"].lower()
    # The omission is also disclosed in the report disclosures.
    assert any("omitted" in d.lower() for d in report["disclosures"])


def test_delta_like_for_like_discloses_coverage(tmp_path):
    """The delta discloses coverage/conditions differences, not silent ones."""
    data_dir = tmp_path / "baselines"
    november = write_audit(
        tmp_path / "nov.json",
        audit_date="2026-11-15", overall=60,
        findings=[finding("F-001", "Old finding")],
    )
    december = write_audit(
        tmp_path / "dec.json",
        audit_date="2026-12-15", overall=60,
        unverified=["Training-bot policy confirmation — unverified"],
        findings=[finding("F-002", "New finding")],
    )
    for audit in (november, december):
        run_manager("save", "--domain", "example.com", "--audit", str(audit),
                    data_dir=data_dir)

    report = json.loads(
        run_manager("delta", "--domain", "example.com",
                    "--from", "2026-11", "--to", "2026-12", data_dir=data_dir).stdout
    )
    # Coverage difference (unverified-check count differs) is disclosed.
    assert any("unverified" in d.lower() for d in report["disclosures"])
    # Both observation sets are stated (coverage, not a worse period).
    assert report["coverage"]["previous_findings_observed"] == ["F-001"]
    assert report["coverage"]["current_findings_observed"] == ["F-002"]
    assert any("coverage" in d.lower() for d in report["disclosures"])
    # Conditions are recorded per period.
    assert report["conditions"]["previous"]["audit_date"] == "2026-11-15"
    assert report["conditions"]["current"]["checks_unverified"] == 1


# ---------------------------------------------------------------------------
# errors: missing baseline, invalid input
# ---------------------------------------------------------------------------


def test_delta_missing_baseline_is_a_clear_error(tmp_path):
    """A delta on a domain with no stored baselines fails with a clear error."""
    data_dir = tmp_path / "baselines"
    result = run_manager("delta", "--domain", "ghost.example", data_dir=data_dir)
    assert result.returncode != 0
    payload = json.loads(result.stderr)
    assert payload["ok"] is False
    assert "no baselines stored" in payload["error"].lower()


def test_delta_missing_one_month_is_a_clear_error(tmp_path):
    """Comparing against a month that was never stored is a clear error."""
    data_dir = tmp_path / "baselines"
    audit = write_audit(tmp_path / "dec.json", audit_date="2026-12-15",
                        overall=70, findings=[])
    run_manager("save", "--domain", "example.com", "--audit", str(audit),
                data_dir=data_dir)

    result = run_manager("delta", "--domain", "example.com",
                         "--from", "2026-11", "--to", "2026-12", data_dir=data_dir)
    assert result.returncode != 0
    payload = json.loads(result.stderr)
    assert "no baseline stored" in payload["error"].lower()


def test_save_rejects_unusable_audit(tmp_path):
    """An audit without a valid date is rejected with a clear error."""
    data_dir = tmp_path / "baselines"
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"site": "example.com"}), encoding="utf-8")
    result = run_manager("save", "--domain", "example.com", "--audit", str(bad),
                         data_dir=data_dir)
    assert result.returncode != 0
    payload = json.loads(result.stderr)
    assert "audit_date" in payload["error"]


# ---------------------------------------------------------------------------
# integration: the runner can invoke the manager (the documented entry point)
# ---------------------------------------------------------------------------


def test_manager_runs_through_the_runner(tmp_path):
    """`python scripts/runner.py baseline_manager.py ...` works (runner seam)."""
    data_dir = tmp_path / "baselines"
    audit = write_audit(tmp_path / "a.json", audit_date="2026-12-01", overall=55,
                        findings=[])
    result = run_manager("save", "--domain", "example.com", "--audit", str(audit),
                         data_dir=data_dir, runner=True)
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["ok"] is True
    assert (data_dir / "example.com" / "2026-12.json").is_file()


def test_data_dir_flag_accepted_before_and_after_subcommand(tmp_path):
    """--data-dir works in both positions (global flag not clobbered)."""
    data_dir = tmp_path / "baselines"
    audit = write_audit(tmp_path / "a.json", audit_date="2026-12-01", overall=55,
                        findings=[])
    # Flag after the subcommand (run_manager's position).
    first = run_manager("save", "--domain", "example.com", "--audit", str(audit),
                        data_dir=data_dir)
    assert first.returncode == 0, first.stderr
    # Flag before the subcommand: the subcommand default must not clobber it.
    before = subprocess.run(
        [sys.executable, str(BASELINE_MANAGER), "--data-dir", str(data_dir),
         "save", "--domain", "example.com", "--audit", str(audit)],
        capture_output=True, text=True,
    )
    assert before.returncode == 0, before.stderr
    payload = json.loads(before.stdout)
    assert payload["path"] == str(data_dir / "example.com" / "2026-12.json")