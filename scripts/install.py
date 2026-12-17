#!/usr/bin/env python3
"""Create an isolated virtual environment for the geo-seo-skills scripts.

Usage:
    python scripts/install.py [--dest DIR] [--with-pip]

Default destination: ~/.geo-seo-skills (venv at <dest>/venv/).
Writes <dest>/manifest.json listing every file or directory this script
creates, so `scripts/uninstall.py` can remove exactly those and nothing else.

No downloads beyond what Python's stdlib venv does locally; with `--with-pip`
the venv also gets pip for installing the optional dev/test dependencies.
The system Python is never modified.
"""

import argparse
import json
import shutil
import sys
import venv
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DEST = Path.home() / ".geo-seo-skills"
VENV_DIRNAME = "venv"
MANIFEST_NAME = "manifest.json"


def install(dest, with_pip):
    venv_dir = dest / VENV_DIRNAME
    manifest_path = dest / MANIFEST_NAME

    if venv_dir.exists():
        print(f"error: {venv_dir} already exists. Run scripts/uninstall.py first.")
        return 1
    dest.mkdir(parents=True, exist_ok=True)

    # Create the isolated venv with the stdlib venv module (no downloads).
    builder = venv.EnvBuilder(with_pip=with_pip, symlinks=True)
    builder.create(venv_dir)

    manifest = {
        "version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "created": [str(venv_dir), str(manifest_path)],
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")

    python_bin = venv_dir / "bin" / "python"
    if not python_bin.exists():
        print(f"error: venv python missing at {python_bin}")
        return 1

    print(f"Installed isolated venv at {venv_dir}")
    print(f"Manifest written to {manifest_path}")
    print(f"Venv python: {python_bin}")
    print("The system Python was not modified.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--dest",
        type=Path,
        default=DEFAULT_DEST,
        help=f"install destination directory (default: {DEFAULT_DEST})",
    )
    parser.add_argument(
        "--with-pip",
        action="store_true",
        help="include pip in the venv (needed for installing dev dependencies)",
    )
    args = parser.parse_args(argv)
    return install(args.dest, args.with_pip)


if __name__ == "__main__":
    sys.exit(main())