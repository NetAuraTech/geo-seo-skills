"""Smoke tests for the scripts runner.

The runner is tested as a CLI (the "scripts seam" from the spec): inputs are
script names + arguments, outputs are the invoked script's stdout/exit code.
No internal structure is asserted.
"""

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
RUNNER = REPO_ROOT / "scripts" / "runner.py"


def run_runner(*args, cwd=REPO_ROOT):
    """Invoke the runner as a script and return the CompletedProcess."""
    return subprocess.run(
        [sys.executable, str(RUNNER), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
    )


def test_runner_invokes_hello_script():
    result = run_runner("hello.py")
    assert result.returncode == 0, result.stderr
    assert "Hello" in result.stdout


def test_runner_module_invocation():
    """`python -m scripts.runner <script>` works from the repo root."""
    result = subprocess.run(
        [sys.executable, "-m", "scripts.runner", "hello.py"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "Hello" in result.stdout


def test_runner_passes_arguments_to_script():
    result = run_runner("hello.py", "alpha", "--beta=42")
    assert result.returncode == 0, result.stderr
    assert "alpha" in result.stdout
    assert "--beta=42" in result.stdout


def test_runner_works_from_other_cwd():
    """The runner resolves scripts relative to its own location, not the cwd."""
    result = run_runner("hello.py", cwd=Path.home())
    assert result.returncode == 0, result.stderr
    assert "Hello" in result.stdout


def test_runner_rejects_unknown_script():
    result = run_runner("no_such_script.py")
    assert result.returncode != 0
    assert "no_such_script.py" in (result.stdout + result.stderr)


def test_runner_rejects_paths_outside_scripts_dir():
    result = run_runner("../README.md")
    assert result.returncode != 0
    combined = result.stdout + result.stderr
    assert "outside" in combined.lower() or "only" in combined.lower()