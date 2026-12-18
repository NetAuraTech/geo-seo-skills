#!/usr/bin/env python3
"""rewrite_paths.py — repo-relative → installed-layout path rewriting.

The source tree keeps its repo-relative references (`scripts/runner.py`,
`skills/ai-crawlers/references/crawlers.md`, `templates/report/report.md`).
The harness-side install rewrites those references **in the installed copies
only** — the runtime under `~/.agents/scripts/geo-seo-skills/` and the
skill directories under `~/.agents/skills/` — so every WORKFLOW invocation
resolves from any working directory:

- `scripts/<script>.py`       → `<runtime>/scripts/<script>.py` (absolute)
- `templates/…`,
  `extensions/…`, `plugins/…` → `<runtime>/…` (absolute)
- `](../../<dir>/…)` markdown links (which resolve to the repo root from
  `skills/<name>/` or `templates/<name>/`) → the absolute `<runtime>/…`
  target
- `skills/<name>/…` prose     → `../<name>/…` — sibling skills in the
  harness's skill directory (`~/.agents/skills/<name>/…`). Deliberately
  relative: cross-skill references then do not depend on the runtime's
  location, which keeps them portable across `--harness-root` overrides
  and scratch homes.
- `](../<name>/…)` relative links are already the installed form and are
  left untouched (they also resolve correctly inside a checkout).

Not rewritten, on purpose:

- `scripts/lint_stats.py` — repo CI tooling, not part of the installed
  runtime; its mentions describe the repo, not the install.
- `](templates/…)`-style links inside a skill directory — those point at
  the skill's OWN `templates/` subdir (e.g. schema-markup) and resolve
  correctly in both layouts.
- Link text in square brackets (`[templates/report/report.md](…)`) — the
  link target is rewritten, the visible text is left alone.
- Any path that already looks absolute or repo-installed (protected by the
  sentinel pass below), so the rewrite is idempotent: re-running it over an
  already-rewritten tree changes nothing.

This module doubles as the CLI used after a skills.sh update re-copies
skill directories:

    python scripts/rewrite_paths.py [--runtime DIR] [--skills DIR]
"""

import argparse
import re
import sys
from pathlib import Path

# Repo tooling that is NOT part of the installed runtime: mentions stay
# verbatim (they describe the repo's CI, not the installed layout).
_EXCLUDED_TOOLING = ("lint_stats.py",)

# Sentinel standing in for a path that must not be touched by any later
# rule (an already-absolute path, or protected link text).
_SENTINEL = "\x00KEEP\x00"

# Not preceded by a word character, `-`, `/`, or `[`: prevents matching
# inside already-absolute paths (`geo-seo-skills/scripts/…`,
# `/home/…/templates/…`) and inside markdown link text (`[templates/…](…)`).
_BARE = r"(?<![-\w/\[])"

# Pass 1 — protect spans that must survive verbatim:
#   - markdown link text: `[anything at all](target)` → keep the text
#   - already-absolute paths: `/…`, `~/…`, `scheme://…` (must start at a
#     word boundary so internal slashes in bare relative paths like
#     `scripts/runner.py` are NOT protected). Relative `../` and `./`
#     paths are deliberately NOT protected: the rewrite rules handle
#     `../../` link targets and leave `../<name>/` (already the installed
#     form) untouched.
_PROTECT_LINK_TEXT = re.compile(r"\[[^\[\]]*\](?=\()")
_PROTECT_ABSOLUTE = re.compile(
    r"(?<![\w/.-])"          # not glued into a longer path-ish token
    r"(?:https?://|file://|~/|/(?!/))"
    r"[A-Za-z0-9_./-]+"
)

# Pass 2 — the rewrite rules, in order.
# `](../../<dir>/…)` — repo-rooted link from a skill or template directory.
# Anchored on the opening paren (the `]` may already be a sentinel from the
# link-text protection pass), so only link targets are rewritten.
_LINK_ROOTED_MD = re.compile(
    r"\(\.\./\.\./((?:scripts|templates|extensions|plugins)/[A-Za-z0-9_./#-]+)\)"
)
# `scripts/<script>.py` in prose or inline code.
_LINK_SCRIPTS = re.compile(_BARE + r"scripts/(runner\.py|[a-z0-9_]+\.py)\b")
# Bare `templates/…`, `extensions/…`, `plugins/…` in prose or inline code.
# Never inside `](…)` (handled by _LINK_ROOTED_MD above, or left relative
# for skill-owned subdirs) — the negative lookbehind excludes `(`.
_LINK_TEMPLATES = re.compile(_BARE + r"(?<!\()templates/[A-Za-z0-9_./-]+")
_LINK_EXTENSIONS = re.compile(_BARE + r"(?<!\()extensions/[A-Za-z0-9_./#-]+")
_LINK_PLUGINS = re.compile(_BARE + r"(?<!\()plugins/[A-Za-z0-9_./#-]+")
# `skills/<name>/…` in prose or inline code (cross-skill, repo-root-relative).
_LINK_SKILLS_PROSE = re.compile(_BARE + r"skills/([a-z0-9-]+/[A-Za-z0-9_./-]+)")


