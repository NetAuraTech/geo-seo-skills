"""Tests for scripts/rewrite_paths.py — the installed-layout path rewriting.

The rewriting only ever runs on the installed copies (harness install);
these tests call the pure functions on in-memory text and temporary trees,
so the source tree is never involved.
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from rewrite_paths import (  # noqa: E402
    rewrite_markdown_text,
    rewrite_markdown_tree,
)


RUNTIME = Path("/home/tester/.agents/scripts/geo-seo-skills")


def rewrite(text):
    return rewrite_markdown_text(text, RUNTIME)


def test_runner_reference_becomes_installed_path():
    out = rewrite("python scripts/runner.py fetch_page.py <url>")
    assert out == f"python {RUNTIME}/scripts/runner.py fetch_page.py <url>"


def test_bundled_script_reference_becomes_installed_path():
    out = rewrite("`scripts/fetch_page.py` returns structured JSON")
    assert out == f"`{RUNTIME}/scripts/fetch_page.py` returns structured JSON"


def test_lint_stats_reference_is_left_untouched():
    # lint_stats.py is repo CI tooling, not part of the installed runtime.
    text = "enforced by `scripts/lint_stats.py` (run in CI)"
    assert rewrite(text) == text


def test_templates_reference_becomes_installed_path():
    out = rewrite("Report output: `templates/report/report.md` via runner")
    assert out == f"Report output: `{RUNTIME}/templates/report/report.md` via runner"


def test_extensions_and_plugins_references_become_installed_paths():
    out = rewrite("see `extensions/README.md` and `plugins/opencode/README.md`")
    assert out == (
        f"see `{RUNTIME}/extensions/README.md` and "
        f"`{RUNTIME}/plugins/opencode/README.md`"
    )


def test_cross_skill_prose_reference_becomes_sibling_relative():
    out = rewrite("`skills/ai-crawlers/references/crawlers.md` is canonical")
    assert out == "`../ai-crawlers/references/crawlers.md` is canonical"


def test_relative_sibling_links_are_already_installed_form():
    # The source tree's relative markdown links already point at the sibling
    # skill dir — the installed layout keeps them as they are.
    text = "[crawlers](../ai-crawlers/references/crawlers.md)"
    assert rewrite(text) == text


def test_repo_root_link_targets_rewrite_to_runtime():
    # `](../../extensions/README.md)` from skills/<name>/ resolves to the
    # repo root's extensions/ — in the installed layout that is the runtime.
    text = "[extensions contract](../../extensions/README.md)"
    assert rewrite(text) == f"[extensions contract]({RUNTIME}/extensions/README.md)"


def test_repo_root_plugin_link_rewrites():
    text = "[OpenCode guard plugin](../../plugins/opencode/README.md)"
    assert rewrite(text) == (
        f"[OpenCode guard plugin]({RUNTIME}/plugins/opencode/README.md)"
    )


def test_skill_owned_templates_link_stays_relative():
    # schema-markup ships its own templates/schema/ inside the skill dir;
    # `](templates/…)` links there are correct in both layouts.
    text = "[templates/schema/](templates/schema/) and [README](templates/schema/README.md)"
    assert rewrite(text) == text


def test_link_text_is_not_rewritten_only_targets():
    text = "`templates/report/report.md` via [the renderer](WORKFLOW.md)"
    out = rewrite(text)
    assert out == f"`{RUNTIME}/templates/report/report.md` via [the renderer](WORKFLOW.md)"


def test_rewrite_is_idempotent():
    once = rewrite("run `scripts/runner.py hello.py` and read `skills/ai-crawlers/references/crawlers.md`")
    twice = rewrite(once)
    assert once == twice


def test_already_absolute_paths_are_not_double_matched():
    text = f"the runtime lives at {RUNTIME}/scripts/runner.py"
    assert rewrite(text) == text


def test_tree_rewrite_only_touches_markdown_and_counts_changes(tmp_path):
    (tmp_path / "a.md").write_text("run `scripts/runner.py hello.py`\n")
    (tmp_path / "b.md").write_text("no repo-relative paths here\n")
    sub = tmp_path / "references"
    sub.mkdir()
    (sub / "c.md").write_text(
        "cross-ref `skills/ai-crawlers/references/crawlers.md`\n"
    )
    (tmp_path / "d.txt").write_text("scripts/runner.py stays verbatim\n")

    changed = rewrite_markdown_tree(tmp_path)

    assert changed == 2  # a.md and references/c.md; b.md unchanged
    # Tree rewriting resolves against the tree root itself.
    assert (tmp_path / "a.md").read_text() == (
        f"run `{tmp_path}/scripts/runner.py hello.py`\n"
    )
    assert (sub / "c.md").read_text() == (
        "cross-ref `../ai-crawlers/references/crawlers.md`\n"
    )
    assert (tmp_path / "d.txt").read_text() == "scripts/runner.py stays verbatim\n"