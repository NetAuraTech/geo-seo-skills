# GLOSSARY

> Bootstrapped vocabulary — edit freely as terms get resolved. This file is read by the
> engineering skills (see `docs/agents/domain.md`); the `/domain-modeling` skill grows it
> lazily when terms actually get decided.

## Product & distribution

- **GEO** (Generative Engine Optimization): optimizing content to be cited and surfaced by
  generative engines (ChatGPT, Perplexity, Google AI Overviews, Claude…) rather than only by
  classic search engines.
- **SEO** (Search Engine Optimization): the classic discipline of ranking in organic search
  results. In this repo, used interchangeably with GEO under the umbrella **GEO + SEO**.
- **Skill**: a portable instruction package for AI coding agents (Markdown + supporting files,
  e.g. an `AGENTS.md`-style folder). The unit this repo ships.
- **Harness**: the agent runtime that executes skills (OpenCode first; portable to others —
  Claude Code, Cursor, etc.).
- **Local-first**: the repo's design posture — everything runs locally, no hosted bridge,
  no paywall.

## Capabilities (skill domains)

- **Evidence-based audit**: an analysis whose every claim cites verifiable evidence
  (measurements, file:line references, quoted source), not vibes.
- **AI-crawler analysis**: auditing how AI crawlers/bots (GPTBot, ClaudeBot, PerplexityBot…)
  can access and use the site — robots.txt, user-agent handling, render path.
- **Agent-readiness**: whether a site is usable by an AI agent that actually navigates and
  actuates it — not just citable by a generative engine. Four checks with honesty labels:
  raw-HTML content presence (measured), interactive elements (measured counts + declared
  ARIA), structural ARIA sanity (heuristic; full accessibility-tree coverage unverified
  without a headless browser), WebMCP declarations (measured when discoverable, otherwise
  unverified — never estimated). See `skills/seo-technical/references/agent-readiness.md`.
- **Citability scoring**: rating how easily a passage can be quoted/summarized by a
  generative engine (structure, self-contained claims, entity clarity).
- **Schema generation**: producing structured-data markup (JSON-LD) that improves machine
  comprehension of the content.
- **Client-ready report**: the end deliverable a skill emits — a report a non-technical
  client can consume directly.

## Status

- **WIP**: work in progress. The skill set is being built (see README).