def _protect(text):
    """Replace verbatim-keep spans with sentinels. Returns (text, spans)."""
    spans = []
    for pattern in (_PROTECT_LINK_TEXT, _PROTECT_ABSOLUTE):
        for match in pattern.finditer(text):
            spans.append((match.start(), match.end()))
    # Merge overlaps, longest first-wins.
    spans.sort(key=lambda s: (s[0], -(s[1] - s[0])))
    merged = []
    for start, end in spans:
        if merged and start < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))

    out = []
    cursor = 0
    for start, end in merged:
        out.append(text[cursor:start])
        out.append(_SENTINEL)
        cursor = end
    out.append(text[cursor:])
    return "".join(out), merged


def rewrite_markdown_text(text, runtime_root):
    """Return `text` with repo-relative references rewritten for an install
    whose runtime is rooted at `runtime_root`."""
    runtime_root = str(runtime_root)

    protected, spans = _protect(text)

    def rooted(match):
        return f"({runtime_root}/{match.group(1)})"

    def script(match):
        if match.group(1) in _EXCLUDED_TOOLING:
            return match.group(0)
        return f"{runtime_root}/scripts/{match.group(1)}"

    def sibling_skill(match):
        # `skills/ai-crawlers/references/crawlers.md` →
        # `../ai-crawlers/references/crawlers.md` (sibling skill dir).
        return "../" + match.group(1)

    protected = _LINK_ROOTED_MD.sub(rooted, protected)
    protected = _LINK_SCRIPTS.sub(script, protected)
    protected = _LINK_TEMPLATES.sub(lambda m: f"{runtime_root}/{m.group(0)}", protected)
    protected = _LINK_EXTENSIONS.sub(lambda m: f"{runtime_root}/{m.group(0)}", protected)
    protected = _LINK_PLUGINS.sub(lambda m: f"{runtime_root}/{m.group(0)}", protected)
    protected = _LINK_SKILLS_PROSE.sub(sibling_skill, protected)

    # Restore the protected spans positionally.
    pieces = protected.split(_SENTINEL)
    if len(pieces) - 1 != len(spans):
        return protected  # defensive: never corrupt on an unexpected shape
    out = [pieces[0]]
    for (start, end), piece in zip(spans, pieces[1:]):
        out.append(text[start:end])
        out.append(piece)
    return "".join(out)


def rewrite_markdown_tree(root, runtime_root=None):
    """Rewrite every `*.md` file under `root` (recursively). `runtime_root`
    is the installed runtime directory the rewritten paths point into
    (default: `root` itself). Returns the number of files whose content
    changed."""
    if runtime_root is None:
        runtime_root = root
    changed = 0
    for path in sorted(Path(root).rglob("*.md")):
        original = path.read_text(encoding="utf-8")
        rewritten = rewrite_markdown_text(original, runtime_root)
        if rewritten != original:
            path.write_text(rewritten, encoding="utf-8")
            changed += 1
    return changed


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--runtime",
        type=Path,
        default=Path.home() / ".agents" / "scripts" / "geo-seo-skills",
        help="installed runtime directory whose markdown is rewritten",
    )
    parser.add_argument(
        "--skills",
        type=Path,
        default=Path.home() / ".agents" / "skills",
        help="installed skills directory; only directories matching the "
        "repo's own skill names are rewritten (foreign skills untouched)",
    )
    args = parser.parse_args(argv)

    repo_root = Path(__file__).resolve().parent.parent
    our_skills = sorted(
        p.name for p in (repo_root / "skills").iterdir() if p.is_dir()
    )

    changed = 0
    if args.runtime.is_dir():
        changed += rewrite_markdown_tree(args.runtime)
    for name in our_skills:
        skill_dir = args.skills / name
        if skill_dir.is_dir():
            changed += rewrite_markdown_tree(skill_dir)

    print(f"rewrite_paths: rewrote {changed} markdown file(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())