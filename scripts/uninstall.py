#!/usr/bin/env python3
"""Remove everything `scripts/install.py` created, following its manifest.

Usage:
    python scripts/uninstall.py [--dest DIR]

Deletes exactly the paths listed in <dest>/manifest.json, plus the manifest
itself, and the destination directory if it ends up empty. When the
installer ran with --harness, the manifest also records the harness runtime
root (`harness_root`, e.g. ~/.agents/scripts/geo-seo-skills); the paths
under that root are removed too, along with empty parent directories left
behind. Nothing else is touched: the system Python, other virtual
environments, foreign skills, and user files are never modified.
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

DEFAULT_DEST = Path.home() / ".geo-seo-skills"
MANIFEST_NAME = "manifest.json"


def _remove_empty_parents(path, stop_at):
    """Remove `path` and its parents up to (excluding) `stop_at` when they
    end up empty. Returns the list of removed directory paths."""
    removed = []
    current = path
    while current != stop_at and stop_at in current.parents:
        if not current.exists() or any(current.iterdir()):
            break
        current.rmdir()
        removed.append(str(current))
        current = current.parent
    return removed


def _remove_tracked(path, removed):
    """Remove one manifest-listed path (directory or file)."""
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
        removed.append(str(path))
    elif path.exists():
        path.unlink()
        removed.append(str(path))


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
    # The harness runtime root, when the manifest records one (--harness
    # installs). Paths under it are deletable even though they live outside
    # the venv destination; nothing else outside `dest` ever is.
    harness_root = manifest.get("harness_root")
    harness_root = Path(harness_root).resolve() if harness_root else None

    removed = []
    for entry in manifest.get("created", []):
        path = Path(entry).resolve()
        # Safety guard: only ever delete things inside the install
        # destination, or inside the manifest-recorded harness root.
        inside_dest = dest == path or dest in path.parents
        inside_harness = (
            harness_root is not None
            and (harness_root == path or harness_root in path.parents)
        )
        if not (inside_dest or inside_harness):
            print(f"skipping {path}: outside install destination {dest}")
            continue
        _remove_tracked(path, removed)

    if manifest_path.exists():
        manifest_path.unlink()
        removed.append(str(manifest_path))

    # Remove the destination directory only if we emptied it.
    if dest.exists() and not any(dest.iterdir()):
        dest.rmdir()
        removed.append(str(dest))

    # A --harness install leaves the (now empty) runtime root behind; remove
    # it plus any empty parent directories up to the filesystem root. A
    # non-empty directory at any level (e.g. ~/.agents with the user's own
    # skills, or a foreign tool next to the runtime) stops the chain and is
    # never removed.
    if harness_root is not None and harness_root.exists():
        removed.extend(_remove_empty_parents(harness_root, Path(harness_root.anchor)))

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