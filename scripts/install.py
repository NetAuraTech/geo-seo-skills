#!/usr/bin/env python3
"""One-command harness-side install: venv + deps + runtime + skill copies + rewriting.

Usage:
    python scripts/install.py                    # full setup, everything default
    python scripts/install.py --update           # same, refreshed (self-update)
    python scripts/install.py --no-venv-deps     # skip installing requirements-dev.txt
    python scripts/install.py --dest DIR [--with-pip] [--harness] [--harness-root DIR]
    python scripts/install.py --skills-root DIR [--copy-missing] [--runtime-root DIR]
    python scripts/install.py --source-dir DIR   # record the cached source checkout

Default (no flags, or --update) — the whole harness-side setup of issue #79,
idempotent and re-runnable:

- isolated venv at ~/.geo-seo-skills/venv/ created WITH pip (issue #85: the
  first run must work on the first try), with requirements-dev.txt installed
  into it (beautifulsoup4, lxml, charset-normalizer — the parsing/charset
  libraries fetch_page.py imports — plus pytest for the test suite). This is
  the one download of the install and it goes into the venv only: the system
  Python is never modified. --no-venv-deps skips the package install (a
  stdlib-only venv; fetch_page.py then fails until the deps are installed by
  hand); an existing venv that already has the deps is left untouched (no
  re-download on a re-run), and an existing pip-less venv is reported with
  the honest fix instead of being silently left broken.
- runtime copy (scripts/, templates/, extensions/, plugins/) at
  ~/.agents/scripts/geo-seo-skills/,
- this repo's skill directories copied into ~/.agents/skills/ (copy-missing
  behavior: foreign skills are never touched or overwritten),
- repo-relative path rewriting of the installed copies (see
  scripts/rewrite_paths.py); the source tree keeps its repo-relative form.

Self-update: the installed runtime's own installer
(~/.agents/scripts/geo-seo-skills/scripts/install.py) can re-run the full
setup on itself by absolute path — no checkout needed. The installed copy is
a FROZEN SNAPSHOT: it copies from its own tree, so --update refreshes the
install state (venv presence, skill copies, path rewriting, manifest) but
does not change which code version is installed. To move to a newer version,
run the installer from a fresh clone (or after `git pull` in a checkout);
when the installer runs from a checkout that contains skills/, it also
refreshes the installed runtime and skill copies FROM the checkout, so an
uninstall + one command from an updated checkout is always a clean refresh.

Idempotency: re-running is always safe. The venv is kept when present (its
dependencies are re-checked, never re-downloaded when already installed; a
pre-#85 pip-less venv is repaired in place with stdlib ensurepip when
possible, and honestly reported when it is not); the runtime copy is removed
and recopied from the running installer's tree (the recorded source; refresh
semantics — run from a fresh clone to pick up a new version); skill
directories are refreshed the same way; foreign directories are never
modified; the manifest is rewritten from scratch. Uninstall stays
manifest-tracked: one `python scripts/uninstall.py` removes exactly what
this script created (the venv with its dependencies included — they live
inside the venv directory).

Backward compatibility: every earlier flag still works as before —
--dest, --with-pip, --harness, --harness-root, --skills-root, --copy-missing,
--runtime-root — the no-flags form is additive. --with-pip is now the legacy
venv-route flag only: the one-command install always creates the venv with
pip (issue #85). The --skills-root mode is
the skills.sh alternative route: after
`npx skills add NetAuraTech/geo-seo-skills -a opencode` (or a skills.sh
update, which restores the repo-relative form), run this installer with
--skills-root to rewrite the installed copies in place.

Agent-driven bootstrap (issue #81, npx-route fix #83, deps fix #85): every
skill directory carries its own `_bootstrap.md` copy (canonical source
`skills/_bootstrap.md`, referenced from every SKILL.md via a same-dir
pointer), so the bootstrap travels with the skill directory on every route —
including `npx skills add`, which copies skill directories but not loose
files. On first
run the agent clones this repo into the stable cache dir
`~/.cache/geo-seo-skills/source` and runs that checkout's installer once
(plain `python <checkout>/scripts/install.py` — the clone-and-run pair IS
the one command; the checkout runs from its own tree, so no --source-dir is
needed). That one command creates the venv with pip AND installs
requirements-dev.txt into it, so `fetch_page.py` works on the first run
(issue #85: the pre-#85 bootstrap left the venv pip-less and dep-less). The
install then records the checkout in the manifest's `source_dir`, so a later
refresh (or a `git pull` in the cached clone followed by a re-run) finds the
same source and the #79 frozen-snapshot story stays coherent: the cached
clone is re-runnable forever, and `--source-dir DIR` records an explicit
source on a self-update re-run from the installed runtime.

The only downloads beyond what Python's stdlib venv does locally are the
requirements-dev.txt packages (PyPI, into the venv only — --no-venv-deps
opts out); the system Python is never modified.
"""

