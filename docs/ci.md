# Running the CI locally

The CI workflow (`.github/workflows/ci.yml`, issue #35) mirrors these steps.
Run them locally before pushing — a green local run is what the workflow
checks on GitHub Actions.

## Python test suite (pytest)

The test suite needs Python 3.12 and the test-only dependencies in
`requirements-dev.txt`. It covers:

- script contract tests (fetch, robots, sitemap, citability scorer, CWV
  checker, report renderer, runner, install/uninstall),
- **evals.json schema validation** — `tests/test_evals_schema.py` checks
  every skill's `evals/evals.json` (skill_name, evals[], expectations[]),
  so the workflow does not duplicate it as a separate lint step,
- **report golden tests** — `tests/test_report_template.py` renders the
  report templates from a fixed findings fixture and snapshot-compares the
  Markdown, so the golden-test gate is also part of pytest.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest tests/ -v
```

## Optional tests (E2E smoke, `@pytest.mark.optional`)

`tests/test_e2e_audit.py` (ticket #37) runs the full audit pipeline —
fetch → robots → citability → sitemap → render → HTML/PDF — against the
local fixture site over real HTTP (never external network). It is marked
`@pytest.mark.optional` (registered in `pytest.ini`) because the fixture
site is still stabilizing: CI deselects it until then, local runs include
it by default.

```bash
# Run only the optional E2E test (explicit filter):
.venv/bin/python -m pytest tests/test_e2e_audit.py -v -m optional

# Run everything including it (default — no marker filter):
.venv/bin/python -m pytest tests/ -v

# CI-style deselect (what the workflow runs while the fixture stabilizes):
.venv/bin/python -m pytest tests/ -v -m "not optional"
```

The PDF deliverable inside the E2E test is skipped unless pandoc +
headless Chrome are installed (graceful fallback, same probe as
`tests/test_report_generator.py`). See the test's docstring for what it
verifies end-to-end.

## Unsourced-statistics lint (honesty-contract gate)

Fails (exit 1) when a statistic-looking number in
`skills/*/references/*.md` lacks an adjacent source marker
(`[source: <url>, <YYYY-MM-DD>, <status>]` on the same line). This is the
mechanical enforcement of the "no unsourced statistics" rule from the spec.

```bash
.venv/bin/python scripts/lint_stats.py
# exit 0 = all statistics sourced; exit 1 = at least one violation
```

## Guards plugin (OpenCode TypeScript)

`plugins/opencode` has its own `package.json` and test suite, run under
Node 22's type-stripping (no build step). The workflow runs this job
unconditionally — the plugin lives on the integration branch.

```bash
cd plugins/opencode
npm ci
node --experimental-strip-types --test guards.test.ts
npx tsc -p tsconfig.json --noEmit
```

## CI badge

Issue #39 adds the badge to the README. Ready-to-paste markdown:

```markdown
[![CI](https://github.com/NetAuraTech/geo-seo-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/NetAuraTech/geo-seo-skills/actions/workflows/ci.yml)
```

## Merge gate

Green CI is required before merge. On GitHub, enable branch protection on
the integration branch (Settings → Branches → protect `integration/*`) and
require the **test (pytest + stats lint)** and **plugin (OpenCode guards,
Node 22)** status checks before merging.