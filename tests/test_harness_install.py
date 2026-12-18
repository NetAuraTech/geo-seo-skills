"""Tests for the harness-side install (--harness, --skills-root) and its
clean uninstall.

Each test installs into a temporary destination directory (a scratch home),
so the host's real ~/.agents/ and ~/.geo-seo-skills/ are never touched.
"""

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
INSTALL = REPO_ROOT / "scripts" / "install.py"
UNINSTALL = REPO_ROOT / "scripts" / "uninstall.py"


def run(script, *args):
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )


def make_install_dest(tmp_path):
    return tmp_path / "geo-seo-skills"


def make_harness_root(tmp_path):
    return tmp_path / "agents-home" / ".agents" / "scripts" / "geo-seo-skills"


def harness_install(tmp_path):
    """Install venv + harness runtime into scratch directories."""
    dest = make_install_dest(tmp_path)
    harness_root = make_harness_root(tmp_path)
    result = run(
        INSTALL,
        "--dest", str(dest),
        "--harness",
        "--harness-root", str(harness_root),
    )
    return result, dest, harness_root


def test_harness_install_copies_runtime_and_records_manifest(tmp_path):
    result, dest, harness_root = harness_install(tmp_path)
    assert result.returncode == 0, result.stderr

    assert (harness_root / "scripts" / "runner.py").is_file()
    assert (harness_root / "templates" / "report" / "report.md").is_file()
    assert (harness_root / "extensions" / "README.md").is_file()
    assert (harness_root / "plugins" / "opencode").is_dir()

    manifest = json.loads((dest / "manifest.json").read_text())
    listed = {Path(p) for p in manifest["created"]}
    assert harness_root / "scripts" in listed
    assert harness_root / "templates" in listed
    assert dest / "venv" in listed
    assert manifest["harness_root"] == str(harness_root)


def test_harness_install_does_not_copy_skills_or_tests(tmp_path):
    result, dest, harness_root = harness_install(tmp_path)
    assert result.returncode == 0, result.stderr

    assert not (harness_root / "skills").exists()
    assert not (harness_root / "tests").exists()
    assert not (harness_root / "docs").exists()


def test_harness_install_rewrites_installed_markdown_only(tmp_path):
    result, dest, harness_root = harness_install(tmp_path)
    assert result.returncode == 0, result.stderr

    # The installed copy of the schema template README must not contain bare
    # repo-relative runner calls; the source tree keeps its form.
    installed = harness_root / "templates" / "report" / "README.md"
    content = installed.read_text()
    assert "scripts/runner.py" not in content.replace(
        str(harness_root / "scripts" / "runner.py"), ""
    )
    assert str(harness_root / "scripts" / "runner.py") in content

    source = REPO_ROOT / "skills" / "ai-crawlers" / "WORKFLOW.md"
    assert "python scripts/runner.py robots_analyzer.py" in source.read_text()


def test_harness_install_refuses_existing_runtime(tmp_path):
    dest = make_install_dest(tmp_path)
    harness_root = make_harness_root(tmp_path)
    harness_root.mkdir(parents=True)

    result = run(
        INSTALL,
        "--dest", str(dest),
        "--harness",
        "--harness-root", str(harness_root),
    )
    assert result.returncode == 1
    assert "already exists" in result.stdout + result.stderr


def test_harness_uninstall_removes_runtime_and_leaves_no_residuals(tmp_path):
    result, dest, harness_root = harness_install(tmp_path)
    assert result.returncode == 0, result.stderr

    result = run(UNINSTALL, "--dest", str(dest))
    assert result.returncode == 0, result.stderr

    assert not harness_root.exists(), "harness runtime was not removed"
    assert not (dest / "venv").exists(), "venv was not removed"
    assert not (dest / "manifest.json").exists(), "manifest was not removed"
    assert not dest.exists() or not any(dest.iterdir()), "residual files remain"
    # The empty scratch agents-home chain must not linger either.
    assert not (tmp_path / "agents-home").exists(), "empty agents-home left behind"


def test_harness_uninstall_never_removes_nonempty_parents(tmp_path):
    result, dest, harness_root = harness_install(tmp_path)
    assert result.returncode == 0, result.stderr

    # A foreign tool living next to the installed runtime must survive, and
    # must keep its parent directory alive.
    foreign = harness_root.parent.parent / "scripts" / "other-tool"
    foreign.mkdir(parents=True)
    (foreign / "binary").write_text("#!/bin/sh\n")

    assert run(UNINSTALL, "--dest", str(dest)).returncode == 0
    assert (foreign / "binary").exists(), "foreign tool was removed"
    assert not harness_root.exists(), "harness runtime was not removed"


def test_plain_install_still_works_without_harness(tmp_path):
    dest = make_install_dest(tmp_path)
    result = run(INSTALL, "--dest", str(dest))
    assert result.returncode == 0, result.stderr

    assert (dest / "venv" / "bin" / "python").exists()
    manifest = json.loads((dest / "manifest.json").read_text())
    assert "harness_root" not in manifest

    assert run(UNINSTALL, "--dest", str(dest)).returncode == 0
    assert not (dest / "venv").exists()


