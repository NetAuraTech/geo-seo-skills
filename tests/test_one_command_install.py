"""Tests for the one-command harness-side install (issue #79).

`scripts/install.py` with no flags does the whole harness-side setup — venv +
runtime + skill copies + path rewriting — idempotently and manifest-tracked,
and the installed runtime's own install.py can re-run it on itself
(self-update). Every test installs into a scratch home under tmp_path (the
default locations are derived from the real home, so the tests override them
via --dest/--harness-root/--skills-root), so the host's real ~/.agents/ and
~/.geo-seo-skills/ are never touched.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
INSTALL = REPO_ROOT / "scripts" / "install.py"
UNINSTALL = REPO_ROOT / "scripts" / "uninstall.py"


def run(script, *args, cwd=REPO_ROOT):
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
    )


def scratch_home(tmp_path, name="home"):
    """A scratch home directory; all default install paths are derived from it."""
    home = tmp_path / name
    home.mkdir(parents=True, exist_ok=True)
    return home


def one_command_install(home, *extra):
    """Run the one-command install against a scratch home (all three
    default roots overridden — the real home is never touched)."""
    return run(
        INSTALL,
        "--dest", str(home / ".geo-seo-skills"),
        "--harness-root", str(home / ".agents" / "scripts" / "geo-seo-skills"),
        "--skills-root", str(home / ".agents" / "skills"),
        *extra,
    )


def installed_runtime(home):
    return home / ".agents" / "scripts" / "geo-seo-skills"


def installed_skills(home):
    return home / ".agents" / "skills"


def read_manifest(home):
    return json.loads((home / ".geo-seo-skills" / "manifest.json").read_text())


def snapshot(root):
    """Deterministic {relative path: content} map of a tree (for idempotency
    comparison). Symlinks and files are recorded as content; directories are
    recorded by presence."""
    out = {}
    for path in sorted(Path(root).rglob("*")):
        rel = str(path.relative_to(root))
        if path.is_symlink():
            out[rel] = f"symlink:{path.readlink()}"
        elif path.is_file():
            out[rel] = path.read_text(encoding="utf-8", errors="replace")
        else:
            out[rel] = "<dir>"
    return out


def make_foreign_skill(skills_root, name="someone-elses-skill"):
    """A foreign skill directory that must survive every install run."""
    foreign = skills_root / name
    foreign.mkdir(parents=True, exist_ok=True)
    (foreign / "SKILL.md").write_text("---\nname: foreign\n---\nforeign body\n")
    return foreign


def overwrite_skill_copy(skills_root, name="ai-crawlers", marker="\n<!-- npx skills update -->\n"):
    """Simulate an `npx skills update`-style overwrite: the skill copy is
    replaced with the repo's unrewritten form (repo-relative paths restored)."""
    dst = skills_root / name
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(REPO_ROOT / "skills" / name, dst)
    workflow = dst / "WORKFLOW.md"
    if workflow.exists():
        workflow.write_text(workflow.read_text() + marker)
    return dst


# --- first-time install (no flags / --update) -------------------------------


def test_one_command_installs_everything_in_one_run(tmp_path):
    home = scratch_home(tmp_path)
    result = one_command_install(home)
    assert result.returncode == 0, result.stdout + result.stderr

    # venv
    assert (home / ".geo-seo-skills" / "venv" / "bin" / "python").exists()
    # runtime
    runtime = installed_runtime(home)
    assert (runtime / "scripts" / "runner.py").is_file()
    assert (runtime / "templates" / "report" / "report.md").is_file()
    assert (runtime / "extensions" / "README.md").is_file()
    assert (runtime / "plugins" / "opencode").is_dir()
    # skill copies (all of our skills, copied by the installer itself)
    skills_root = installed_skills(home)
    for skill_dir in (REPO_ROOT / "skills").iterdir():
        if skill_dir.is_dir():
            assert (skills_root / skill_dir.name / "SKILL.md").is_file(), (
                f"skill {skill_dir.name} was not copied"
            )
    # manifest records all three roots
    manifest = read_manifest(home)
    assert manifest["harness_root"] == str(runtime)
    assert manifest["skills_root"] == str(skills_root)
    listed = {Path(p) for p in manifest["created"]}
    assert home / ".geo-seo-skills" / "venv" in listed
    assert runtime / "scripts" in listed
    assert skills_root / "ai-crawlers" in listed


