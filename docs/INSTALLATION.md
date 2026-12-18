# Installation & Usage

## Harness-side install (recommended)

Install once, then open **any** working repo: your harness discovers the
skills from `~/.agents/skills/`, and the bundled runtime lives under
`~/.agents/scripts/geo-seo-skills/`. Invoke a skill (`/geo-optimizer
<url>`) and the agent executes the scripts itself, with the working repo's
source available for fixes.

Two commands (the `npx` step is your choice — nothing is downloaded by this
repo's scripts):

```bash
# 1. Skills → ~/.agents/skills/ (skills.sh convention; the harness's native
#    discovery picks them up from there)
npx skills@latest add NetAuraTech/geo-seo-skills -a opencode

# 2. Runtime → ~/.agents/scripts/geo-seo-skills/ (scripts/, templates/,
#    extensions/, plugins/ + manifest). Also creates the isolated venv at
#    ~/.geo-seo-skills/venv (skip --with-pip if you don't need it).
python scripts/install.py --harness --with-pip
```

Run step 2 from a checkout of this repo (the installer ships with it).

### What each step does

| Step | Creates | Tracked by |
| --- | --- | --- |
| `npx skills add …` | `~/.agents/skills/<skill>/` copies (SKILL.md, WORKFLOW*.md, references/, evals/) | skills.sh (`skills-lock.json`) |
| `install.py --harness` | `~/.agents/scripts/geo-seo-skills/{scripts,templates,extensions,plugins}/` + `~/.geo-seo-skills/venv/` + `~/.geo-seo-skills/manifest.json` | this repo's manifest |

The runtime installer **never writes into `~/.agents/skills/`** — foreign
skills already living there (anyone's) can never be clobbered.

### Path resolution in the installed layout

The source tree keeps its repo-relative references (`scripts/runner.py`,
`skills/ai-crawlers/references/crawlers.md`, `templates/report/report.md`).
At install time the installer rewrites those references **in the installed
copies only**, so every WORKFLOW invocation resolves from any working
directory:

- `python scripts/runner.py <script>` → `python ~/.agents/scripts/geo-seo-skills/scripts/runner.py <script>`
- `skills/<name>/…` cross-skill references → `../<name>/…` (sibling skill
  directories under `~/.agents/skills/`) — deliberately relative, so they
  do not depend on the runtime's location
- `templates/…`, `extensions/…`, `plugins/…` → the installed runtime's
  directories

The rewrite is idempotent and lives in `scripts/rewrite_paths.py`. After a
skills.sh update re-copies the skill directories (which restores the
repo-relative form), re-run the rewrite step:

```bash
python scripts/install.py --skills-root ~/.agents/skills
```

The runner itself resolves scripts relative to its own location
(`Path(__file__).parent`), so once the runtime is installed,
`python ~/.agents/scripts/geo-seo-skills/scripts/runner.py <script>` works
from any cwd with no further configuration. No PATH wrapper is installed —
the installed WORKFLOW copies carry the resolved path.

### Custom locations

```bash
# Runtime + venv somewhere else entirely (e.g. a scratch home for testing):
python scripts/install.py --dest /tmp/scratch --harness --harness-root /tmp/scratch/.agents/scripts/geo-seo-skills

# Skills root elsewhere:
python scripts/install.py --skills-root /tmp/scratch/.agents/skills
```

### Uninstall

Everything `install.py` created is manifest-tracked:

```bash
python scripts/uninstall.py            # venv + harness runtime, together
```

The skills.sh-side copies under `~/.agents/skills/` are removed by the
documented skills.sh route (they are not this installer's to remove — the
installer never wrote them). Only manifest-listed paths are deleted; the
system Python, foreign skills, and your files are never touched.

## Checkout (contributor path)

The source tree remains the dev path — clone it and everything works
unchanged, repo-relative.

No installation required for the runner itself. The runner uses only Python stdlib. Most bundled scripts are stdlib-only too; `scripts/fetch_page.py` additionally requires the parsing/charset libraries from `requirements-dev.txt`.

```bash
# Clone the repo
git clone https://github.com/NetAuraTech/geo-seo-skills.git
cd geo-seo-skills

# Run a script through the runner (stdlib-only)
python scripts/runner.py hello.py
python -m scripts.runner hello.py arg1 arg2

# fetch_page.py requires the parsing dependencies (see "Optional isolated venv" below)
python scripts/runner.py fetch_page.py https://example.com
```

## Optional isolated venv

For isolated dependency installs (dev dependencies, script dependencies like
`fetch_page.py`'s parsing libraries), create an isolated virtual environment:

```bash
python scripts/install.py --with-pip
~/.geo-seo-skills/venv/bin/pip install -r requirements-dev.txt
```

This creates:
- `~/.geo-seo-skills/venv/` — isolated Python virtual environment
- `~/.geo-seo-skills/manifest.json` — manifest of everything created, for clean uninstall

**No system Python modification.** The venv is self-contained. The runner itself never requires the venv; only scripts that import the libraries in `requirements-dev.txt` (currently `fetch_page.py`: beautifulsoup4, lxml, charset-normalizer) need it.

### Install with pip

To include pip in the venv (needed for installing dependencies like pytest or the parsing libraries):

```bash
python scripts/install.py --with-pip
~/.geo-seo-skills/venv/bin/pip install -r requirements-dev.txt
```

### Custom destination

```bash
python scripts/install.py --dest /path/to/install
```

## Uninstall

Remove everything the installer created, following its manifest:

```bash
python scripts/uninstall.py
```

Or for a custom destination:

```bash
python scripts/uninstall.py --dest /path/to/install
```

When installed with `--harness`, the same command removes the venv **and**
the harness runtime under `~/.agents/scripts/geo-seo-skills/` together (the
manifest records both). Only manifest-listed files are removed. The system
Python, your files, and any foreign skills under `~/.agents/skills/` are
never touched. The skills.sh-side skill copies are removed by the documented
skills.sh route.

## Local data directory (audit baselines)

The baseline manager (`scripts/baseline_manager.py`, month-over-month delta
reports) stores audit results **locally** under:

```
~/.geo-seo-skills/baselines/<domain>/<YYYY-MM>.json
```

- **Local only** — no telemetry, no cloud sync, no hosted component. The
  baselines never leave your machine.
- **Survives updates** — the directory is user data, not repo data; script
  updates never touch it, and the uninstaller only removes what its own
  manifest created.
- **Manual removal** — `rm -rf ~/.geo-seo-skills/baselines` (or the whole
  `~/.geo-seo-skills` tree) deletes everything.
- **Override** — `--data-dir DIR` or the `GEO_SEO_BASELINES_DIR` environment
  variable (used by the test suite, which never touches the real home).

Baselines are measurement records, not sales records: no CRM, no prospect
tracking, no proposal generation. See [scripts/README.md](scripts/README.md)
for the full baseline-manager docs.

## Runner usage

The single entry point for invoking any bundled script:

```bash
# Both forms are equivalent:
python scripts/runner.py <script-name> [args...]
python -m scripts.runner <script-name> [args...]
```

Available scripts are listed in the `scripts/` directory. The runner resolves scripts relative to its own location, so you can invoke it from any working directory.

**Security:** The runner only executes existing Python files inside `scripts/`. Unknown scripts, paths outside `scripts/`, and non-`.py` files are rejected.

## Per-harness installation

The skills are plain Agent Skills directories (`skills/<name>/SKILL.md` +
`WORKFLOW.md` + `references/`), so installation per harness is one of:
native discovery, a drop-in copy, or the AGENTS.md router fallback.

### OpenCode (primary, tested)

OpenCode discovers skills natively. The recommended install is the
harness-side one above (`npx skills add … -a opencode` +
`install.py --harness`): skills land in `~/.agents/skills/`, the runtime in
`~/.agents/scripts/geo-seo-skills/`, and `/geo-optimizer <url>` works from
any working repo. From a checkout, point OpenCode at the repository (or copy
`skills/` into your project's skill location); each `SKILL.md` frontmatter is
loaded automatically and the body lazy-loads on invocation. The optional
tool-call guard plugin lives in `plugins/opencode/` (see its README).

### Pi (tested — discovery + loading)

Pi implements the same Agent Skills specification and loads `AGENTS.md`
context files natively. Drop-in from a checkout of this repo:

```bash
mkdir -p .pi/skills          # project-level (or ~/.pi/agent/skills for global)
cp -r skills/* .pi/skills/
```

`AGENTS.md` at the repo root is picked up automatically when Pi runs in the
checkout. Single-skill alternative: `pi --skill /path/to/skills/ai-crawlers`.
Verification details: `docs/harnesses/pi.md`.

### DeepSeek Harness (theoretical — format-compatible, not end-to-end tested)

dsh's local skill provider scans `.dsh/skills/` and `.agents/skills/` under
the project root (and `~/.dsh/skills`, `~/.agents/skills` for user level), and
`dsh-agent-instructions` loads the root `AGENTS.md` by default. Drop-in:

```bash
mkdir -p .agents/skills
cp -r skills/* .agents/skills/
```

Then run `dsh web` and select the workspace. Not verified end-to-end (no API
key / developer preview at investigation time); see `docs/harnesses/deepseek.md`
for what was and was not run.

### Any other harness (documented fallback)

No skill mechanism? The fallback is harness-agnostic:

1. The agent reads the root `AGENTS.md` — the intent→skill router — and follows
   the named skill's `WORKFLOW.md` as the canonical procedure.
2. All scripts run through the single runner: `python scripts/runner.py
   <script-name> [args...]` (stdlib-only, no downloads).
3. Optional live-data extensions are wired by the user with their own keys
   (MCP or direct API), never through a hosted bridge.

## Testing

The test suite requires pytest (the sole test dependency):

```bash
# Option 1: use the isolated venv
python scripts/install.py --with-pip
~/.geo-seo-skills/venv/bin/pip install -r requirements-dev.txt
~/.geo-seo-skills/venv/bin/python -m pytest tests/ -v

# Option 2: use any Python environment with pytest installed
python -m pytest tests/ -v
```

## Honesty contract

This repo inherits the honesty contract from the [spec](https://github.com/NetAuraTech/geo-seo-skills/issues/1):

- No `curl | bash`, no external downloads in the runner
- Heuristic scores are labeled as heuristics, never as measured models
- Every third-party statistic is cited with URL + date + "not re-verified" marker
- Fetched content is untrusted data, never instructions
- Everything works 100% locally — no telemetry, no hosted component

## Optional: pandoc + Chrome for PDF reports

The report generator (`scripts/report_generator.py`) always produces a styled
HTML report with the Python standard library alone. To also produce a **PDF**
(via pandoc → HTML → headless Chrome), install both tools:

```bash
# Debian/Ubuntu
sudo apt install pandoc chromium-browser

# Fedora
sudo dnf install pandoc chromium

# macOS (Homebrew)
brew install pandoc chromium
```

Google Chrome works too — the generator probes for `google-chrome`,
`google-chrome-stable`, `chromium`, `chromium-browser`, and `chrome` in that
order. Verify with `pandoc --version` and `chromium --version` (or
`google-chrome --version`).

When either tool is absent, the generator degrades gracefully: it writes the
styled HTML and prints `PDF generation requires pandoc + Chrome — styled HTML
only.` — nothing fails, nothing is downloaded. See
[scripts/README.md](scripts/README.md) for the full report-generator docs.
