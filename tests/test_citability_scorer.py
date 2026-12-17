"""Citability scorer tested as a CLI (the "scripts seam" from spec #1).

Inputs are local HTML fixture files under tests/fixtures/citability/ or URLs
served by the local fixture site; the output is JSON on stdout. No internal
function structure is asserted, and no network-level mocks are used.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
RUNNER = REPO_ROOT / "scripts" / "runner.py"
FIXTURES = REPO_ROOT / "tests" / "fixtures" / "citability"


def run_scorer(*args):
    """Invoke the scorer through the documented runner; return CompletedProcess."""
    return subprocess.run(
        [sys.executable, str(RUNNER), "citability_scorer.py", *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )


def score_file(name):
    """Run the scorer on a fixture file and return the parsed JSON output."""
    result = run_scorer(str(FIXTURES / name))
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


# --- slice 1: passage extraction ---------------------------------------------


def test_extraction_splits_blocks_between_headings_and_skips_nav_footer():
    out = score_file("page.html")
    texts = [p["text"] for p in out["passages"]]
    # A block per heading section.
    assert len(texts) >= 2
    assert any("Citability is the degree" in t for t in texts)
    assert any("Front-load the answer" in t for t in texts)
    # Nav, script, style and footer content never leak into passages.
    joined = " ".join(texts) + json.dumps(out)
    for forbidden in ("must never appear", "nav-script text"):
        assert forbidden not in joined


# --- slice 2: per-pillar scores, ordering, flags, labeling -------------------

PILLARS = {"answer_block_quality", "self_containment", "structure", "evidence_density"}


def pillars_of(out, name):
    passage = next(p for p in out["passages"] if p["text"].startswith(name))
    assert set(passage["pillars"]) == PILLARS
    for score in passage["pillars"].values():
        assert 0 <= score <= 100
    assert 0 <= passage["score"] <= 100
    return passage


def test_output_is_labeled_as_readiness_heuristic_never_probability():
    out = score_file("page.html")
    assert out["label"] == "readiness heuristic, not citation probability"
    assert out["weights_note"] == (
        "this scorer's heuristic for prioritizing a checklist, not a measured model"
    )
    assert set(out["weights"]) == PILLARS
    # The score must never be presented as a citation probability.
    assert "citation probability" not in out["label"].replace(
        "readiness heuristic, not citation probability", ""
    )


def test_definition_passage_scores_high():
    out = score_file("definition.html")
    passage = pillars_of(out, "What is citability")
    assert passage["pillars"]["answer_block_quality"] >= 70
    assert passage["pillars"]["self_containment"] >= 70
    assert passage["score"] >= 70


def test_list_passage_gets_structure_credit():
    out = score_file("list.html")
    passage = pillars_of(out, "Checklist")
    assert passage["pillars"]["structure"] >= 50


def test_table_passage_gets_structure_credit():
    out = score_file("table.html")
    passage = pillars_of(out, "Plan comparison")
    assert passage["pillars"]["structure"] >= 50


def test_sourced_stats_earn_evidence_credit():
    out = score_file("sourced_stats.html")
    passage = pillars_of(out, "Sourced numbers")
    assert passage["pillars"]["evidence_density"] >= 50
    assert "unsourced-stats" not in passage["flags"]


def test_unsourced_stats_are_penalized_with_flag():
    out = score_file("unsourced_stats.html")
    passage = pillars_of(out, "Number stuffing")
    assert "unsourced-stats" in passage["flags"]
    assert passage["pillars"]["evidence_density"] <= 30, (
        "number-stuffing must earn no evidence bonus"
    )


def test_filler_passage_scores_lowest_and_flagged():
    out = score_file("filler.html")
    filler = pillars_of(out, "In this article")
    definition = score_file("definition.html")
    definition_passage = pillars_of(definition, "What is citability")
    assert "filler" in filler["flags"]
    assert filler["score"] < definition_passage["score"]


def test_no_optimal_word_range_pseudoscience_anywhere():
    """The scorer must never ship a pseudo-scientific word-count threshold
    (the predecessor's "134-167 words" claim), in code or in output."""
    source = (REPO_ROOT / "scripts" / "citability_scorer.py").read_text()
    assert "134" not in source
    assert "167" not in source
    range_claim = re.compile(
        r"optimal[^.\n]{0,60}\d+\s*[-–]\s*\d+\s*words", re.IGNORECASE
    )
    assert not range_claim.search(source)
    for name in ("definition", "list", "table", "sourced_stats",
                 "unsourced_stats", "filler"):
        out = score_file(f"{name}.html")
        dumped = json.dumps(out).lower()
        assert not range_claim.search(dumped)


def test_passage_ordering_reflects_readiness():
    """Ordered output: structured, self-contained passages rank above filler."""
    names = {
        "filler": "In this article",
        "list": "Checklist",
        "definition": "What is citability",
    }
    ranked = []
    for name, prefix in names.items():
        out = score_file(f"{name}.html")
        passage = next(p for p in out["passages"] if p["text"].startswith(prefix))
        ranked.append((passage["score"], name))
    ranked.sort(reverse=True)
    order = [name for _, name in ranked]
    assert order.index("filler") == len(order) - 1, "filler must rank last"
    assert "definition" in order[:2] or "list" in order[:2]


# --- slice 3: URL input over real HTTP + error handling ----------------------


def test_url_input_fetched_and_scored(fixture_server):
    """A URL argument is fetched with stdlib urllib and scored (real HTTP,
    no network mocks — the local fixture server serves the page)."""
    result = run_scorer(fixture_server.url("/index.html"))
    assert result.returncode == 0, result.stderr
    out = json.loads(result.stdout)
    assert out["label"] == "readiness heuristic, not citation probability"
    assert out["source"] == fixture_server.url("/index.html")
    texts = " ".join(p["text"] for p in out["passages"])
    assert "Local fixture site" in texts


def test_missing_input_exits_nonzero():
    result = run_scorer(str(FIXTURES / "does-not-exist.html"))
    assert result.returncode != 0
    assert "does-not-exist" in (result.stdout + result.stderr)


def test_missing_argument_shows_usage():
    result = run_scorer()
    assert result.returncode != 0
    assert "usage" in (result.stdout + result.stderr).lower()