import argparse
import json
import shutil
import subprocess
import sys
import venv
from datetime import datetime, timezone
from pathlib import Path

# Allow importing the sibling rewrite module when run as a script — including
# when this file runs from the installed runtime, where the sibling copy sits
# next to it.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rewrite_paths import rewrite_markdown_text, rewrite_markdown_tree  # noqa: E402

DEFAULT_DEST = Path.home() / ".geo-seo-skills"
DEFAULT_HARNESS_ROOT = Path.home() / ".agents" / "scripts" / "geo-seo-skills"
DEFAULT_SKILLS_ROOT = Path.home() / ".agents" / "skills"
# The stable cache location for the agent-driven bootstrap clone (issue #81):
# `git clone <repo> ~/.cache/geo-seo-skills/source` then run the installer
# from that checkout with --source-dir pointing at it. The installer records
# it in the manifest so later refreshes can find the cached source.
DEFAULT_SOURCE_DIR = Path.home() / ".cache" / "geo-seo-skills" / "source"
VENV_DIRNAME = "venv"
MANIFEST_NAME = "manifest.json"

# Repository directories the installed runtime needs (the skills' WORKFLOW
# files reference all of them). tests/ and docs/ are deliberately excluded:
# the installed runtime is not the repo.
RUNTIME_DIRS = ("scripts", "templates", "extensions", "plugins")
# Files copied verbatim into the runtime root.
RUNTIME_FILES = ("LICENSE",)
# Shared reference files copied into the skills root (issue #81, kept for
# issue #83): the runtime bootstrap the SKILL.md pointers reference. Each
# skill directory ALSO carries an identical per-skill copy
# (skills/<name>/_bootstrap.md) that travels with the directory on every
# install route — the npx skills installer copies skill directories but not
# loose files. Copied next to the skill directories here too, so the older
# ../_bootstrap.md pointer form stays resolvable; foreign files at the same
# name are never touched.
SHARED_SKILL_FILES = ("_bootstrap.md",)
# Markers that identify a git checkout: the runtime copy carries neither.
_GIT_MARKER = ".git"
_SKILLS_MARKER = "skills"


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _repo_skill_names(repo_root):
    skills_dir = repo_root / "skills"
    if not skills_dir.is_dir():
        return []
    return sorted(p.name for p in skills_dir.iterdir() if p.is_dir())


def _in_tree(path, tree):
    """True when `path` is `tree` itself or lives inside it."""
    tree = tree.resolve()
    return path == tree or tree in path.parents


def _read_manifest(dest):
    """Read the install manifest at `dest` (or None)."""
    manifest_path = dest / MANIFEST_NAME
    if not manifest_path.exists():
        return None
    try:
        return json.loads(manifest_path.read_text())
    except (json.JSONDecodeError, OSError):
        return None


def _manifest_skill_names(manifest, skills_root):
    """The repo's skill names as recorded in a previous full-install manifest:
    the installed skills-root entries whose directory names match the
    manifest's own skills_root. Used by the self-update path (the installed
    runtime tree has no skills/ of its own to discover names from)."""
    if not manifest:
        return []
    recorded_root = manifest.get("skills_root")
    if not recorded_root:
        return []
    recorded_root = Path(recorded_root).resolve()
    listed = {
        Path(entry).resolve()
        for entry in manifest.get("created", [])
    }
    names = []
    for path in sorted(listed):
        # The entry must be a direct child of the recorded skills root. Its
        # existence is not required: the self-update refreshes the copies
        # from the source tree anyway (a missing copy is simply re-created).
        if path.parent == recorded_root:
            names.append(path.name)
    return names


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


