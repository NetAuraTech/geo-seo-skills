"""Tests for the agent-driven bootstrap (issue #81).

The skills carry a shared bootstrap reference (skills/_bootstrap.md) that
every SKILL.md points at; the agent clones the repo into the stable cache
dir (~/.cache/geo-seo-skills/source by convention) and runs the installer
from that checkout. These tests cover the installer-side behavior: the
shared file is installed and rewritten safely, the source dir is recorded
in the manifest, the bootstrap text survives rewrite_paths.py, double-run
idempotency, and the SKILL.md < 1 KB budget.

Every test installs into a scratch home under tmp_path — the real
~/.agents/ and ~/.geo-seo-skills/ are never touched.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
INSTALL = REPO_ROOT / "scripts" / "install.py"
UNINSTALL = REPO_ROOT / "scripts" / "uninstall.py"

sys.path.insert(0, str(REPO_ROOT / "scripts"))
from rewrite_paths import rewrite_markdown_text  # noqa: E402


def run(script, *args, cwd=REPO_ROOT):
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
    )


def one_command_install(home, *extra):
    """One-command install against a scratch home (real home untouched)."""
    return run(
        INSTALL,
        "--dest", str(home / ".geo-seo-skills"),
        "--harness-root", str(home / ".agents" / "scripts" / "geo-seo-skills"),
        "--skills-root", str(home / ".agents" / "skills"),
        *extra,
    )


def read_manifest(home):
    return json.loads((home / ".geo-seo-skills" / "manifest.json").read_text())


# --- the shared bootstrap reference ships and survives the rewrite -----------


def test_bootstrap_reference_exists_and_is_referenced():
    """Every skill's SKILL.md points at the shared bootstrap reference, and
    the reference itself exists (the < 1 KB budget forced the shared-file
    placement — the agent follows the pointer)."""
    bootstrap = REPO_ROOT / "skills" / "_bootstrap.md"
    assert bootstrap.is_file(), "skills/_bootstrap.md is missing"
    text = bootstrap.read_text()
    # The documented bootstrap sequence: clone into the stable cache dir,
    # then run the installer from the clone.
    assert "git clone https://github.com/NetAuraTech/geo-seo-skills.git" in text
    assert "~/.cache/geo-seo-skills/source/scripts/install.py" in text
    # The runtime-missing check the agent performs first.
    assert "~/.agents/scripts/geo-seo-skills/scripts/runner.py" in text
    # The honesty contract: honest stop on failure, visible command.
    assert "honestly" in text
    for skill_md in sorted((REPO_ROOT / "skills").glob("*/SKILL.md")):
        body = skill_md.read_text()
        assert "_bootstrap.md" in body, (
            f"{skill_md} does not reference the bootstrap"
        )


def test_bootstrap_survives_path_rewriting():
    """The bootstrap text is written so rewrite_paths.py leaves it intact:
    the clone command, the cache paths, and the runtime check all survive
    (absolute ~/… paths are protected; nothing repo-relative in it)."""
    text = (REPO_ROOT / "skills" / "_bootstrap.md").read_text()
    rewritten = rewrite_markdown_text(text, "/some/runtime/root")
    assert rewritten == text, "rewrite_paths.py modified the bootstrap text"
    # The clone URL and cache-dir paths are still there verbatim.
    assert "git clone https://github.com/NetAuraTech/geo-seo-skills.git" in rewritten
    assert "~/.cache/geo-seo-skills/source" in rewritten
    # And the SKILL.md pointer (a relative ../ link) survives too.
    skill_text = (REPO_ROOT / "skills" / "geo-optimizer" / "SKILL.md").read_text()
    assert "[../_bootstrap.md](../_bootstrap.md)" in rewrite_markdown_text(
        skill_text, "/some/runtime/root"
    )


def test_installer_copies_bootstrap_into_skills_root(tmp_path):
    """The one-command install copies skills/_bootstrap.md next to the
    installed skill directories (so every ../_bootstrap.md pointer resolves)
    and records it in the manifest."""
    home = tmp_path / "home"
    home.mkdir()
    result = one_command_install(home)
    assert result.returncode == 0, result.stdout + result.stderr

    installed = home / ".agents" / "skills" / "_bootstrap.md"
    assert installed.is_file(), "the bootstrap reference was not installed"
    text = installed.read_text()
    assert "git clone https://github.com/NetAuraTech/geo-seo-skills.git" in text
    assert "~/.cache/geo-seo-skills/source" in text

    manifest = read_manifest(home)
    assert installed in {Path(p) for p in manifest["created"]}, (
        "the bootstrap reference is not manifest-tracked (uninstall would "
        "orphan it)"
    )


def test_installed_skill_pointers_resolve(tmp_path):
    """In the installed layout, the pointer in an installed SKILL.md
    (../_bootstrap.md) resolves to the installed bootstrap file — and the
    installed bootstrap text still carries the clone command intact."""
    home = tmp_path / "home"
    home.mkdir()
    result = one_command_install(home)
    assert result.returncode == 0, result.stdout + result.stderr

    skills_root = home / ".agents" / "skills"
    skill_md = (skills_root / "geo-optimizer" / "SKILL.md").read_text()
    assert "_bootstrap.md" in skill_md
    # The relative pointer resolves from the skill directory.
    target = (skills_root / "geo-optimizer" / ".." / "_bootstrap.md").resolve()
    assert target.is_file()
    assert "git clone" in target.read_text()


def test_bootstrap_never_follows_a_symlink(tmp_path):
    """A symlink squatting on the shared filename is reported and left
    untouched — the installer never writes through a symlink (the same
    invariant the skill-directory copy enforces)."""
    home = tmp_path / "home"
    home.mkdir()
    skills_root = home / ".agents" / "skills"
    skills_root.mkdir(parents=True)
    target = tmp_path / "elsewhere.md"
    target.write_text("foreign content\n")
    squat = skills_root / "_bootstrap.md"
    squat.symlink_to(target)

    result = one_command_install(home)
    assert result.returncode == 0, result.stdout + result.stderr
    assert target.read_text() == "foreign content\n", "symlink target was written through"
    assert squat.is_symlink(), "the symlink was replaced"
    assert "left untouched" in result.stdout


# --- source-dir recording (the cache-dir story) -------------------------------


def test_checkout_run_records_source_dir(tmp_path):
    """A full setup run from a checkout records the checkout as source_dir
    in the manifest (the bootstrap's cached clone is recorded the same way
    when the agent runs the installer from it)."""
    home = tmp_path / "home"
    home.mkdir()
    result = one_command_install(home)
    assert result.returncode == 0, result.stdout + result.stderr

    manifest = read_manifest(home)
    assert manifest["source_dir"] == str(REPO_ROOT)
    assert "Source recorded in manifest" in result.stdout


def test_source_dir_flag_records_explicit_source_on_self_update(tmp_path):
    """--source-dir records an explicit source checkout on a self-update
    re-run (the installed runtime has no checkout of its own; the agent
    bootstrap passes the cache dir it cloned into). From a checkout run the
    checkout itself is the recorded source — --source-dir is a
    self-update-side override."""
    home = tmp_path / "home"
    home.mkdir()
    first = one_command_install(home)
    assert first.returncode == 0, first.stdout + first.stderr

    runtime = home / ".agents" / "scripts" / "geo-seo-skills"
    fake_source = tmp_path / "cache-source"
    fake_source.mkdir()
    result = subprocess.run(
        [
            sys.executable, str(runtime / "scripts" / "install.py"),
            "--source-dir", str(fake_source),
        ],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        env={"HOME": str(home), "PATH": "/usr/bin:/bin"},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    manifest = read_manifest(home)
    assert manifest["source_dir"] == str(fake_source)


def test_self_update_carries_recorded_source(tmp_path):
    """A self-update re-run from the installed runtime (frozen snapshot, no
    checkout) keeps the previously recorded source_dir — the cached clone
    stays discoverable for the next refresh."""
    home = tmp_path / "home"
    home.mkdir()
    first = one_command_install(home)
    assert first.returncode == 0, first.stdout + first.stderr

    runtime = home / ".agents" / "scripts" / "geo-seo-skills"
    result = subprocess.run(
        [sys.executable, str(runtime / "scripts" / "install.py")],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        env={"HOME": str(home), "PATH": "/usr/bin:/bin"},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    manifest = read_manifest(home)
    assert manifest["source_dir"] == str(REPO_ROOT), (
        "self-update lost the recorded source"
    )


def test_source_dir_is_record_only_never_read(tmp_path):
    """--source-dir never reads from or writes to the recorded directory:
    a non-existent source path is still recorded on a self-update re-run
    (the installer runs from its own tree; the record is metadata for a
    later refresh)."""
    home = tmp_path / "home"
    home.mkdir()
    first = one_command_install(home)
    assert first.returncode == 0, first.stdout + first.stderr

    runtime = home / ".agents" / "scripts" / "geo-seo-skills"
    missing = tmp_path / "does-not-exist"
    result = subprocess.run(
        [
            sys.executable, str(runtime / "scripts" / "install.py"),
            "--source-dir", str(missing),
        ],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        env={"HOME": str(home), "PATH": "/usr/bin:/bin"},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert not missing.exists(), "the installer created the source dir"
    manifest = read_manifest(home)
    assert manifest["source_dir"] == str(missing)


# --- double-run idempotency (two skills bootstrapping in one session) ---------


def test_double_install_is_idempotent(tmp_path):
    """The bootstrap scenario: two skills invoked before the first install
    finished → the installer ran twice. The second run is safe: same trees,
    same manifest shape, no residuals."""
    home = tmp_path / "home"
    home.mkdir()
    first = one_command_install(home)
    assert first.returncode == 0, first.stdout + first.stderr

    runtime = home / ".agents" / "scripts" / "geo-seo-skills"
    skills_root = home / ".agents" / "skills"

    def snapshot(root):
        return {
            str(p.relative_to(root)): (
                p.read_bytes() if p.is_file() else "<dir>"
            )
            for p in sorted(root.rglob("*"))
            if not any(part.startswith("venv") for part in p.relative_to(root).parts)
        }

    before_runtime, before_skills = snapshot(runtime), snapshot(skills_root)

    second = one_command_install(home)
    assert second.returncode == 0, second.stdout + second.stderr
    assert snapshot(runtime) == before_runtime, "runtime changed on re-run"
    assert snapshot(skills_root) == before_skills, "skill copies changed on re-run"
    # The venv is kept, not rebuilt.
    assert "venv already present" in second.stdout
    # The bootstrap file is in place and manifest-tracked after both runs.
    assert (skills_root / "_bootstrap.md").is_file()
    manifest = read_manifest(home)
    assert skills_root / "_bootstrap.md" in {Path(p) for p in manifest["created"]}


def test_uninstall_removes_bootstrap_reference(tmp_path):
    """Manifest-tracked uninstall: the shared bootstrap file is removed with
    everything else the installer created (no orphan)."""
    home = tmp_path / "home"
    home.mkdir()
    result = one_command_install(home)
    assert result.returncode == 0, result.stdout + result.stderr

    uninstall = run(UNINSTALL, "--dest", str(home / ".geo-seo-skills"))
    assert uninstall.returncode == 0, uninstall.stdout + uninstall.stderr
    assert not (home / ".agents" / "skills" / "_bootstrap.md").exists()
    assert not (home / ".geo-seo-skills").exists()


# --- the SKILL.md size budget (CONTRIBUTING: < 1 KB) ---------------------------


def test_every_skill_md_stays_under_1kb():
    """The bootstrap pointer fits the < 1 KB budget in every SKILL.md —
    this is why the bootstrap lives in the shared reference file."""
    for skill_md in sorted((REPO_ROOT / "skills").glob("*/SKILL.md")):
        size = len(skill_md.read_bytes())
        assert size < 1024, f"{skill_md} is {size} bytes (budget: < 1024)"