def _make_fake_installed_skills(tmp_path):
    """A skills root with one of our skills (unrewritten) and one foreign."""
    skills_root = tmp_path / "agents" / "skills"
    ours = skills_root / "ai-crawlers"
    ours.mkdir(parents=True)
    (ours / "WORKFLOW.md").write_text(
        "run `python scripts/runner.py robots_analyzer.py <url>` and read "
        "`skills/ai-crawlers/references/crawlers.md`\n"
    )
    foreign = skills_root / "someone-elses-skill"
    foreign.mkdir()
    (foreign / "SKILL.md").write_text("---\nname: foreign\n---\n")
    return skills_root


def test_skills_root_rewrite_touches_only_our_skills(tmp_path):
    skills_root = _make_fake_installed_skills(tmp_path)
    result = run(INSTALL, "--skills-root", str(skills_root))
    assert result.returncode == 0, result.stderr

    workflow = (skills_root / "ai-crawlers" / "WORKFLOW.md").read_text()
    assert "python scripts/runner.py" not in workflow
    assert "../ai-crawlers/references/crawlers.md" in workflow
    # The runner reference points into the derived runtime root (sibling of
    # the skills root), not into the skill directory itself.
    derived_runtime = skills_root.parent / "scripts" / "geo-seo-skills"
    assert str(derived_runtime / "scripts" / "runner.py") in workflow

    # Foreign skill untouched.
    assert (skills_root / "someone-elses-skill" / "SKILL.md").read_text().startswith(
        "---"
    )


def test_skills_root_rewrite_is_idempotent(tmp_path):
    skills_root = _make_fake_installed_skills(tmp_path)
    first = run(INSTALL, "--skills-root", str(skills_root))
    assert first.returncode == 0, first.stderr
    after_first = (skills_root / "ai-crawlers" / "WORKFLOW.md").read_text()

    second = run(INSTALL, "--skills-root", str(skills_root))
    assert second.returncode == 0, second.stderr
    after_second = (skills_root / "ai-crawlers" / "WORKFLOW.md").read_text()
    assert after_first == after_second


def test_skills_root_missing_skill_is_reported_not_created(tmp_path):
    skills_root = tmp_path / "agents" / "skills"
    skills_root.mkdir(parents=True)
    result = run(INSTALL, "--skills-root", str(skills_root))
    assert result.returncode == 0, result.stderr
    assert "not present" in result.stdout
    # Only a report; no skill directory was created.
    assert not (skills_root / "ai-crawlers").exists()


def test_skills_root_copy_missing_installs_our_skills_only(tmp_path):
    skills_root = tmp_path / "agents" / "skills"
    skills_root.mkdir(parents=True)
    foreign = skills_root / "someone-elses-skill"
    foreign.mkdir()
    (foreign / "SKILL.md").write_text("---\nname: foreign\n---\n")

    result = run(INSTALL, "--skills-root", str(skills_root), "--copy-missing")
    assert result.returncode == 0, result.stderr

    copied = skills_root / "ai-crawlers" / "WORKFLOW.md"
    assert copied.is_file()
    content = copied.read_text()
    assert "python scripts/runner.py" not in content  # rewritten on copy
    assert (skills_root / "someone-elses-skill" / "SKILL.md").exists()


def test_skills_root_missing_dir_is_an_error(tmp_path):
    result = run(INSTALL, "--skills-root", str(tmp_path / "nope"))
    assert result.returncode == 1
    assert "does not exist" in result.stdout + result.stderr


def test_installed_runner_works_from_any_cwd(tmp_path):
    """End-to-end: the installed runtime's runner executes a bundled script
    when invoked from a completely different working directory."""
    result, dest, harness_root = harness_install(tmp_path)
    assert result.returncode == 0, result.stderr

    installed_runner = harness_root / "scripts" / "runner.py"
    elsewhere = tmp_path / "some-other-project"
    elsewhere.mkdir()
    proc = subprocess.run(
        [sys.executable, str(installed_runner), "hello.py"],
        cwd=elsewhere,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert "Hello" in proc.stdout


def test_installed_render_report_finds_its_template(tmp_path):
    """The installed render_report.py resolves templates/ relative to the
    installed runtime root, not the cwd."""
    result, dest, harness_root = harness_install(tmp_path)
    assert result.returncode == 0, result.stderr

    installed_runner = harness_root / "scripts" / "runner.py"
    audit = tmp_path / "audit.json"
    audit.write_text(
        json.dumps(
            {
                "site": "example.com",
                "audit_date": "2026-12-18",
                "overall_score": 70,
                "categories": [],
                "findings": [],
            }
        )
    )
    elsewhere = tmp_path / "another-cwd"
    elsewhere.mkdir()
    proc = subprocess.run(
        [
            sys.executable,
            str(installed_runner),
            "render_report.py",
            str(audit),
            "--output",
            str(elsewhere / "report.md"),
        ],
        cwd=elsewhere,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert (elsewhere / "report.md").exists()