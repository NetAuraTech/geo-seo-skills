"""Tests for the isolated venv installer and manifest-based uninstaller.

Each test installs into a temporary destination directory, so the host's real
home directory and system Python are never touched.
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


def test_install_creates_venv_and_manifest(tmp_path):
    dest = make_install_dest(tmp_path)
    result = run(INSTALL, "--dest", str(dest))
    assert result.returncode == 0, result.stderr

    venv_python = dest / "venv" / "bin" / "python"
    assert venv_python.exists(), "venv python was not created"

    manifest_path = dest / "manifest.json"
    assert manifest_path.exists(), "manifest was not written"
    manifest = json.loads(manifest_path.read_text())
    listed = [Path(p) for p in manifest["created"]]
    assert dest / "venv" in listed, "venv is not listed in the manifest"


def test_installed_venv_is_isolated_from_system_python(tmp_path):
    dest = make_install_dest(tmp_path)
    result = run(INSTALL, "--dest", str(dest))
    assert result.returncode == 0, result.stderr

    venv_python = dest / "venv" / "bin" / "python"
    probe = subprocess.run(
        [str(venv_python), "-c", "import sys; print(sys.prefix); print(sys.base_prefix)"],
        capture_output=True,
        text=True,
    )
    prefix, base_prefix = probe.stdout.split()
    assert Path(prefix).resolve() == (dest / "venv").resolve(), (
        "venv python does not report its own venv as sys.prefix"
    )
    assert base_prefix != prefix or Path(base_prefix) != Path(sys.prefix), (
        "venv reports the system prefix — not isolated"
    )


def test_uninstall_removes_manifest_created_files(tmp_path):
    dest = make_install_dest(tmp_path)
    assert run(INSTALL, "--dest", str(dest)).returncode == 0

    assert (dest / "venv" / "bin" / "python").exists()
    result = run(UNINSTALL, "--dest", str(dest))
    assert result.returncode == 0, result.stderr

    assert not (dest / "venv").exists(), "venv was not removed"
    assert not (dest / "manifest.json").exists(), "manifest was not removed"
    assert not dest.exists() or not any(dest.iterdir()), "residual files remain"


def test_uninstall_without_install_is_clean_noop(tmp_path):
    dest = make_install_dest(tmp_path)
    result = run(UNINSTALL, "--dest", str(dest))
    assert result.returncode == 0, result.stderr


def test_runner_itself_needs_no_install(tmp_path):
    """The runner works with bare system Python: no downloads, no venv required."""
    result = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "runner.py"), "hello.py"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "Hello" in result.stdout