# Installation & Usage

## Zero commands (recommended) — the skills install themselves

On a harness with skill discovery (OpenCode, Pi), you never type a clone or
an install command: open any repo, invoke a skill (`/geo-optimizer <url>`),
and the agent handles everything. On first run the runtime is missing, so
the skill's bootstrap reference (the per-skill `_bootstrap.md` copy inside
every skill directory — canonical source `skills/_bootstrap.md`, pointed at
from every `SKILL.md`) tells the agent to:

1. tell you it is "installing runtime…",
2. clone this public repo once into the stable cache dir
   `~/.cache/geo-seo-skills/source` — the only download, command visible in
   the transcript,
3. run `python ~/.cache/geo-seo-skills/source/scripts/install.py` from that
   clone (the one-command install below),
4. say "runtime installed" and continue with your request.

That one command creates the isolated venv at `~/.geo-seo-skills/venv`
**with pip** and installs the skills' runtime dependencies
(`requirements-dev.txt`: the parsing/charset libraries `fetch_page.py`
needs, plus pytest) **into the venv** — the first run works on the first
try (issue #85: the pre-#85 bootstrap left the venv pip-less and dep-less,
and `fetch_page.py` failed with `ModuleNotFoundError`). The system Python
is never modified. When a workflow runs a script that needs those libraries
(`fetch_page.py`, `agent_readiness.py`), the agent runs it through the
installed venv's python — the runner executes scripts with its own
interpreter:

```bash
~/.geo-seo-skills/venv/bin/python ~/.agents/scripts/geo-seo-skills/scripts/runner.py fetch_page.py <url>
```

Every later run takes the fast path: the runtime is present, the skill runs
straight through. Two skills invoked in the same session before the first
install finished are safe — the installer is idempotent (the second run
refreshes in place, keeps the existing venv, and skips the dependency
install when the venv already has the libraries).

**Honest failure:** if the clone or the install fails (no network, no git,
no Python), the agent stops and reports the failure — it never fabricates
results and never half-installs. Install manually (below) when that happens.

The cached clone is re-usable forever: `git pull` in
`~/.cache/geo-seo-skills/source` and a re-run of its installer picks up the
new version (the manifest records the source as `source_dir`).

## One-command install (manual alternative)

The same setup as one command you type. First time, from the repo (the
installer ships with it; this is the only step that needs the checkout):

```bash
git clone https://github.com/NetAuraTech/geo-seo-skills.git && cd geo-seo-skills
python scripts/install.py
```

That single command:

- copies this repo's skill directories into `~/.agents/skills/` (your
  harness discovers them from there — foreign skills already living in that
  directory are never touched or overwritten; each copy carries its own
  `_bootstrap.md` runtime-bootstrap reference), plus the canonical bootstrap
  source `~/.agents/skills/_bootstrap.md` the older `SKILL.md` pointer forms
  reference,
- installs the runtime (scripts/, templates/, extensions/, plugins/) under
  `~/.agents/scripts/geo-seo-skills/`,
- creates the isolated venv at `~/.geo-seo-skills/venv` **with pip** and
  installs `requirements-dev.txt` into it (beautifulsoup4, lxml,
  charset-normalizer — the parsing/charset libraries `fetch_page.py`
  imports — plus pytest). This is the one download of the install and it
  goes into the venv only: the system Python is never modified. Re-runs
  skip it when the venv already has the libraries; `--no-venv-deps` skips
  the package install (a stdlib-only venv — `fetch_page.py` then fails
  until the deps are installed by hand),
- rewrites the repo-relative references in the installed copies so every
  WORKFLOW invocation resolves from any working directory,
- writes `~/.geo-seo-skills/manifest.json` listing everything it created
  (including `source_dir` — the checkout the install was built from), so
  `python scripts/uninstall.py` removes exactly those and nothing else.

Then open **any** working repo: invoke a skill (`/geo-optimizer <url>`) and
the agent executes the scripts itself, with the working repo's source
available for fixes.