def _refresh_runtime(repo_root, harness_root, created):
    """Refresh the installed runtime from `repo_root` (self-update mode).

    Replaces each runtime directory (and the LICENSE file) with a fresh copy
    from the running installer's tree, then rewrites the installed markdown.
    Safety: only directories whose names match this runtime's own (or the
    LICENSE file) are ever replaced, and the old copy must live inside the
    harness root — a foreign tree at the destination is never destroyed.
    Each replacement is staged in a temporary directory next to the
    destination and swapped in atomically, so a failed copy never leaves a
    half-deleted runtime behind (the running installer may itself live
    inside the tree being refreshed). Returns a list of human-readable notes.
    """
    notes = []
    # Copy the runtime files first: the directory swap below may move the
    # running installer's own tree (self-update), and every source read must
    # happen while the source tree is still in place.
    runtime_files = []
    for filename in RUNTIME_FILES:
        src = repo_root / filename
        if src.is_file():
            runtime_files.append((src, harness_root / filename))

    for dirname in RUNTIME_DIRS:
        src = repo_root / dirname
        if not src.is_dir():
            continue
        dst = harness_root / dirname
        if dst.exists():
            if not dst.is_dir() or dst.is_symlink() or not _in_tree(dst, harness_root):
                notes.append(f"{dst} is not a plain directory inside the runtime root; left untouched")
                continue
            # Stage the fresh copy next to the destination, then swap: the
            # old tree is only removed once the new one is complete.
            stage = dst.parent / f".{dirname}.refresh-tmp"
            if stage.exists():
                shutil.rmtree(stage)
            try:
                shutil.copytree(src, stage)
                shutil.rmtree(dst)
                stage.rename(dst)
            except OSError as exc:
                if stage.exists():
                    shutil.rmtree(stage, ignore_errors=True)
                notes.append(f"could not refresh {dirname}/: {exc}; left as is")
                continue
            notes.append(f"refreshed {dirname}/")
        else:
            shutil.copytree(src, dst)
            notes.append(f"installed {dirname}/")

    for src, dst in runtime_files:
        # Self-update: the source tree IS the installed tree, so src == dst —
        # the file is already in place; unlinking it would destroy the source.
        if src.resolve() == dst.resolve():
            continue
        if dst.is_file() and not dst.is_symlink():
            dst.unlink()
        shutil.copy2(src, dst)

    # The refresh replaced files from the source tree: rewrite the installed
    # markdown so every reference resolves from the installed layout again.
    rewritten = sum(
        rewrite_markdown_tree(harness_root / d, runtime_root=harness_root)
        for d in RUNTIME_DIRS
        if (harness_root / d).is_dir()
    )
    if rewritten:
        notes.append(f"rewrote repo-relative paths in {rewritten} markdown file(s)")

    # Record every runtime path in `created` so the manifest (and therefore
    # the uninstaller) tracks the full refreshed tree.
    listed = {Path(p) for p in created}
    for dirname in RUNTIME_DIRS:
        dst = harness_root / dirname
        if dst.is_dir() and dst not in listed:
            created.append(str(dst))
            listed.add(dst)
    for filename in RUNTIME_FILES:
        dst = harness_root / filename
        if dst.is_file() and dst not in listed:
            created.append(str(dst))
            listed.add(dst)
    return notes


def _installed_skill_names(skills_root):
    """Skill names discovered from an installed skills root: directories
    carrying a SKILL.md. Used when the running installer has no skills/ tree
    of its own (the installed runtime) — the rewrite step then works on the
    installed copies themselves."""
    if not skills_root.is_dir():
        return []
    return sorted(
        p.name for p in skills_root.iterdir()
        if p.is_dir() and (p / "SKILL.md").is_file()
    )


def _install_skills(repo_root, skills_root, copy_missing, runtime_root=None):
    """Rewrite (and optionally copy/refresh) this repo's skill directories
    inside an installed skills root. Foreign directories are never touched.

    `runtime_root` is the installed runtime directory the rewritten script
    and template references point into (default: derived from the skills
    root as its sibling `../scripts/geo-seo-skills/`).

    When the running installer has no skills/ tree (the installed runtime),
    the skill names are discovered from the installed copies themselves and
    the rewrite runs on them in place — the post-`npx skills update` refresh
    works from the installed installer too.

    Returns (handled_count, notes).
    """
    notes = []
    our_skills = _repo_skill_names(repo_root)
    if not our_skills:
        # Running from the installed runtime (no skills/ tree): discover the
        # names from the installed copies and rewrite those.
        our_skills = _installed_skill_names(skills_root)
        if not our_skills:
            notes.append("no skills/ directory in the repo; nothing to do")
            return 0, notes
        notes.append(
            "no skills/ tree in the source; discovered and rewrote the "
            "installed skill copies in place"
        )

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