def test_one_command_rewrites_installed_copies_only(tmp_path):
    home = scratch_home(tmp_path)
    result = one_command_install(home)
    assert result.returncode == 0, result.stdout + result.stderr

    runtime = installed_runtime(home)
    skills_root = installed_skills(home)

    # Installed skill copy: repo-relative runner calls are rewritten to the
    # installed runtime; skill-internal relative links stay as they are.
    workflow = (skills_root / "ai-crawlers" / "WORKFLOW.md").read_text()
    assert "python scripts/runner.py" not in workflow
    assert str(runtime / "scripts" / "runner.py") in workflow
    assert "[references/crawlers.md](references/crawlers.md)" in workflow

    # Installed runtime markdown: same rewriting.
    template_readme = (runtime / "templates" / "report" / "README.md").read_text()
    assert "scripts/runner.py" not in template_readme.replace(
        str(runtime / "scripts" / "runner.py"), ""
    )
    assert str(runtime / "scripts" / "runner.py") in template_readme

    # The source tree keeps its repo-relative form.
    source = (REPO_ROOT / "skills" / "ai-crawlers" / "WORKFLOW.md").read_text()
    assert "python scripts/runner.py robots_analyzer.py" in source


def test_one_command_does_not_copy_tests_or_docs(tmp_path):
    home = scratch_home(tmp_path)
    result = one_command_install(home)
    assert result.returncode == 0, result.stdout + result.stderr

    runtime = installed_runtime(home)
    assert not (runtime / "tests").exists()
    assert not (runtime / "docs").exists()
    assert not (runtime / "skills").exists()


# --- idempotency --------------------------------------------------------------


def test_one_command_rerun_is_idempotent(tmp_path):
    home = scratch_home(tmp_path)
    first = one_command_install(home)
    assert first.returncode == 0, first.stdout + first.stderr

    runtime = installed_runtime(home)
    skills_root = installed_skills(home)
    before_runtime = snapshot(runtime)
    before_skills = snapshot(skills_root)

    second = one_command_install(home)
    assert second.returncode == 0, second.stdout + second.stderr

    assert snapshot(runtime) == before_runtime, "runtime tree changed on re-run"
    assert snapshot(skills_root) == before_skills, "skill copies changed on re-run"
    # The venv survives the re-run untouched.
    assert (home / ".geo-seo-skills" / "venv" / "bin" / "python").exists()
    # The manifest is still valid and complete.
    manifest = read_manifest(home)
    listed = {Path(p) for p in manifest["created"]}
    assert runtime / "scripts" in listed
    assert skills_root / "ai-crawlers" in listed


def test_one_command_update_flag_matches_no_flags(tmp_path):
    home = scratch_home(tmp_path)
    result = one_command_install(home, "--update")
    assert result.returncode == 0, result.stdout + result.stderr

    runtime = installed_runtime(home)
    skills_root = installed_skills(home)
    before = snapshot(runtime), snapshot(skills_root)

    again = one_command_install(home, "--update")
    assert again.returncode == 0, again.stdout + again.stderr
    assert (snapshot(runtime), snapshot(skills_root)) == before


def test_one_command_keeps_venv_and_reports_it(tmp_path):
    home = scratch_home(tmp_path)
    first = one_command_install(home)
    assert first.returncode == 0, first.stdout + first.stderr

    second = one_command_install(home)
    assert second.returncode == 0, second.stdout + second.stderr
    assert "venv already present" in second.stdout
    assert (home / ".geo-seo-skills" / "venv" / "bin" / "python").exists()


# --- self-update from the installed runtime -----------------------------------