### The bootstrap cache dir and --source-dir

The agent-driven bootstrap clones into the stable cache dir
`~/.cache/geo-seo-skills/source` and runs the installer from that checkout;
the manifest records it as `source_dir`. A run from any checkout records
that checkout; a self-update re-run from the installed runtime records
`--source-dir DIR` when given, and otherwise carries the previously
recorded source — so the cached clone is always discoverable for the next
refresh:

```bash
# Refresh from the cached bootstrap clone:
git -C ~/.cache/geo-seo-skills/source pull
python ~/.cache/geo-seo-skills/source/scripts/install.py
```

`--source-dir` is record-only: the installer never reads from or writes to
the recorded directory (it installs from its own tree); the record exists so
a later refresh can find the source.

### Updates and self-update

Every later refresh is one command from the **installed** runtime — no
checkout needed:

```bash
~/.agents/scripts/geo-seo-skills/scripts/install.py --update
```

`--update` is the same idempotent full setup (re-running with no flags is
equivalent): it keeps the existing venv, refreshes the runtime and the skill
copies, re-rewrites the installed markdown, and rewrites the manifest.

**The update story, honestly:** the installed copy is a **frozen snapshot**.
The installed installer refreshes the install *from its own tree* — it does
not fetch a newer version. To move to a newer version, run the installer
from a fresh clone (or after `git pull` in a checkout — including the
bootstrap cache dir `~/.cache/geo-seo-skills/source`, whose path the
manifest records as `source_dir`); a checkout run also refreshes the
installed runtime and skill copies *from the checkout*, so "uninstall + one
command from an updated checkout" is always a clean refresh. The other case
is harmless: re-running the installed installer only ever re-creates what is
already installed.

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

The rewrite is idempotent and lives in `scripts/rewrite_paths.py`.

The runner itself resolves scripts relative to its own location
(`Path(__file__).parent`), so once the runtime is installed,
`python ~/.agents/scripts/geo-seo-skills/scripts/runner.py <script>` works
from any cwd with no further configuration. No PATH wrapper is installed —
the installed WORKFLOW copies carry the resolved path.

### The skills.sh route (alternative)