def _install_skills_full(repo_root, skills_root, runtime_root, skill_names=None,
                         created=None):
    """Full-setup skills side: copy (or refresh) this repo's skill
    directories into an installed skills root, then rewrite them.

    `skill_names` overrides the discovered names (the self-update path has
    no skills/ tree to discover from — it takes the names recorded in the
    previous manifest). `created` is the manifest's created list; every
    installed skill directory is recorded in it so the uninstaller can track
    the copies and the self-update can discover the names. Foreign
    directories are never touched: only the repo's own skill names are
    copied, and a name already living in the root is refreshed from the repo
    only when the existing copy is a plain directory inside the skills root
    — anything else (a foreign directory sharing a name, a symlink) is left
    alone and reported. Returns (handled_count, notes).
    """
    notes = []
    if skill_names is None:
        skill_names = _repo_skill_names(repo_root)
    if not skill_names:
        notes.append("no skill names to install (no skills/ directory and no "
                     "recorded manifest); nothing to do")
        return 0, notes

    runtime_root = str(runtime_root)
    handled = 0
    recorded = []
    for name in skill_names:
        src = repo_root / "skills" / name
        dst = skills_root / name
        if not src.is_dir():
            # The source tree has no copy of this skill (self-update from a
            # runtime whose tree lacks skills/): keep the recorded name so
            # the manifest does not lose it, and leave any installed copy
            # untouched.
            if dst.is_dir() and not dst.is_symlink() and _in_tree(dst, skills_root):
                if created is not None and str(dst) not in created:
                    created.append(str(dst))
                recorded.append(name)
                notes.append(f"skill {name}/ kept as is (not present in the source tree)")
            else:
                notes.append(f"skill {name}/ not present in the source tree; skipped")
            continue
        if dst.exists():
            if not dst.is_dir() or dst.is_symlink() or not _in_tree(dst, skills_root):
                notes.append(
                    f"{dst} is not a plain directory inside the skills root; left untouched"
                )
                continue
            # Our own skill from an earlier install (or a skills.sh copy):
            # refresh it from the running installer's tree.
            shutil.rmtree(dst)
        skills_root.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, dst)
        rewrite_markdown_tree(dst, runtime_root=runtime_root)
        if created is not None and str(dst) not in created:
            created.append(str(dst))
        handled += 1
        recorded.append(name)
        notes.append(f"installed skill {name}/")

    # Shared reference file (the runtime bootstrap, issue #81): the canonical
    # source is skills/_bootstrap.md — every skill directory also carries an
    # identical per-skill copy (skills/<name>/_bootstrap.md, generated by
    # scripts/generate_skill_bootstraps.py) so the same-dir SKILL.md pointer
    # travels with the skill directory on every route (issue #83: the npx
    # installer copies skill directories but not loose files). The root copy
    # is still installed next to the skill directories here: it keeps the
    # older ../_bootstrap.md pointer form resolvable after an in-place
    # rewrite refresh, and it remains the generator's source. The filename is
    # reserved by this installer (like the skill directory names): an existing
    # plain file is refreshed from the repo; a symlink or non-plain
    # destination is reported and left untouched — the installer never writes
    # through a symlink.
    skills_root.mkdir(parents=True, exist_ok=True)
    for filename in SHARED_SKILL_FILES:
        src = repo_root / "skills" / filename
        dst = skills_root / filename
        if not src.is_file():
            continue
        if dst.exists():
            if dst.is_symlink() or not dst.is_file() or not _in_tree(dst, skills_root):
                notes.append(f"{dst} is not a plain file inside the skills root; left untouched")
                continue
            # Our own shared file from an earlier install: refresh it.
        source_text = src.read_text(encoding="utf-8")
        rewritten = rewrite_markdown_text(source_text, runtime_root)
        if dst.is_file() and not dst.is_symlink() and \
                dst.read_text(encoding="utf-8") == rewritten:
            continue  # already in place, unchanged (idempotent re-run)
        dst.write_text(rewritten, encoding="utf-8")
        if created is not None and str(dst) not in created:
            created.append(str(dst))
        notes.append(f"installed shared reference {filename}")
    return handled, notes


def _venv_has_pip(venv_dir):
    """True when the venv has a usable pip. ensurepip bootstraps pip3/pip3.x
    first and the `pip` symlink only when the venv was created with
    with_pip=True, so all forms count."""
    bin_dir = venv_dir / "bin"
    scripts_dir = venv_dir / "Scripts"
    return (
        any((bin_dir / name).exists() for name in ("pip", "pip3"))
        or (scripts_dir / "pip.exe").exists()
        or (scripts_dir / "pip3.exe").exists()
    )


def _create_venv(venv_dir, with_pip):
    """Create the isolated venv with the stdlib venv module (no downloads)."""
    builder = venv.EnvBuilder(with_pip=with_pip, symlinks=True)
    builder.create(venv_dir)
    python_bin = venv_dir / "bin" / "python"
    if not python_bin.exists():
        raise RuntimeError(f"venv python missing at {python_bin}")


