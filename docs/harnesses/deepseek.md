# DeepSeek Harness (dsh) investigation

Investigated 2026-12-17 for ticket #34. Primary sources: the
`deepseek-ai/deepseek-harness` repository (MIT, developer preview) and its
shipped documentation (`docs/subsystems/skills.md`,
`packages/context/agent-instructions/README.md`, `docs/tool-catalog.md`,
`docs/config-catalog.md`). Everything below was read from those sources on the
investigation date; none of it is re-verified continuously.

## What dsh is

DeepSeek Harness (`dsh`) is DeepSeek's open-source agent harness built on an
"everything-is-a-plugin" architecture (Cordis). It runs as a Web UI / desktop /
CLI profile launcher (`npx @deepseek-ai/dsh web`). It is in **developer
preview** — the README states there will be compatibility-breaking changes.

## Skill format: native Agent-Skills-compatible support

dsh has a first-class skill subsystem (`docs/subsystems/skills.md`):

- A skill registry (`ctx.skills`, package `@deepseek-ai/dsh-skill`) merges
  catalogs from providers; the shipped local provider
  (`dsh-skill-filesystem`) scans, in rank order:
  1. `<projectRoot>/.dsh/skills` (project)
  2. `<projectRoot>/.agents/skills` (project)
  3. `Config.customSkillDirs`
  4. `~/.dsh/skills` (user; `$DSH_HOME`)
  5. `~/.agents/skills` (user; `$DSH_AGENTS_HOME`)
  6. bundled dir (opt-in)
- The local provider accepts **directory bundles (`<name>/SKILL.md`) and flat
  Markdown files (`<name>.md`)**. Nested recursive `**/SKILL.md` discovery is
  *not* supported — one level of bundling only.
- Skill names must be kebab-case (`^[a-z0-9]+(?:-[a-z0-9]+)*$`), enforced by
  the package's `isSkillName`.
- The model-facing catalog (`dsh-tool-skill`) exposes only `name` +
  `description` (description bound 500 chars by default in the catalog
  rendering); the model loads full instructions through the `skill` tool.
  Frontmatter keys `disable-model-invocation` and `user-invocable` are read.
- Chokidar watches roots for changes; model `write`/`edit` on catalog-relevant
  files invalidate the catalog synchronously.

**Consequence for this repo:** our `skills/<name>/SKILL.md` bundles are
compatible with dsh's local provider — but `skills/` at the repo root is
*not* a discovery root. Install = copy/symlink into `.agents/skills/` (or
`.dsh/skills/`) under the project root, or into `~/.agents/skills/`.

## AGENTS.md support

`@deepseek-ai/dsh-agent-instructions` (enabled by default in `dsh-base`,
65,536-byte budget per chain) loads `AGENTS.md` / `CLAUDE.md` (plus
`AGENTS.local.md` overlays) from the user-global chain (`$DSH_HOME/AGENTS.md`,
`$DSH_AGENTS_HOME/AGENTS.md`) and the **project chain from the project root
down to the session working directory**. Project root = nearest ancestor with
`.git`. So the AGENTS.md intent→skill router is loaded natively on dsh — the
documented portable fallback works here too.

## Extensions / MCP

- Everything is a plugin (Cordis); MCP servers are wired through plugins
  (`docs/user/guide/computer-use-mcp.md`, plugin market docs). Optional
  live-data extensions (DataForSEO etc.) would be dsh plugins or MCP servers —
  a port of our OpenCode guard plugin is not built (out of wave-1 scope); the
  AGENTS.md honesty contract covers behavior without it.
- A plugin ecosystem exists (plugin indexes / "Discover" tab, `dsh-plugin`
  topic); nothing SEO/GEO-specific shipped there at investigation time.

## Verification run (2026-12-17)

Installed `@deepseek-ai/dsh@0.3.0-rc.3` (latest release tag) from npm in the
investigation sandbox. No API key and no server were used — verification ran
dsh's own shipped code locally:

1. **CLI boots**: `dsh -V` → `0.3.0-rc.3` (note: the bundled CLI checks
   `import.meta.main`, which requires Node ≥ 22.18 semantics; the sandbox had
   Node 22.14, so `runCli()` was invoked directly through the package's public
   export — a sandbox artifact, not a dsh defect; dsh's documented requirement
   is a current Node).
2. **Profile composes with skills enabled**: `dsh --profile web
   --dump-default-config` shows `dsh-agent-instructions`, `dsh-skill`,
   `dsh-skill-filesystem`, `dsh-tool-skill` (and `dsh-upstream-skills`) all
   mounted in the default web profile — skill discovery and AGENTS.md loading
   are on by default, not opt-in.
3. **Discovery roots + validation rules checked against this repo** using
   dsh's own `isSkillName` (from `@deepseek-ai/dsh-skill`) and the `yaml`
   parser dsh ships:
   - `/workspace/AGENTS.md`: 446 bytes — within the 65,536-byte chain budget.
   - `skills/seo-content/SKILL.md`: name kebab-case ok, description ok.
   - `skills/ai-crawlers/SKILL.md`: **frontmatter parse failure** — the
     unquoted `description` contained `site: robots.txt` (colon+space in an
     unquoted YAML scalar), which strict YAML rejects. dsh's local provider
     fails fast on malformed candidates (`SKILL_INVALID_DEFINITION`).
     **Action taken:** the description was quoted in this same ticket; after
     the fix the probe re-run reports all skills passing dsh validation rules
     (2026-12-17).
   - Confirmed `skills/` at the repo root is not a dsh discovery root — the
     `.agents/skills/` drop-in documented below is required.

Not verified: an end-to-end model-driven `skill` tool call (needs a DeepSeek
API key and a running session; neither available in the investigation
environment). The discovery/validation/instruction-loading mechanics are
verified with dsh's own code; README label: `theoretical (format-compatible,
validated against dsh 0.3.0-rc.3 code; no end-to-end run)`.

## Install on dsh (drop-in)

```bash
# from a checkout of this repo — project-level discovery
mkdir -p .agents/skills
cp -r skills/* .agents/skills/
# AGENTS.md: already at the project root; dsh-agent-instructions loads it
```

Or user-level: copy into `~/.agents/skills/` (or `~/.dsh/skills/`). Then start
`dsh web`, select the workspace; the skill catalog and the `skill` tool are
active by default.

## Sources

- https://github.com/deepseek-ai/deepseek-harness (README; `docs/subsystems/skills.md`;
  `packages/skill/README.md`; `packages/context/agent-instructions/README.md`;
  `docs/tool-catalog.md`; `docs/config-catalog.md`) — read 2026-12-17
- Verification run: npm package `@deepseek-ai/dsh@0.3.0-rc.3`,
  `--dump-default-config` + `isSkillName` + yaml parse of this repo's skills,
  2026-12-17