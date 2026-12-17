# geo-seo-skills

Open-source **GEO + SEO skills** for AI coding agents (OpenCode first, portable to other harnesses).

Evidence-based audits, AI-crawler analysis, citability scoring, schema generation, and client-ready reports — **local-first**, no hosted bridge, no paywall.

## Status

🚧 Work in progress. The skill set is being built; see [docs/PLAN.md](docs/PLAN.md) and the [spec](https://github.com/NetAuraTech/geo-seo-skills/issues/1).

## Python scripts

Bundled Python scripts are invoked through a single runner (stdlib-only, no downloads):

```bash
python scripts/runner.py <script-name> [args...]   # e.g. python scripts/runner.py hello.py
```

Optional isolated venv + manifest-based uninstall: see [docs/INSTALLATION.md](docs/INSTALLATION.md).

## Inspired by

This project contains no copied code or prose from the projects below — every workflow and script is rewritten from primary sources (operators' official documentation, published research). Their ideas shaped our design, and we credit them:

- **[claude-seo](https://github.com/AgriciDaniel/claude-seo)** (MIT © agricidaniel) — epistemic honesty (heuristic scores labeled as such, unverified figures flagged), the crawler claim→bot table, llms.txt zero-weight, AI Overviews vs AI Mode separation, security hooks.
- **[notfair-plugin](https://github.com/nowork-studio/notfair-plugin)** (MIT © Toprank Contributors) — thin skill entry points with canonical workflows, behavioral evals, tool-agnostic connectors, honest per-harness support labels.
- **[geo-seo-claude](https://github.com/zubair-trabzada/geo-seo-claude)** (MIT © Zubair Trabzada) — page-fetching/robots.txt/sitemap scripting ideas and PDF deliverables, rewritten with its known bugs fixed.

## License

MIT