`npx skills add` stays supported as the alternative skill route (the
skills.sh convention). It copies the skill directories — each carries its
own `_bootstrap.md`, so the first-run bootstrap works on this route too
(issue #83); this repo's installer rewrites the installed copies on top of
it:

```bash
npx skills@latest add NetAuraTech/geo-seo-skills -a opencode
python scripts/install.py --skills-root ~/.agents/skills
```

After an `npx skills update` (which re-copies the skill directories and
restores the repo-relative form), re-run the rewrite — from a checkout, or
from the installed runtime (it discovers the installed copies itself):

```bash
python scripts/install.py --skills-root ~/.agents/skills
# or, from the installed runtime:
~/.agents/scripts/geo-seo-skills/scripts/install.py --skills-root ~/.agents/skills
```

Both routes are documented; the one-command install is the recommended
primary path. The installer never writes outside its manifest-tracked roots
except the skill copies in the skills root — and there, copy-missing
behavior only: foreign skills are never modified.

### What the one command creates

| Path | Contents | Tracked by |
| --- | --- | --- |
| `~/.agents/skills/<skill>/` | this repo's skill copies (SKILL.md, _bootstrap.md, WORKFLOW*.md, references/, evals/) | this installer's manifest (copy-missing; foreign skills untouched) |
| `~/.agents/skills/_bootstrap.md` | the canonical runtime bootstrap the SKILL.md pointers reference | this installer's manifest |
| `~/.agents/scripts/geo-seo-skills/{scripts,templates,extensions,plugins}/` + `LICENSE` | the runtime | this installer's manifest |
| `~/.geo-seo-skills/venv/` | the isolated venv — with pip and `requirements-dev.txt` installed into it (the skills' runtime dependencies; they live inside the venv, so the uninstall removes them with it) | this installer's manifest |
| `~/.geo-seo-skills/manifest.json` | the manifest of everything created (incl. `source_dir` — the recorded source checkout) | — |

### Custom locations

```bash
# Everything somewhere else entirely (e.g. a scratch home for testing):
python scripts/install.py --dest /tmp/scratch --harness-root /tmp/scratch/.agents/scripts/geo-seo-skills --skills-root /tmp/scratch/.agents/skills

# Skills root elsewhere (one-command form):
python scripts/install.py --skills-root /tmp/scratch/.agents/skills
```

### Uninstall

Everything `install.py` created is manifest-tracked:

```bash
python scripts/uninstall.py            # venv + runtime, together
```

The uninstaller removes exactly the manifest-listed paths (the venv, the
runtime, and the skill copies the one-command install wrote); the system
Python, foreign skills, and your files are never touched. Skill copies that
came from the skills.sh route are removed by the documented skills.sh route
— the installer never wrote them, so they are not in its manifest.

## Legacy flag combinations (still supported)

The flags below predate the one-command install and keep working exactly as
before — the no-flags form is additive:

```bash
# venv only (default destination ~/.geo-seo-skills):
python scripts/install.py --with-pip

# venv + runtime, refusing to touch an existing install:
python scripts/install.py --dest /tmp/scratch --harness --harness-root /tmp/scratch/.agents/scripts/geo-seo-skills

# skills.sh-route rewrite/copy on an installed skills root:
python scripts/install.py --skills-root ~/.agents/skills [--copy-missing] [--runtime-root DIR]
```

## Checkout (contributor path)

The source tree remains the dev path — clone it and everything works
unchanged, repo-relative.

No installation required for the runner itself. The runner uses only Python stdlib. Most bundled scripts are stdlib-only too; `scripts/fetch_page.py` (and `agent_readiness.py`, which reuses its fetch machinery) additionally requires the parsing/charset libraries from `requirements-dev.txt` — from a checkout, run them in an environment that has those libraries (the dev venv below), or through the installed venv's python after a one-command install.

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

The one-command install already creates the venv with pip and installs
`requirements-dev.txt` into it — this section is for the manual/legacy
route (or after `--no-venv-deps`), to install the same dependency set by
hand into an isolated virtual environment:

```bash
python scripts/install.py --with-pip
~/.geo-seo-skills/venv/bin/pip install -r requirements-dev.txt
```

This creates:
- `~/.geo-seo-skills/venv/` — isolated Python virtual environment
- `~/.geo-seo-skills/manifest.json` — manifest of everything created, for clean uninstall

**No system Python modification.** The venv is self-contained. The runner itself never requires the venv; only scripts that import the libraries in `requirements-dev.txt` (currently `fetch_page.py` and `agent_readiness.py`: beautifulsoup4, lxml, charset-normalizer) need it — run them through the venv's python:

```bash
~/.geo-seo-skills/venv/bin/python ~/.agents/scripts/geo-seo-skills/scripts/runner.py fetch_page.py https://example.com
```

### Install with pip

To include pip in the venv on the legacy route (the one-command install
always includes it — issue #85):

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

When installed with `--harness` (or the one-command install), the same
command removes the venv **and** the harness runtime under
`~/.agents/scripts/geo-seo-skills/` together (the manifest records both),
plus the skill copies the one-command install wrote (the manifest records
the skills root; only the manifest-listed skill directories are removed, so
foreign skills are never touched). Only manifest-listed files are removed.
The system Python, your files, and any foreign skills under
`~/.agents/skills/` are never touched. Skill copies that came from the
skills.sh route are removed by the documented skills.sh route.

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
one-command install above (`python scripts/install.py` from a checkout):
skills land in `~/.agents/skills/`, the runtime in
`~/.agents/scripts/geo-seo-skills/`, and `/geo-optimizer <url>` works from
any working repo. The skills.sh route (`npx skills add … -a opencode` +
the installer's `--skills-root` rewrite) stays supported as the alternative.
From a checkout, point OpenCode at the repository (or copy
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
