#!/usr/bin/env python3
"""generate_skill_bootstraps.py — sync per-skill bootstrap copies from the root source.

The bootstrap text lives once in ``skills/_bootstrap.md`` (the single source
of truth). Every skill directory carries an identical copy at
``skills/<name>/_bootstrap.md`` so the pointer in each ``SKILL.md`` resolves
**within the same directory** — the npx skills installer copies skill
directories but not loose files, so a root-level shared file never reaches
the installed copies (issue #83). This script regenerates all per-skill
copies from the root source. Run after editing ``skills/_bootstrap.md``::

    python scripts/generate_skill_bootstraps.py [--check]

``--check`` exits 1 when any per-skill copy differs from the root source
(CI gate — use before committing).
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path


def skill_dirs(repo_root: Path) -> list[Path]:
    """Return sorted skill directories (those containing SKILL.md)."""
    skills = repo_root / "skills"
    if not skills.is_dir():
        return []
    return sorted(
        p for p in skills.iterdir()
        if p.is_dir() and (p / "SKILL.md").is_file()
    )


def generate(repo_root: Path, check: bool = False) -> int:
    """Sync per-skill bootstrap copies from ``skills/_bootstrap.md``.

    Returns 0 on success (or --check pass), 1 on mismatch (check mode) or
    when the root source is missing.
    """
    source = repo_root / "skills" / "_bootstrap.md"
    if not source.is_file():
        print(f"error: {source} not found — the root bootstrap source is required",
              file=sys.stderr)
        return 1

    source_text = source.read_text(encoding="utf-8")
    mismatches = 0
    updated = 0

    for skill_dir in skill_dirs(repo_root):
        dst = skill_dir / "_bootstrap.md"
        if check:
            if not dst.is_file():
                print(f"MISSING: {dst.relative_to(repo_root)}", file=sys.stderr)
                mismatches += 1
            elif dst.read_text(encoding="utf-8") != source_text:
                print(f"MISMATCH: {dst.relative_to(repo_root)}", file=sys.stderr)
                mismatches += 1
        else:
            if not dst.is_file() or dst.read_text(encoding="utf-8") != source_text:
                shutil.copy2(source, dst)
                updated += 1

    if check:
        if mismatches:
            print(f"{mismatches} per-skill bootstrap copy(ies) out of sync with "
                  "skills/_bootstrap.md — run scripts/generate_skill_bootstraps.py",
                  file=sys.stderr)
            return 1
        print("All per-skill bootstrap copies are in sync.")
        return 0

    print(f"Updated {updated} per-skill bootstrap copy(ies) from skills/_bootstrap.md.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Sync per-skill bootstrap copies from the root source "
                    "(skills/_bootstrap.md). Use --check in CI to gate drift."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="exit 1 when any per-skill copy differs (CI gate); do not write",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="repository root (default: parent of scripts/)",
    )
    args = parser.parse_args(argv)
    return generate(args.repo_root, check=args.check)


if __name__ == "__main__":
    sys.exit(main())