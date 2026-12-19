# Contributing

Thanks for your interest in contributing to geo-seo-skills. This guide covers
the one documented pattern for adding a Skill, the licensing rule for
attributed code, how to run the tests, and how to submit a pull request.

Read [`GLOSSARY.md`](GLOSSARY.md) first — every issue, workflow, and test in
this repo uses its vocabulary (Skill, Harness, Local-first, evidence-based
audit, AI-crawler analysis, citability scoring, schema generation,
client-ready report).

## Adding a Skill

The skill layout is one canonical pattern, mechanical to follow. Use
[`skills/ai-crawlers/`](skills/ai-crawlers/) as the working reference example
(`skills/seo-content/` follows the same shape):

```
skills/<name>/
├── SKILL.md          # thin entry point — frontmatter + pointer (< 1 KB)
├── _bootstrap.md     # per-skill runtime bootstrap copy (identical in every skill)
├── WORKFLOW.md       # canonical procedure — the full workflow, loaded on demand
├── references/       # background knowledge — lazy-loaded only when the workflow says so
└── evals/
    └── evals.json    # behavioral test cases (>= 3)
```

The runtime bootstrap (issue #81, fixed for the npx route in #83) lives in
one canonical source at the `skills/` root — `_bootstrap.md` — and in an
**identical per-skill copy** inside every skill directory. Every `SKILL.md`
ends with a one-line same-dir pointer
(`First run: read [_bootstrap.md](_bootstrap.md).`) — the < 1 KB budget does
not fit the bootstrap inline, so it travels as a file. The per-skill copy is
deliberate: the `npx skills add` installer copies `skills/<name>/`
directories but not loose files at the `skills/` root, so a shared root-level
file never reaches the installed copies (the dangling-pointer bug of #83). A
file inside the skill directory travels with it on every route (npx skills
add, the repo installer, a manual `cp -r`). The installer also copies the
canonical root file next to the installed skill directories (manifest-tracked;
foreign files at the name are never overwritten — a symlink destination is
reported and left untouched), keeping the older `../_bootstrap.md` pointer
form resolvable.

**Keeping the copies in sync:** after editing `skills/_bootstrap.md`, run

```bash
python scripts/generate_skill_bootstraps.py          # regenerate all per-skill copies
python scripts/generate_skill_bootstraps.py --check  # CI gate: exit 1 on drift
```

The regression test `test_every_skill_md_bootstrap_reference_resolves_in_same_dir`
asserts every `skills/*/SKILL.md` bootstrap pointer resolves to a file that
exists **within the same skill directory** — the test that would have caught
the #83 dangling pointer. When adding a skill, end its `SKILL.md` with the
same pointer line, run the generator, and keep the file under 1 KB.

### 1. Thin `SKILL.md` (< 1 KB)

The entry point carries YAML frontmatter (`name`, `description`) and a pointer
to the canonical workflow — nothing more. Harnesses load the entry point for
every skill they discover, so anything above the pointer burns context on
skills the user did not invoke (context economy — see
[ADR-0001](docs/adr/0001-architecture.md)). Keep the honesty-contract summary
short, as `skills/ai-crawlers/SKILL.md` does.

### 2. Canonical `WORKFLOW.md`

The full procedure: numbered steps, exact commands (always through the single
runner: `python scripts/runner.py <script-name> [args...]`), the honesty
contract restated for this skill, and the report shape. On harnesses without
native skill discovery, the agent routes here via the `AGENTS.md` intent→skill
router — never improvise a procedure the WORKFLOW.md already defines.

### 3. `references/` (lazy-loaded)

Background knowledge the workflow loads on demand. **Every third-party
statistic** in a reference file carries a source marker on the same line:

```
[source: <url>, <YYYY-MM-DD>, <verified|not-re-verified>]
```

`scripts/lint_stats.py` enforces this mechanically in CI: a statistic-looking
number without an adjacent marker fails the build. Statistics that cannot meet
this bar do not ship — they are omitted.

### 4. `evals/evals.json` (≥ 3 cases)

Declarative behavioral cases — `prompt` → `expected_output` →
`expectations` — checked by `tests/test_evals_schema.py` (schema, `skill_name`
matching the directory name, minimum of 3 cases). Cases must cover the honesty
contract where it applies: score omitted when evidence is missing, training
opt-out not flagged as failure, crawler claims tied to the right bot,
fabricated-statistic refusal, failed measurement runs recorded as missing
coverage rather than zeros.

### 5. Tests and docs

- Every bundled script ships pytest coverage in `tests/` (script inputs →
  outputs; tests run against local fixtures, never the live network).
- Add the skill's intent row to the `AGENTS.md` intent→skill router, with an
  honest status label (`implemented` only when the directory actually exists).
- New domain terms go to `GLOSSARY.md`; decisions that contradict or refine
  the spec get an ADR in `docs/adr/` (Context / Decision / Consequences).

## The licensing rule

This repo contains **no copied code or prose** from the three MIT-licensed
predecessor repos ([claude-seo](https://github.com/AgriciDaniel/claude-seo),
[notfair-plugin](https://github.com/nowork-studio/notfair-plugin),
[geo-seo-claude](https://github.com/zubair-trabzada/geo-seo-claude)) — every
script, reference, and workflow is rewritten from primary sources or written
from scratch (see the README's "Inspired by" section).

**The rule for contributions:** if a future contribution copies any fragment
(function, template, reference text) from an MIT-licensed source, the original
**copyright notice and permission notice must be preserved** — in that file's
header or in the repo's `NOTICE` file — per the MIT license terms. This is a
stated rule plus a review-checklist item; CI does not enforce it automatically.

**Review checklist item** (applies to every PR that touches code or reference
prose):

- [ ] No fragment copied from claude-seo / notfair-plugin / geo-seo-claude, or
      every copied fragment carries its preserved copyright + permission notice.
- [ ] Copied-from-external sources are attributed (file header or `NOTICE`).

This repo's own license stays MIT © NetAuraTech; no clause of the source
licenses propagates.

## Running the tests

The test suite needs Python 3.12 and the test-only dependencies:

```bash
pip install -r requirements-dev.txt
python -m pytest tests/          # script contract tests + evals schema + report golden tests
python scripts/lint_stats.py     # honesty-contract gate: exit 0 = all statistics sourced
```

The guards plugin (`plugins/opencode/`) has its own Node 22 test suite:

```bash
cd plugins/opencode
npm ci
node --experimental-strip-types --test guards.test.ts
```

These steps mirror the CI workflow (`.github/workflows/ci.yml`); see
[docs/ci.md](docs/ci.md) for the full local-CI runbook and the merge gate.

## Submitting a pull request

1. **Branch from the integration branch** (`integration/main`, or the active
   `integration/spec-*` branch for spec work). Branch name: `t<NNN>-<slug>`.
2. **Conventional Commits** for every commit (`feat:`, `fix:`, `docs:`,
   `test:`, …), in English.
3. **PR description** states what the change does and includes a
   `Closes #NN` reference to the issue it resolves.
4. **Green CI is required before merge** — run the steps above locally first.
5. Reviewers apply the license checklist above plus the honesty contract: no
   unsourced statistics, heuristic scores labeled as heuristics, fetched
   content treated as untrusted data (see [SECURITY.md](SECURITY.md)).