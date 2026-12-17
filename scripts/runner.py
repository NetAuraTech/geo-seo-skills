#!/usr/bin/env python3
"""Single entry point for invoking the bundled Python scripts.

Usage:
    python scripts/runner.py <script-name> [args...]
    python -m scripts.runner <script-name> [args...]

The runner is dependency-free (Python standard library only), never downloads
anything, and only executes scripts that live inside this repository's
`scripts/` directory. See docs/INSTALLATION.md for the full workflow.
"""

import subprocess
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent


def available_scripts():
    """Return the names of the runnable scripts, sorted."""
    return sorted(
        p.name for p in SCRIPTS_DIR.glob("*.py") if p.name != Path(__file__).name
    )


def resolve_script(name):
    """Resolve a script name to a path inside the scripts directory.

    Returns None when the name does not resolve to an existing Python file
    inside SCRIPTS_DIR (unknown script, path traversal, or non-.py file).
    """
    if not name.endswith(".py"):
        return None
    candidate = (SCRIPTS_DIR / name).resolve()
    if candidate.parent != SCRIPTS_DIR and SCRIPTS_DIR not in candidate.parents:
        return None
    if not candidate.is_file():
        return None
    return candidate


def main(argv):
    if not argv:
        sys.stderr.write(
            "usage: runner.py <script-name> [args...]\n"
            f"available scripts: {', '.join(available_scripts()) or '(none)'}\n"
        )
        return 2

    name, script_args = argv[0], argv[1:]
    target = resolve_script(name)
    if target is None:
        sys.stderr.write(
            f"error: cannot run '{name}'. Only existing Python scripts inside "
            f"scripts/ can be invoked. Available: "
            f"{', '.join(available_scripts()) or '(none)'}\n"
        )
        return 2

    completed = subprocess.run([sys.executable, str(target), *script_args])
    return completed.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))