def _venv_python(venv_dir):
    """The venv's interpreter path (POSIX layout; Windows is not a target)."""
    return venv_dir / "bin" / "python"


def _ensurepip_venv(venv_dir):
    """Give an existing pip-less venv a pip, using the stdlib ensurepip
    module inside the venv itself (no downloads).

    Repair path for venvs created before issue #85 (the bootstrap left them
    pip-less, so fetch_page.py failed on first run). Returns True when the
    venv has pip afterwards. ensurepip is deliberately NOT used to install
    requirements-dev.txt — that is _install_venv_deps' job.
    """
    python_bin = _venv_python(venv_dir)
    try:
        result = subprocess.run(
            [str(python_bin), "-m", "ensurepip", "--upgrade"],
            capture_output=True,
            text=True,
            timeout=300,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0 and _venv_has_pip(venv_dir)


def _venv_deps_present(venv_dir):
    """True when the venv's interpreter can import the libraries
    fetch_page.py needs (bs4, lxml, charset_normalizer) — the runtime
    dependency set declared in requirements-dev.txt. One subprocess call,
    stdlib-only probe; anything that fails counts as "not present"."""
    python_bin = _venv_python(venv_dir)
    if not python_bin.exists():
        return False
    try:
        result = subprocess.run(
            [str(python_bin), "-c",
             "import bs4, lxml, charset_normalizer"],
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0


def _install_venv_deps(venv_dir, repo_root):
    """Install requirements-dev.txt into the venv with its own pip (issue
    #85). The one download of the install; it goes into the venv only —
    the system Python is never modified.

    Idempotent: when the deps are already importable the pip install is
    skipped entirely (no re-download on a re-run). Returns
    (ok, note): ok=False means the install failed — the caller decides
    whether that is fatal (first run) or a warning (re-run with a working
    venv).
    """
    requirements = repo_root / "requirements-dev.txt"
    if not requirements.is_file():
        return True, "requirements-dev.txt not found in the source tree; skipped"
    if _venv_deps_present(venv_dir):
        return True, "venv dependencies already present; kept"
    if not _venv_has_pip(venv_dir):
        return False, (
            "the venv has no pip — cannot install the dependencies. "
            "Run scripts/uninstall.py and re-run this installer to rebuild "
            "the venv with pip"
        )
    python_bin = _venv_python(venv_dir)
    pip_bin = venv_dir / "bin" / "pip"
    if not pip_bin.exists():
        # ensurepip bootstraps pip3 first; the `pip` symlink may be absent.
        pip_bin = venv_dir / "bin" / "pip3"
    try:
        result = subprocess.run(
            [str(python_bin), str(pip_bin), "install", "-q", "-r", str(requirements)],
            capture_output=True,
            text=True,
            timeout=900,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"could not run pip install ({exc}); dependencies NOT installed"
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip().splitlines()
        tail = detail[-1] if detail else "no output"
        return False, f"pip install failed ({tail}); dependencies NOT installed"
    return True, "installed requirements-dev.txt into the venv (pip + parsing deps)"


def install_full(dest, skills_root, harness_root, with_pip, source_dir=None,
                 venv_deps=True):
    """The whole harness-side setup in one idempotent, manifest-tracked run
    (issue #79): venv + runtime + skill copies + path rewriting.

    Runs from a checkout (repo tree has skills/) or from the installed
    runtime itself (frozen snapshot: installs from its own tree, with the
    skill names recorded in the previous manifest). Re-running is always
    safe: the venv is kept when present, the runtime and skill copies are
    refreshed from the running installer's tree, foreign directories are
    never touched, and the manifest is rewritten from scratch.

    `venv_deps` (issue #85) controls the one-command dependency story: when
    True (the default — the one-command install), the venv is created with
    pip and requirements-dev.txt is installed into it, so fetch_page.py
    works on the first run. When False (--no-venv-deps) the venv is created
    without the package install (stdlib-only venv; the flag is the honest
    escape hatch for offline installs — the deps can be installed by hand
    later).

    `source_dir` (issue #81 bootstrap) records WHERE the source checkout
    lives — the stable cache dir the agent-driven clone lands in (the
    installer's own checkout by default, or the manifest-recorded source on
    a self-update re-run). It is stored in the manifest so a later refresh
    can find the cached source and re-run the installer from it.
    """
    repo_root = Path(__file__).resolve().parent.parent
    from_checkout = (repo_root / _SKILLS_MARKER).is_dir()
    self_update = not from_checkout

    dest = dest.expanduser().resolve()
    skills_root = skills_root.expanduser().resolve()
    harness_root = harness_root.expanduser().resolve()
    venv_dir = dest / VENV_DIRNAME
    manifest_path = dest / MANIFEST_NAME

    # The source directory recorded in the manifest: this run's checkout when
    # running from one; otherwise (self-update from the frozen snapshot) the
    # explicitly given --source-dir, or the source the previous manifest
    # recorded (so a re-run keeps finding the cached bootstrap clone).
    recorded_source = None
    previous_manifest = _read_manifest(dest)
    if from_checkout:
        recorded_source = str(repo_root)
    elif source_dir is not None:
        recorded_source = str(Path(source_dir).expanduser().resolve())
    elif previous_manifest and previous_manifest.get("source_dir"):
        recorded_source = previous_manifest["source_dir"]

    # Refuse to install into a checkout (checkout mode only): the runtime
    # copy would try to copy the repo into itself. In self-update mode the
    # runtime tree IS the running installer's tree — that is the point.
    if from_checkout and (
        _in_tree(harness_root, repo_root) or _in_tree(skills_root, repo_root)
    ):
        print(
            f"error: refusing to install into the checkout {repo_root} — "
            "run from a different working tree or override --harness-root / "
            "--skills-root"
        )
        return 1

    # Self-update (running from the installed runtime): the skill names come
    # from the previous manifest — the runtime tree has no skills/ of its own.
    # Names already recorded are carried over even when the source tree has
    # no copy of them (the refresh simply re-creates what it can), so a
    # re-run never loses the recorded skill set.
    skill_names = None
    if self_update:
        previous = previous_manifest
        skill_names = _manifest_skill_names(previous, skills_root)
        if not skill_names:
            print(
                "error: no previous install manifest found — the installed "
                "installer cannot discover the skill names to refresh. Run "
                "the installer once from a checkout first."
            )
            return 1

    # Paths the previous manifest recorded inside the roots this run owns —
    # carried over so a rebuilt manifest never loses track of what an
    # earlier run created (the venv, in particular: it is kept, not
    # re-created, so without this the uninstaller would orphan it).
    carried = []
    previous = previous_manifest
    if previous:
        for entry in previous.get("created", []):
            path = Path(entry).resolve()
            if _in_tree(path, dest) or _in_tree(path, harness_root) or _in_tree(
                path, skills_root
            ):
                if str(path) not in carried:
                    carried.append(str(path))

    created = [str(manifest_path)]
    notes = []

    # 1. Isolated venv (stdlib venv module; the dependency install below is
    #    the one download, into the venv only). The one-command install
    #    always creates it WITH pip and installs requirements-dev.txt into
    #    it (issue #85: the bootstrap's first run must work on the first
    #    try — a pip-less, dep-less venv made fetch_page.py fail). Kept when
    #    already present; a pre-#85 pip-less venv is repaired in place with
    #    stdlib ensurepip when possible.
    venv_created_this_run = False
    if venv_dir.exists():
        notes.append(f"venv already present at {venv_dir}; kept")
        if str(venv_dir) not in created:
            created.append(str(venv_dir))
        if not _venv_has_pip(venv_dir):
            # A pip-less venv (the legacy --with-pip-less route, or a
            # pre-#85 bootstrap venv): repair it in place with stdlib
            # ensurepip — no downloads, nothing rebuilt, the install state
            # (and the manifest) stays intact.
            if _ensurepip_venv(venv_dir):
                notes.append(
                    "repaired the existing pip-less venv in place "
                    "(ensurepip)"
                )
            else:
                notes.append(
                    "warning: the venv has no pip and could not be repaired "
                    "in place — run scripts/uninstall.py and re-run this "
                    "installer to rebuild it with pip"
                )
    else:
        dest.mkdir(parents=True, exist_ok=True)
        try:
            # The one-command install always creates the venv with pip —
            # even with --no-venv-deps, so the dependencies can be
            # installed by hand later (the flag skips the automatic
            # requirements install, not the venv's own tooling).
            _create_venv(venv_dir, True)
        except Exception as exc:  # venv module errors are varied; report and stop
            print(f"error: could not create the venv at {venv_dir}: {exc}")
            return 1
        created.append(str(venv_dir))
        venv_created_this_run = True
        notes.append(f"created isolated venv at {venv_dir}")
    python_bin = _venv_python(venv_dir)

    # 1b. The skills' runtime dependencies (issue #85): requirements-dev.txt
    #     into the venv with its own pip — beautifulsoup4, lxml,
    #     charset-normalizer (fetch_page.py's parsing/charset libraries) and
    #     pytest. Idempotent: skipped when the deps are already importable,
    #     so a re-run never re-downloads. On a fresh install the failure is
    #     FATAL — an installed-but-broken runtime is the #85 bug itself, and
    #     the honest stop beats a silent half-install; on a re-run (the venv
    #     may already work) it is a warning, never a destructive surprise.
    if venv_deps:
        deps_ok, deps_note = _install_venv_deps(venv_dir, repo_root)
        notes.append(deps_note)
        if not deps_ok:
            if venv_dir.exists() and previous_manifest:
                print(f"warning: {deps_note}")
            else:
                # Honest stop on a fresh install: the venv this run just
                # created is removed again (it was never manifest-tracked —
                # nothing half-installed, nothing orphaned); a pre-existing
                # venv is never touched by the failure path.
                if venv_created_this_run and venv_dir.exists():
                    shutil.rmtree(venv_dir, ignore_errors=True)
                print(f"error: {deps_note}")
                print(
                    "error: the first run must work — the runtime is NOT "
                    "installed (honest stop; nothing half-installed). Check "
                    "the network/PyPI reachability and re-run this installer."
                )
                return 1

    # 2. Runtime copy under the harness root. Refresh semantics in both
    #    modes: the running installer's tree is the source (a checkout
    #    refreshes from the checkout; the installed runtime refreshes from
    #    its own tree — the frozen snapshot). Only this runtime's own
    #    directory names are ever replaced, and only inside the harness
    #    root; a foreign tree at the destination is never destroyed.
    harness_root.mkdir(parents=True, exist_ok=True)
    notes.extend(_refresh_runtime(repo_root, harness_root, created))
    if self_update:
        notes.append(
            "self-update: installed copy is a frozen snapshot — it "
            "refreshes the install from its own tree; for a new version "
            "run this installer from a fresh clone"
        )

    # 3. Skill copies into the skills root (copy-missing behavior: foreign
    #    skills are never touched or overwritten).
    runtime_root_for_skills = harness_root
    handled, skill_notes = _install_skills_full(
        repo_root, skills_root, runtime_root_for_skills, skill_names, created
    )
    notes.extend(skill_notes)
    notes.append(
        f"skills: {handled} of our skill directories in {skills_root} "
        "(foreign skills untouched)"
    )

    # 4. Manifest — rewritten from scratch every run, recording every path
    #    this script created or refreshed, plus the paths an earlier run
    #    recorded inside the roots this run owns (so a rebuilt manifest never
    #    orphans the kept venv or a skill copy this run did not refresh).
    for entry in carried:
        if entry not in created:
            created.append(entry)
    manifest = {
        "version": 1,
        "created_at": _now(),
        "created": created,
        "harness_root": str(harness_root),
        "skills_root": str(skills_root),
    }
    if recorded_source:
        # The stable checkout the install was (re)built from — the bootstrap
        # cache dir (~/.cache/geo-seo-skills/source) or this run's checkout.
        # Recorded so a later refresh finds the cached source (issue #81).
        manifest["source_dir"] = recorded_source
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")

    print(f"Installed isolated venv at {venv_dir}")
    for note in notes:
        print(f"  {note}")
    print(f"Harness runtime installed at {harness_root}")
    print(f"Skills installed at {skills_root}")
    if recorded_source:
        print(f"Source recorded in manifest: {recorded_source}")
    print(f"Manifest written to {manifest_path}")
    print(f"Venv python: {python_bin}")
    if venv_deps:
        print(
            "Skills' runtime dependencies: installed into the venv "
            "(requirements-dev.txt). Run scripts that need them through the "
            f"venv python: {python_bin}"
        )
    print("The system Python was not modified.")
    return 0


def install(dest, with_pip, harness, harness_root=None):
    """Legacy venv-first install path (--dest / --harness flags)."""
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
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        epilog=(
            "With no flags (or --update) this is the one-command install: "
            "venv (with pip) + requirements-dev.txt dependencies + runtime + "
            "skill copies + path rewriting, idempotent and manifest-tracked "
            "(issue #85: the first run works on the first try — the venv "
            "carries the libraries fetch_page.py needs). The installed "
            "runtime's own install.py can re-run it by absolute path "
            "(self-update; frozen snapshot — see the module docstring). "
            "Legacy flag combinations keep working; --no-venv-deps skips "
            "the dependency install (one-command mode only)."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--update",
        action="store_true",
        help=(
            "refresh an existing install (same as running with no flags: "
            "idempotent full setup; the installed runtime can run this "
            "itself by absolute path)"
        ),
    )
    parser.add_argument(
        "--dest",
        type=Path,
        default=DEFAULT_DEST,
        help=f"install destination directory (default: {DEFAULT_DEST})",
    )
    parser.add_argument(
        "--with-pip",
        action="store_true",
        help=(
            "legacy venv-route flag: include pip in the venv. The "
            "one-command install (no flags / --update) always creates the "
            "venv with pip and installs requirements-dev.txt into it "
            "(issue #85) — --with-pip is only meaningful on the legacy "
            "--dest / --harness route"
        ),
    )
    parser.add_argument(
        "--no-venv-deps",
        action="store_true",
        help=(
            "one-command install only: skip installing requirements-dev.txt "
            "into the venv (stdlib-only venv — fetch_page.py will not work "
            "until the deps are installed by hand; the honest escape hatch "
            "for offline installs)"
        ),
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
            "installed skills directory (e.g. ~/.agents/skills). Alone or "
            "with --copy-missing/--runtime-root: the skills.sh route — "
            "rewrite (or copy) this repo's skill directories in place; "
            "foreign skills untouched. With the full-setup flags (--dest / "
            "--harness-root): overrides where the one-command install puts "
            "the skill copies"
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
    parser.add_argument(
        "--source-dir",
        type=Path,
        default=None,
        help=(
            "record a source checkout in the manifest (the stable cache dir "
            f"the agent-driven bootstrap clones into, default convention: "
            f"{DEFAULT_SOURCE_DIR}). The full setup records the checkout it "
            "runs from; on a self-update re-run from the installed runtime "
            "it records --source-dir, falling back to the previously "
            "recorded source. Never read from, never written to — recording "
            "only, so a later refresh can find the cached source"
        ),
    )
    args = parser.parse_args(argv)

    # Mode dispatch — backward compatibility first, the one-command form is
    # additive. The route is computed once and reused by the --no-venv-deps
    # guard below (issue #85): the flag is a one-command-mode-only modifier
    # and is rejected on any legacy route instead of being silently ignored.
    #
    # - --skills-root given and nothing else (± --copy-missing / --runtime-root
    #   / --source-dir) → the legacy skills.sh rewrite route (rewrite or copy
    #   the repo's skill directories in place; foreign skills untouched).
    # - --harness / --with-pip / --copy-missing → the legacy venv-first
    #   route (--copy-missing without --skills-root stays a no-op, as before).
    # - --dest alone (non-default) → the legacy venv-only route.
    # - --harness-root alone (default --dest, no --skills-root) → the legacy
    #   venv-only route (the harness root was ignored without --harness).
    # - Everything else — no flags, --update, or combinations of the
    #   location flags (--dest / --harness-root / --skills-root /
    #   --source-dir) — runs the one-command full setup with the given
    #   overrides.
    skills_route = (
        args.skills_root is not None
        and not args.update
        and args.dest == DEFAULT_DEST
        and args.harness_root is None
        and not args.harness
        and not args.with_pip
        and args.source_dir is None
    )
    legacy_venv = (
        args.harness
        or args.with_pip
        or args.copy_missing
        or (
            not args.update
            and args.source_dir is None
            and (
                (
                    args.dest != DEFAULT_DEST
                    and args.skills_root is None
                    and args.harness_root is None
                )
                or (
                    args.harness_root is not None
                    and args.dest == DEFAULT_DEST
                    and args.skills_root is None
                )
            )
        )
    )
    if args.no_venv_deps and (skills_route or legacy_venv):
        print(
            "error: --no-venv-deps applies to the one-command install only "
            "(no flags / --update, or with location-flag overrides); it is "
            "not part of any legacy route"
        )
        return 2

    if skills_route:
        return install_skills(args.skills_root, args.copy_missing, args.runtime_root)

    if legacy_venv:
        return install(args.dest, args.with_pip, args.harness, args.harness_root)

    # One-command mode (no flags, --update, or location-flag combinations):
    # full setup, defaults overridden by whichever location flags were given.
    skills_root = (
        args.skills_root if args.skills_root is not None else DEFAULT_SKILLS_ROOT
    )
    harness_root = (
        args.harness_root if args.harness_root is not None else DEFAULT_HARNESS_ROOT
    )
    return install_full(
        args.dest, skills_root, harness_root, args.with_pip, args.source_dir,
        venv_deps=not args.no_venv_deps,
    )


if __name__ == "__main__":
    sys.exit(main())