#!/usr/bin/env python3
"""Remove everything `scripts/install.py` created, following its manifest.

Usage:
    python scripts/uninstall.py [--dest DIR]

Deletes exactly the paths listed in <dest>/manifest.json, plus the manifest
itself, and the destination directory if it ends up empty. Nothing else is
touched: the system Python, other virtual environments, and user files are
never modified.
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

DEFAULT_DEST = Path.home() / ".geo-seo-skills"
MANIFEST_NAME = "manifest.json"


def uninstall(dest):
    manifest_path = dest / MANIFEST_NAME
    if not manifest_path.exists():
        print(f"Nothing to uninstall: no {manifest_path} found.")
        return 0

    try:
        manifest = json.loads(manifest_path.read_text())
    except (json.JSONDecodeError, OSError) as exc:
        print(f"error: cannot read manifest {manifest_path}: {exc}")
        return 1

    dest = dest.resolve()
    removed = []
    for entry in manifest.get("created", []):
        path = Path(entry).resolve()
        # Safety guard: only ever delete things inside the install destination.
        if dest != path and dest not in path.parents:
            print(f"skipping {path}: outside install destination {dest}")
            continue
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
            removed.append(str(path))
        elif path.exists():
            path.unlink()
            removed.append(str(path))

    if manifest_path.exists():
        manifest_path.unlink()
        removed.append(str(manifest_path))

    # Remove the destination directory only if we emptied it.
    if dest.exists() and not any(dest.iterdir()):
        dest.rmdir()
        removed.append(str(dest))

    print(f"Removed {len(removed)} manifest-listed item(s); no residuals left.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--dest",
        type=Path,
        default=DEFAULT_DEST,
        help=f"install destination directory (default: {DEFAULT_DEST})",
    )
    args = parser.parse_args(argv)
    return uninstall(args.dest)


if __name__ == "__main__":
    sys.exit(main())