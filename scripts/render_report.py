#!/usr/bin/env python3
"""Render a client-ready Markdown audit report from an audit findings JSON.

Usage:
    python scripts/runner.py render_report.py <audit.json>
    python scripts/runner.py render_report.py <audit.json> --output <report.md>

Reads an audit findings JSON and fills the template in templates/report/.
Standard library only. The rendered Markdown goes to stdout by default.

Honesty contract (spec #1, "Scoring contract"):
  * Scores are always labeled as a heuristic, never as a measured model.
  * The overall score is OMITTED when required checks are unverified —
    it is never estimated. The omitted section explains why and lists the
    unverified checks.

Expected audit JSON shape (see tests/fixtures/audit_sample.json):

    {
      "site": "example.com",
      "audit_date": "2026-12-17",
      "scores": {
        "heuristic": true,
        "overall": 72,                          // omit when required checks are unverified
        "required_unverified": ["..."],         // presence triggers score omission
        "categories": [
          {"name": "...", "score": 80, "checks_passed": 12, "checks_total": 15}
        ]
      },
      "findings": [
        {"id": "F-001", "severity": "critical|high|medium|low",
         "category": "...", "title": "...", "description": "...",
         "recommendation": "..."}
      ],
      "action_plan": [
        {"rank": 1, "title": "...", "impact": "high|medium|low",
         "effort": "low|medium|high", "dependencies": [2]}
      ]
    }
"""

import argparse
import json
import sys
from pathlib import Path

try:
    from _honesty import OMISSION_UNVERIFIED, score_omission
except ImportError:  # imported as part of the `scripts` package
    from scripts._honesty import OMISSION_UNVERIFIED, score_omission

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_PATH = REPO_ROOT / "templates" / "report" / "report.md"

SEVERITIES = ("critical", "high", "medium", "low")
IMPACTS = ("high", "medium", "low")
EFFORTS = ("low", "medium", "high")


def render_findings(findings):
    """Render findings grouped by severity (critical first)."""
    if not findings:
        return "_No findings recorded for this audit._"
    blocks = []
    for severity in SEVERITIES:
        matches = [f for f in findings if f.get("severity") == severity]
        if not matches:
            continue
        blocks.append(f"### {severity.capitalize()}")
        for finding in matches:
            finding_id = finding.get("id", "?")
            category = finding.get("category", "")
            title = finding.get("title", "")
            lines = [f"#### {finding_id}: {title}"]
            if category:
                lines.append(f"_Category: {category}_")
            description = finding.get("description")
            if description:
                lines.append(description)
            recommendation = finding.get("recommendation")
            if recommendation:
                lines.append(f"**Recommendation:** {recommendation}")
            blocks.append("\n\n".join(lines))
    return "\n\n".join(blocks) if blocks else "_No findings recorded for this audit._"


def render_score_section(scores):
    """Render the overall score section, honoring the honesty contract.

    The omission decision comes from the shared rule (scripts/_honesty.py,
    #73): required checks unverified or no overall score ⇒ the score is
    omitted, never estimated. This function only phrases the outcome.
    """
    score, reason = score_omission(scores)
    if score is None:
        lines = [
            "## Overall score",
            "",
            "**Omitted** — required checks are unverified, and the score is never "
            "estimated. Unverified checks:",
            "",
        ]
        unverified = (scores or {}).get("required_unverified") or []
        if unverified or reason == OMISSION_UNVERIFIED:
            lines.extend(f"- {check}" for check in unverified)
        else:
            lines.append("- No overall score was produced for this audit.")
        return "\n".join(lines)
    return "\n".join(
        [
            "## Overall score",
            "",
            f"**{score}/100** — heuristic for prioritizing a checklist, "
            "not a measured model.",
        ]
    )


def render_category_rows(categories):
    """Render the per-category breakdown table rows."""
    if not categories:
        return "| _No categories scored_ | — | — |"
    rows = []
    for category in categories:
        name = category.get("name", "?")
        score = category.get("score")
        score_text = f"{score}/100" if score is not None else "—"
        passed = category.get("checks_passed")
        total = category.get("checks_total")
        if passed is not None and total is not None:
            checks = f"{passed}/{total}"
        else:
            checks = "—"
        rows.append(f"| {name} | {score_text} | {checks} |")
    return "\n".join(rows)


def render_action_plan_rows(plan):
    """Render the prioritized action plan table rows."""
    if not plan:
        return "| — | _No action plan recorded_ | — | — | — |"
    rows = []
    for action in plan:
        rank = action.get("rank", "?")
        title = action.get("title", "?")
        impact = str(action.get("impact", "")).lower()
        impact = impact.capitalize() if impact in IMPACTS else "—"
        effort = str(action.get("effort", "")).lower()
        effort = effort.capitalize() if effort in EFFORTS else "—"
        deps = action.get("dependencies") or []
        deps_text = ", ".join(f"#{d}" for d in deps) if deps else "—"
        rows.append(f"| {rank} | {title} | {impact} | {effort} | {deps_text} |")
    return "\n".join(rows)


def render_report(audit):
    """Render the full report Markdown from an audit dict."""
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    scores = audit.get("scores") or {}
    replacements = {
        "{{SITE}}": audit.get("site", "Unknown site"),
        "{{AUDIT_DATE}}": audit.get("audit_date", "unknown date"),
        "{{SCORE_NATURE}}": "heuristic — a way of prioritizing a checklist, never a "
        "measured model or a citation probability",
        "{{SCORE_SECTION}}": render_score_section(scores),
        "{{CATEGORY_ROWS}}": render_category_rows(scores.get("categories") or []),
        "{{FINDINGS_SECTION}}": render_findings(audit.get("findings") or []),
        "{{ACTION_PLAN_ROWS}}": render_action_plan_rows(audit.get("action_plan") or []),
    }
    rendered = template
    for placeholder, value in replacements.items():
        rendered = rendered.replace(placeholder, value)
    return rendered


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("audit_json", help="path to the audit findings JSON file")
    parser.add_argument(
        "--output",
        "-o",
        help="write the rendered report to this file (default: stdout)",
    )
    args = parser.parse_args(argv)

    try:
        audit = json.loads(Path(args.audit_json).read_text(encoding="utf-8"))
    except OSError as exc:
        sys.stderr.write(f"error: cannot read audit JSON: {exc}\n")
        return 1
    except json.JSONDecodeError as exc:
        sys.stderr.write(f"error: invalid audit JSON: {exc}\n")
        return 1

    rendered = render_report(audit)

    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())