def test_self_update_from_installed_runtime(tmp_path):
    """The installed runtime's own install.py re-runs the full setup on
    itself by absolute path, from a scratch home, with no checkout involved."""
    home = scratch_home(tmp_path)
    first = one_command_install(home)
    assert first.returncode == 0, first.stdout + first.stderr

    runtime = installed_runtime(home)
    installed_installer = runtime / "scripts" / "install.py"
    assert installed_installer.is_file()

    # Simulate the documented one-line self-update: absolute path, no flags,
    # no checkout, cwd somewhere else entirely.
    elsewhere = tmp_path / "some-other-project"
    elsewhere.mkdir()
    result = subprocess.run(
        [sys.executable, str(installed_installer)],
        cwd=str(elsewhere),
        capture_output=True,
        text=True,
        env={"HOME": str(home), "PATH": "/usr/bin:/bin"},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "frozen snapshot" in result.stdout

    # Everything is still installed and rewritten.
    assert (home / ".geo-seo-skills" / "venv" / "bin" / "python").exists()
    assert (runtime / "scripts" / "runner.py").is_file()
    workflow = (installed_skills(home) / "ai-crawlers" / "WORKFLOW.md").read_text()
    assert "python scripts/runner.py" not in workflow
    assert str(runtime / "scripts" / "runner.py") in workflow
    manifest = read_manifest(home)
    listed = {Path(p) for p in manifest["created"]}
    assert runtime / "scripts" in listed
    assert installed_skills(home) / "ai-crawlers" in listed


def test_self_update_is_a_frozen_snapshot(tmp_path):
    """Re-running from the installed tree refreshes the install from its own
    tree: a marker file added to the source copy survives the re-run (the
    installed copy is not reverted to an older version), and the install
    stays rewritten."""
    home = scratch_home(tmp_path)
    first = one_command_install(home)
    assert first.returncode == 0, first.stdout + first.stderr

    runtime = installed_runtime(home)
    # Add a marker to the INSTALLED runtime's script (what a newer version
    # would look like) and re-run the installed installer on itself.
    marker = runtime / "scripts" / "marker_from_newer_version.txt"
    marker.write_text("newer version marker\n")

    result = subprocess.run(
        [sys.executable, str(runtime / "scripts" / "install.py")],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        env={"HOME": str(home), "PATH": "/usr/bin:/bin"},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    # The frozen snapshot keeps the newer-version marker: the self-update
    # refreshes the install state, not the code version.
    assert marker.exists(), "self-update reverted the installed tree"
    workflow = (installed_skills(home) / "ai-crawlers" / "WORKFLOW.md").read_text()
    assert "python scripts/runner.py" not in workflow


def test_checkout_run_refreshes_runtime_and_skills(tmp_path):
    """Running the installer from a checkout (the repo) refreshes the
    installed runtime and skill copies from the checkout — the documented
    'uninstall + one command from an updated checkout' refresh story."""
    home = scratch_home(tmp_path)
    first = one_command_install(home)
    assert first.returncode == 0, first.stdout + first.stderr

    runtime = installed_runtime(home)
    skills_root = installed_skills(home)

    # Corrupt the installed copies the way an npx skills update would: the
    # skill copy goes back to repo-relative form.
    overwritten = overwrite_skill_copy(skills_root)
    workflow = (overwritten / "WORKFLOW.md").read_text()
    assert "python scripts/runner.py" in workflow  # repo-relative again

    # A marker in the installed runtime that the checkout does not carry:
    # the refresh replaces the runtime tree, so it disappears.
    stale = runtime / "scripts" / "stale_from_old_version.txt"
    stale.write_text("stale\n")

    # Re-run from the checkout (the repo tree has skills/ → refresh mode).
    result = one_command_install(home)
    assert result.returncode == 0, result.stdout + result.stderr

    # Skill copy refreshed + rewritten again.
    workflow = (skills_root / "ai-crawlers" / "WORKFLOW.md").read_text()
    assert "python scripts/runner.py" not in workflow
    assert "<!-- npx skills update -->" not in workflow  # stale marker gone
    # Runtime refreshed from the checkout: the stale marker is gone.
    assert not stale.exists(), "checkout refresh did not replace the runtime tree"
    assert (runtime / "scripts" / "runner.py").is_file()


# --- foreign-skill safety ------------------------------------------------------


def test_one_command_never_touches_foreign_skills(tmp_path):
    home = scratch_home(tmp_path)
    skills_root = installed_skills(home)
    skills_root.mkdir(parents=True)
    foreign = make_foreign_skill(skills_root)

    result = one_command_install(home)
    assert result.returncode == 0, result.stdout + result.stderr

    assert (foreign / "SKILL.md").read_text() == (
        "---\nname: foreign\n---\nforeign body\n"
    ), "foreign skill was modified"
    # Our skills were installed next to it.
    assert (skills_root / "ai-crawlers" / "SKILL.md").is_file()


def test_one_command_never_clobbers_non_directory_destinations(tmp_path):
    """A skill name whose destination is a file (or symlink) — not a plain
    directory inside the skills root — is reported and left untouched, never
    overwritten."""
    home = scratch_home(tmp_path)
    skills_root = installed_skills(home)
    skills_root.mkdir(parents=True)
    # A foreign file squatting on one of our skill names.
    squatter = skills_root / "ai-crawlers"
    squatter.write_text("not a directory\n")

    result = one_command_install(home)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "left untouched" in result.stdout
    assert squatter.read_text() == "not a directory\n"
    # The other skills installed normally.
    assert (skills_root / "backlinks" / "SKILL.md").is_file()


def test_one_command_uninstall_removes_everything_it_created(tmp_path):
    home = scratch_home(tmp_path)
    result = one_command_install(home)
    assert result.returncode == 0, result.stdout + result.stderr

    skills_root = installed_skills(home)
    foreign = make_foreign_skill(skills_root)

    # The uninstaller is manifest-tracked: it removes the venv, the runtime,
    # AND the skill copies the one-command install wrote (all recorded in
    # the manifest) — but never the foreign skill (never listed).
    uninstall_result = run(UNINSTALL, "--dest", str(home / ".geo-seo-skills"))
    assert uninstall_result.returncode == 0, uninstall_result.stdout + uninstall_result.stderr

    assert not (home / ".geo-seo-skills" / "venv").exists()
    assert not installed_runtime(home).exists()
    assert (foreign / "SKILL.md").exists(), "foreign skill was removed"
    assert not (skills_root / "ai-crawlers").exists(), (
        "installer-written skill copies were not removed (they are "
        "manifest-tracked — the uninstaller owns them)"
    )
    # The skills root itself survives when a foreign skill keeps it alive.
    assert skills_root.exists()


# --- npx-route compatibility ---------------------------------------------------


def test_npx_route_then_skills_root_rewrite(tmp_path):
    """The skills.sh alternative route stays supported: npx-style copies
    (repo-relative form) + --skills-root rewriting on top."""
    home = scratch_home(tmp_path)
    skills_root = installed_skills(home)
    skills_root.mkdir(parents=True)
    make_foreign_skill(skills_root)

    # Simulate `npx skills add NetAuraTech/geo-seo-skills -a opencode`:
    # unrewritten copies of our skills, plus a foreign one.
    for name in ("ai-crawlers", "geo-optimizer"):
        shutil.copytree(REPO_ROOT / "skills" / name, skills_root / name)

    result = run(
        INSTALL,
        "--skills-root", str(skills_root),
        "--runtime-root", str(installed_runtime(home)),
    )
    assert result.returncode == 0, result.stdout + result.stderr

    workflow = (skills_root / "ai-crawlers" / "WORKFLOW.md").read_text()
    assert "python scripts/runner.py" not in workflow
    assert str(installed_runtime(home) / "scripts" / "runner.py") in workflow
    assert (skills_root / "someone-elses-skill" / "SKILL.md").exists()


def test_npx_update_overwrite_then_rerewrite_via_checkout(tmp_path):
    """An `npx skills update`-style overwrite (repo-relative paths restored)
    is fixed by re-running the installer from the checkout — the documented
    post-update refresh (the skills-root rewrite mode is the alternative)."""
    home = scratch_home(tmp_path)
    first = one_command_install(home)
    assert first.returncode == 0, first.stdout + first.stderr

    skills_root = installed_skills(home)
    runtime = installed_runtime(home)

    # npx skills update restores the repo-relative form.
    overwritten = overwrite_skill_copy(skills_root)
    assert "python scripts/runner.py" in (overwritten / "WORKFLOW.md").read_text()

    # Re-run from the checkout: the skill copies are refreshed from the
    # repo and rewritten again.
    result = one_command_install(home)
    assert result.returncode == 0, result.stdout + result.stderr

    workflow = (skills_root / "ai-crawlers" / "WORKFLOW.md").read_text()
    assert "python scripts/runner.py" not in workflow
    assert str(runtime / "scripts" / "runner.py") in workflow
    assert "<!-- npx skills update -->" not in workflow


def test_npx_update_overwrite_then_skills_root_rewrite(tmp_path):
    """The documented skills.sh-route refresh: after an npx-style overwrite,
    `install.py --skills-root` re-rewrites the installed copies in place."""
    home = scratch_home(tmp_path)
    first = one_command_install(home)
    assert first.returncode == 0, first.stdout + first.stderr

    skills_root = installed_skills(home)
    runtime = installed_runtime(home)

    # npx skills update restores the repo-relative form.
    overwritten = overwrite_skill_copy(skills_root)
    assert "python scripts/runner.py" in (overwritten / "WORKFLOW.md").read_text()

    # The skills-root rewrite mode (from the checkout) re-rewrites in place.
    # (It rewrites paths only — the marker stays, exactly as the documented
    # post-npx refresh behaves.)
    result = run(
        INSTALL,
        "--skills-root", str(skills_root),
        "--runtime-root", str(runtime),
    )
    assert result.returncode == 0, result.stdout + result.stderr

    workflow = (skills_root / "ai-crawlers" / "WORKFLOW.md").read_text()
    assert "python scripts/runner.py" not in workflow
    assert str(runtime / "scripts" / "runner.py") in workflow
    assert "<!-- npx skills update -->" in workflow  # rewrite-only mode keeps the file


# --- legacy flags keep working --------------------------------------------------


def test_npx_update_overwrite_then_skills_root_rewrite_from_installed_installer(tmp_path):
    """The installed installer's --skills-root mode works too: it discovers
    the skill names from the installed copies (no skills/ tree in the
    runtime) and re-rewrites them in place — the one-line post-npx refresh
    from the installed runtime."""
    home = scratch_home(tmp_path)
    first = one_command_install(home)
    assert first.returncode == 0, first.stdout + first.stderr

    skills_root = installed_skills(home)
    runtime = installed_runtime(home)

    # npx skills update restores the repo-relative form.
    overwritten = overwrite_skill_copy(skills_root)
    assert "python scripts/runner.py" in (overwritten / "WORKFLOW.md").read_text()

    # The installed installer re-rewrites the installed copies in place.
    result = subprocess.run(
        [
            sys.executable, str(runtime / "scripts" / "install.py"),
            "--skills-root", str(skills_root),
            "--runtime-root", str(runtime),
        ],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        env={"HOME": str(home), "PATH": "/usr/bin:/bin"},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "discovered and rewrote the installed skill copies" in result.stdout

    workflow = (skills_root / "ai-crawlers" / "WORKFLOW.md").read_text()
    assert "python scripts/runner.py" not in workflow
    assert str(runtime / "scripts" / "runner.py") in workflow


def test_self_update_keeps_venv_manifest_tracked(tmp_path):
    """Regression: after a self-update the rebuilt manifest must still record
    the kept venv — otherwise the uninstaller orphans it (the venv is kept,
    not re-created, so a from-scratch manifest would lose it)."""
    home = scratch_home(tmp_path)
    first = one_command_install(home)
    assert first.returncode == 0, first.stdout + first.stderr

    runtime = installed_runtime(home)
    result = subprocess.run(
        [sys.executable, str(runtime / "scripts" / "install.py")],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        env={"HOME": str(home), "PATH": "/usr/bin:/bin"},
    )
    assert result.returncode == 0, result.stdout + result.stderr

    manifest = read_manifest(home)
    listed = {Path(p) for p in manifest["created"]}
    venv_dir = home / ".geo-seo-skills" / "venv"
    assert venv_dir in listed, "self-update lost the venv from the manifest"

    # And the uninstaller then removes it cleanly.
    uninstall_result = run(UNINSTALL, "--dest", str(home / ".geo-seo-skills"))
    assert uninstall_result.returncode == 0, uninstall_result.stdout
    assert not venv_dir.exists(), "venv survived the uninstall"
    assert not (home / ".geo-seo-skills").exists(), "residuals left behind"


def test_legacy_flags_still_work(tmp_path):
    """--dest/--harness/--harness-root and the skills-root modes are
    unchanged (backward compatibility)."""
    home = scratch_home(tmp_path)
    dest = home / "geo-seo-skills"
    runtime = installed_runtime(home)

    result = run(
        INSTALL,
        "--dest", str(dest),
        "--harness",
        "--harness-root", str(runtime),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert (dest / "venv" / "bin" / "python").exists()
    assert (runtime / "scripts" / "runner.py").is_file()

    # --skills-root rewrite mode on top.
    skills_root = installed_skills(home)
    skills_root.mkdir(parents=True)
    shutil.copytree(REPO_ROOT / "skills" / "ai-crawlers", skills_root / "ai-crawlers")
    result = run(INSTALL, "--skills-root", str(skills_root))
    assert result.returncode == 0, result.stdout + result.stderr
    workflow = (skills_root / "ai-crawlers" / "WORKFLOW.md").read_text()
    assert "python scripts/runner.py" not in workflow


def test_one_command_refuses_to_install_into_the_checkout(tmp_path):
    """Installing the runtime into the checkout itself is refused (the
    runtime copy would try to copy the repo into itself)."""
    result = run(
        INSTALL,
        "--dest", str(tmp_path / "dest"),
        "--harness-root", str(REPO_ROOT / "harness-runtime-inside-checkout"),
        "--skills-root", str(tmp_path / "skills"),
    )
    assert result.returncode == 1
    assert "refusing to install into the checkout" in result.stdout + result.stderr
    assert not (REPO_ROOT / "harness-runtime-inside-checkout").exists()