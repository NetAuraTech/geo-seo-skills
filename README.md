# geo-seo-skills

Open-source **GEO + SEO skills** for AI coding agents (OpenCode first, portable to other harnesses).

Evidence-based audits, AI-crawler analysis, citability scoring, schema generation, and client-ready reports — **local-first**, no hosted bridge, no paywall.

## Status

🚧 Work in progress. The skill set is being built; see [docs/PLAN.md](docs/PLAN.md) and the [spec](https://github.com/NetAuraTech/geo-seo-skills/issues/1).

<<<<<<< HEAD
## Harness support

Honest labels — a harness is labeled `tested` only after a verification run
(documented under `docs/harnesses/`); we never claim "supported" without one.

| Harness | Label | What that means |
|---|---|---|
| **OpenCode** | `tested` | Primary target. Skills run through OpenCode's native skill mechanism (`skills/<name>/SKILL.md`, Agent Skills format); the tool-call guard plugin (`plugins/opencode/`) is exercised by its test suite. |
| **Pi** | `tested` (discovery + loading) | Pi implements the same Agent Skills spec and loads `AGENTS.md` natively. Verified 2026-12-17 with `@earendil-works/pi-coding-agent` 0.74.2: skill discovery from `.pi/skills/` and AGENTS.md context loading run with Pi's own code, zero diagnostics. An end-to-end model-driven skill invocation was **not** run (no API key in the verification environment). Details: [docs/harnesses/pi.md](docs/harnesses/pi.md). |
| **DeepSeek Harness (dsh)** | `theoretical` | dsh's skill subsystem is Agent-Skills-compatible (`.agents/skills/` drop-in) and it loads `AGENTS.md` by default, but no end-to-end run was possible (developer preview, no API key). Format compatibility was validated against dsh `0.3.0-rc.3`'s own shipped code (discovery roots, name rules, frontmatter parsing, default profile composition). Details: [docs/harnesses/deepseek.md](docs/harnesses/deepseek.md). |
| **Claude Code** | out of scope | Explicitly excluded by the [spec](https://github.com/NetAuraTech/geo-seo-skills/issues/1). No `.claude-plugin` manifest ships. |

Portable fallback for any harness: the `AGENTS.md` intent→skill router at the
repo root + the bundled Python scripts through `scripts/runner.py`.

=======
>>>>>>> origin/main
## Python scripts

Bundled Python scripts are invoked through a single runner (stdlib-only, no downloads):

```bash
python scripts/runner.py <script-name> [args...]   # e.g. python scripts/runner.py hello.py
```

Optional isolated venv + manifest-based uninstall: see [docs/INSTALLATION.md](docs/INSTALLATION.md).

<<<<<<< HEAD
## Contributing / Security / Architecture decisions

- [CONTRIBUTING.md](CONTRIBUTING.md) — how to add a Skill (thin entry point → canonical workflow → references → evals), the licensing rule, running tests, submitting a PR.
- [SECURITY.md](SECURITY.md) — security policy: untrusted data, anti-gaming refusal, no telemetry, how to report a vulnerability.
- [docs/adr/0001-architecture.md](docs/adr/0001-architecture.md) — first architecture decision record (skills/scripts/plugins/extensions layout, why thin entry points, why local-first).

### Local data directory

Audit baselines (month-over-month delta reports) are stored **locally** under
`~/.geo-seo-skills/baselines/<domain>/<YYYY-MM>.json` — no telemetry, no
cloud sync, no hosted component; removal is manual (`rm -rf
~/.geo-seo-skills/baselines`). See [scripts/README.md](scripts/README.md) for
the baseline manager docs. The directory is user data: script updates never
touch it, and the uninstaller never removes it.

=======
>>>>>>> origin/main
## Inspired by

This project contains no copied code or prose from the projects below — every workflow and script is rewritten from primary sources (operators' official documentation, published research). Their ideas shaped our design, and we credit them:

- **[claude-seo](https://github.com/AgriciDaniel/claude-seo)** (MIT © agricidaniel) — epistemic honesty (heuristic scores labeled as such, unverified figures flagged), the crawler claim→bot table, llms.txt zero-weight, AI Overviews vs AI Mode separation, security hooks.
- **[notfair-plugin](https://github.com/nowork-studio/notfair-plugin)** (MIT © Toprank Contributors) — thin skill entry points with canonical workflows, behavioral evals, tool-agnostic connectors, honest per-harness support labels.
- **[geo-seo-claude](https://github.com/zubair-trabzada/geo-seo-claude)** (MIT © Zubair Trabzada) — page-fetching/robots.txt/sitemap scripting ideas and PDF deliverables, rewritten with its known bugs fixed.

## License

MIT