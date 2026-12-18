#!/usr/bin/env python3
"""Create an isolated venv and/or install the harness-side runtime.

Usage:
    python scripts/install.py [--dest DIR] [--with-pip] [--harness]
    python scripts/install.py --skills-root DIR [--copy-missing]

Default destination: ~/.geo-seo-skills (venv at <dest>/venv/).
Writes <dest>/manifest.json listing every file or directory this script
creates, so `scripts/uninstall.py` can remove exactly those and nothing else.

--harness additionally installs the runtime (scripts/ + templates/ +
extensions/ + plugins/) under ~/.agents/scripts/geo-seo-skills/ — the target
layout of issue #77 — and records every path in the same manifest, so one
`python scripts/uninstall.py --dest <dest>` removes the venv and the
harness runtime together. `--harness-root DIR` overrides the location
(used by the tests, which install into a scratch directory and never touch
the real home).

--skills-root rewrites (or, with --copy-missing, copies) the repo's skill
directories in an installed skills root — the `~/.agents/skills/` side that
`npx skills add NetAuraTech/geo-seo-skills` populates. Rewriting is
idempotent and only ever touches directories whose names match this repo's
own skills: foreign skills already living in the root are never modified.

Installed markdown (runtime and skills) has its repo-relative references
rewritten to the installed layout (see scripts/rewrite_paths.py); the
source tree keeps its repo-relative form.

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

# Allow importing the sibling rewrite module when run as a script.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rewrite_paths import rewrite_markdown_tree  # noqa: E402

DEFAULT_DEST = Path.home() / ".geo-seo-skills"
DEFAULT_HARNESS_ROOT = Path.home() / ".agents" / "scripts" / "geo-seo-skills"
VENV_DIRNAME = "venv"
MANIFEST_NAME = "manifest.json"

# Repository directories the installed runtime needs (the skills' WORKFLOW
# files reference all of them). tests/ and docs/ are deliberately excluded:
# the installed runtime is not the repo.
RUNTIME_DIRS = ("scripts", "templates", "extensions", "plugins")
# Files copied verbatim into the runtime root.
RUNTIME_FILES = ("LICENSE",)
# Skills are discovered by the harness; skills.sh installs the skill copies
# into ~/.agents/skills/. This installer never copies them there by
# default, so foreign skills already living in that directory can never be
# clobbered.


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _repo_skill_names(repo_root):
    skills_dir = repo_root / "skills"
    if not skills_dir.is_dir():
        return []
    return sorted(p.name for p in skills_dir.iterdir() if p.is_dir())


def _copy_runtime(repo_root, harness_root, created):
    """Copy the runtime directories into harness_root, recording `created`.

    Returns a list of human-readable notes (skips, rewrite counts). Never
    overwrites an existing directory — it reports and skips instead, so a
    foreign tree at the destination is never destroyed.
    """
    notes = []
    for dirname in RUNTIME_DIRS:
        src = repo_root / dirname
        if not src.is_dir():
            notes.append(f"{dirname}/ not present in the repo; skipped")
            continue
        dst = harness_root / dirname
        if dst.exists():
            notes.append(f"{dst} already exists; left untouched (run uninstall first)")
            continue
        shutil.copytree(src, dst)
        created.append(str(dst))
        notes.append(f"installed {dirname}/")

    # Rewrite the repo-relative references inside the installed markdown so
    # every WORKFLOW invocation resolves from the installed layout. All
    # trees are rewritten against the runtime root (the harness install
    # directory), not against each subdirectory. The source tree is never
    # modified.
    rewritten = sum(
        rewrite_markdown_tree(harness_root / d, runtime_root=harness_root)
        for d in RUNTIME_DIRS
        if (harness_root / d).is_dir()
    )
    if rewritten:
        notes.append(f"rewrote repo-relative paths in {rewritten} markdown file(s)")

    for filename in RUNTIME_FILES:
        src = repo_root / filename
        dst = harness_root / filename
        if src.is_file() and not dst.exists():
            shutil.copy2(src, dst)
            created.append(str(dst))

    return notes


def _install_skills(repo_root, skills_root, copy_missing, runtime_root=None):
    """Rewrite (and optionally copy/refresh) this repo's skill directories
    inside an installed skills root. Foreign directories are never touched.

    `runtime_root` is the installed runtime directory the rewritten script
    and template references point into (default: derived from the skills
    root as its sibling `../scripts/geo-seo-skills/`).

    Returns (handled_count, notes).
    """
    notes = []
    our_skills = _repo_skill_names(repo_root)
    if not our_skills:
        notes.append("no skills/ directory in the repo; nothing to do")
        return 0, notes

    if runtime_root is None:
        runtime_root = skills_root.parent / "scripts" / "geo-seo-skills"
    runtime_root = str(runtime_root)

    handled = 0
    for name in our_skills:
        dst = skills_root / name
        if dst.exists():
            if copy_missing:
                # Refresh our own skill directories from the repo (after a
                # skills.sh update, for example).
                shutil.rmtree(dst)
                shutil.copytree(repo_root / "skills" / name, dst)
                rewrite_markdown_tree(dst, runtime_root=runtime_root)
                notes.append(f"refreshed skill {name}/ from the repo")
            else:
                changed = rewrite_markdown_tree(dst, runtime_root=runtime_root)
                if changed:
                    notes.append(
                        f"rewrote paths in skill {name}/ ({changed} file(s))"
                    )
            handled += 1
        elif copy_missing:
            skills_root.mkdir(parents=True, exist_ok=True)
            shutil.copytree(repo_root / "skills" / name, dst)
            rewrite_markdown_tree(dst, runtime_root=runtime_root)
            notes.append(f"installed skill {name}/")
            handled += 1
        else:
            notes.append(
                f"skill {name}/ not present in {skills_root} — install the "
                "skill copies first (npx skills add NetAuraTech/geo-seo-skills)"
            )
    return handled, notes


def install(dest, with_pip, harness, harness_root=None):
    dest = dest.resolve()
    venv_dir = dest / VENV_DIRNAME
    manifest_path = dest / MANIFEST_NAME
    if harness_root is None:
        harness_root = DEFAULT_HARNESS_ROOT
    harness_root = harness_root.resolve()

    if venv_dir.exists():
        print(f"error: {venv_dir} already exists. Run scripts/uninstall.py first.")
        return 1
    if harness and harness_root.exists():
        print(
            f"error: {harness_root} already exists. "
            "Run scripts/uninstall.py first."
        )
        return 1
    dest.mkdir(parents=True, exist_ok=True)

    created = [str(manifest_path)]
    notes = []

    # Create the isolated venv with the stdlib venv module (no downloads).
    builder = venv.EnvBuilder(with_pip=with_pip, symlinks=True)
    builder.create(venv_dir)
    created.append(str(venv_dir))

    python_bin = venv_dir / "bin" / "python"
    if not python_bin.exists():
        print(f"error: venv python missing at {python_bin}")
        return 1

    if harness:
        repo_root = Path(__file__).resolve().parent.parent
        harness_root.mkdir(parents=True, exist_ok=True)
        notes = _copy_runtime(repo_root, harness_root, created)

    manifest = {
        "version": 1,
        "created_at": _now(),
        "created": created,
    }
    if harness:
        manifest["harness_root"] = str(harness_root)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")

    print(f"Installed isolated venv at {venv_dir}")
    for note in notes:
        print(f"  {note}")
    if harness:
        print(f"Harness runtime installed at {harness_root}")
        print(
            f"  runner: python {harness_root / 'scripts' / 'runner.py'} "
            "<script> [args...]"
        )
    print(f"Manifest written to {manifest_path}")
    print(f"Venv python: {python_bin}")
    print("The system Python was not modified.")
    return 0


def install_skills(skills_root, copy_missing, runtime_root=None):
    """Standalone skills-side mode: rewrite (or copy+rewrite) this repo's
    skill directories inside an installed skills root."""
    repo_root = Path(__file__).resolve().parent.parent
    skills_root = skills_root.expanduser()
    if not skills_root.is_dir():
        print(f"error: {skills_root} does not exist — install the skill copies first")
        return 1
    handled, notes = _install_skills(
        repo_root, skills_root, copy_missing, runtime_root
    )
    for note in notes:
        print(f"  {note}")
    print(f"Skills side: {handled} of our skill directories handled in {skills_root}.")
    print("Foreign skill directories were not modified.")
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
    parser.add_argument(
        "--harness",
        action="store_true",
        help=(
            "also install the runtime (scripts/, templates/, extensions/, "
            "plugins/) under ~/.agents/scripts/geo-seo-skills/, "
            "manifest-tracked and uninstallable"
        ),
    )
    parser.add_argument(
        "--harness-root",
        type=Path,
        default=None,
        help=(
            "override the harness runtime location (default: "
            f"{DEFAULT_HARNESS_ROOT}); used by tests to install into a "
            "scratch directory"
        ),
    )
    parser.add_argument(
        "--skills-root",
        type=Path,
        default=None,
        help=(
            "installed skills directory (e.g. ~/.agents/skills): rewrite this "
            "repo's skill directories in place; foreign skills untouched"
        ),
    )
    parser.add_argument(
        "--copy-missing",
        action="store_true",
        help=(
            "with --skills-root: copy/refresh our skill directories from the "
            "repo (default: rewrite existing copies only)"
        ),
    )
    parser.add_argument(
        "--runtime-root",
        type=Path,
        default=None,
        help=(
            "with --skills-root: the installed runtime directory the "
            "rewritten references point into (default: derived from the "
            "skills root as its sibling ../scripts/geo-seo-skills/)"
        ),
    )
    args = parser.parse_args(argv)

    if args.skills_root is not None:
        return install_skills(args.skills_root, args.copy_missing, args.runtime_root)

    return install(args.dest, args.with_pip, args.harness, args.harness_root)


if __name__ == "__main__":
    sys.exit(main())