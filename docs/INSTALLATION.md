# Installation & Usage

## Quick start

No installation required for the runner itself. The runner and all bundled scripts use only Python stdlib.

```bash
# Clone the repo
git clone https://github.com/NetAuraTech/geo-seo-skills.git
cd geo-seo-skills

# Run a script through the runner
python scripts/runner.py hello.py
python -m scripts.runner hello.py arg1 arg2
```

## Optional isolated venv

For isolated dependency installs (dev dependencies, future script dependencies), create an isolated virtual environment:

```bash
python scripts/install.py
```

This creates:
- `~/.geo-seo-skills/venv/` — isolated Python virtual environment
- `~/.geo-seo-skills/manifest.json` — manifest of everything created, for clean uninstall

**No system Python modification.** The venv is self-contained. The runner itself never requires the venv.

### Install with pip

To include pip in the venv (needed for installing dependencies like pytest):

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

Only manifest-listed files are removed. The system Python and your files are never touched.

## Runner usage

The single entry point for invoking any bundled script:

```bash
# Both forms are equivalent:
python scripts/runner.py <script-name> [args...]
python -m scripts.runner <script-name> [args...]
```

Available scripts are listed in the `scripts/` directory. The runner resolves scripts relative to its own location, so you can invoke it from any working directory.

**Security:** The runner only executes existing Python files inside `scripts/`. Unknown scripts, paths outside `scripts/`, and non-`.py` files are rejected.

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