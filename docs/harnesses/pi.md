# Pi harness investigation

Investigated 2026-12-17 for ticket #34. Primary sources: the Pi repository
(`earendil-works/pi`, the harness published as `@earendil-works/pi-coding-agent`,
site pi.dev) and its shipped documentation. Everything below was read from those
sources on the investigation date; none of it is re-verified continuously.

## What Pi is

Pi is a minimal, extensible agent harness (TypeScript, Node.js ≥ 22.19) by the
`earendil-works` team (Mario Zechner / "badlogic"), published on npm as
`@earendil-works/pi-coding-agent`. It is a coding-agent CLI/TUI distinct from
Inflection's Pi chat assistant — in this repo's context, "Pi" means this
harness, per the spec (#1, "Harness support policy").

## Skill format: native Agent Skills support

Pi **implements the [Agent Skills specification](https://agentskills.io/specification)**
(the same open format OpenCode uses). From `packages/coding-agent/docs/skills.md`:

- A skill is a directory containing `SKILL.md` with YAML frontmatter (`name`,
  `description`, optional `license`, `compatibility`, `metadata`,
  `allowed-tools`, `disable-model-invocation`).
- At startup Pi scans configured skill locations and injects each skill's
  name + description + path into the system prompt; the full instructions load
  only when a task matches (progressive disclosure — same model as OpenCode).
- Discovery locations (from `docs/configuration.md` and `docs/skills.md`):
  - user skills: `~/.pi/agent/skills/`
  - project skills: `<project>/.pi/skills/`
  - shared agent-skills locations: `~/.agents/skills/` and `.agents/skills/`
    (project ancestors up to the git root)
  - explicit: `--skill <path>` flag (file or directory)
- `/skill:name [args]` force-loads a skill; `/reload` hot-reloads after edits.
- Frontmatter limits: name ≤ 64 chars lowercase-kebab; description ≤ 1024 chars.
  Malformed `SKILL.md` files and skills without descriptions are not loaded.

**Consequence for this repo:** our `skills/<name>/SKILL.md` layout is already
the portable Agent Skills form, so Pi support is a *drop-in copy/symlink* of
`skills/` into a discovery root — no port needed.

## AGENTS.md support

Pi loads context files named `AGENTS.md` / `AGENTS.MD` / `CLAUDE.md` /
`CLAUDE.MD` from the agent directory, the working directory, and its parents
(`docs/configuration.md`, "Context files"; `AGENTS.override.md` replaces a
same-directory `AGENTS.md`). Context-file discovery does not require project
trust. So the AGENTS.md intent→skill router works on Pi as the universal
fallback, and on Pi *additionally* the native skill mechanism works.

## Extensions / MCP

- Extensions are TypeScript modules (`~/.pi/agent/extensions/` or
  `.pi/extensions/`) that can register tools, intercept events, add commands,
  and register MCP servers (`docs/extensions.md`).
- MCP: `pi mcp add <name> -- <command>` over stdio or streamable HTTP
  (`docs/mcp.md`) — the documented route for optional live-data extensions
  (DataForSEO etc.) on Pi.
- Our OpenCode guard plugin (`plugins/opencode/`) is OpenCode-specific; a Pi
  port would be a TypeScript extension re-implementing the same guards via
  `pi.registerTool` / event interception. Not built (out of wave-1 scope);
  the AGENTS.md honesty contract covers the behavior without the plugin.

## Verification run (2026-12-17)

Installed `@earendil-works/pi-coding-agent` 0.74.2 from npm in the
investigation sandbox and ran verification **without an API key** (no model
call was possible), exercising Pi's own shipped discovery code
(`dist/core/skills.js`, `dist/core/resource-loader.js`) directly:

1. **CLI boots**: `pi --version` → 0.74.2; `--help` lists `--skill`,
   `--no-skills`, `--no-context-files` flags — skill and AGENTS.md discovery
   are first-class CLI concerns.
2. **Skill discovery works**: a test skill placed at `<cwd>/.pi/skills/test-quote/SKILL.md`
   was discovered by `loadSkills()` and formatted into the
   `<available_skills>` system-prompt block (name, description, absolute path).
3. **AGENTS.md discovery works**: `loadProjectContextFiles()` from a test cwd
   picked up the repo-style `AGENTS.md` at the working directory.
4. **Finding — frontmatter strictness**: `skills/ai-crawlers/SKILL.md`'s
   unquoted `description` contained `site: robots.txt` — a colon+space inside
   an unquoted YAML scalar — which **fails strict YAML parsing** ("Nested
   mappings are not allowed in compact mappings"). Pi (and dsh, and the Agent
   Skills spec's own `skills-ref` validator) reject such a file; the skill
   silently does not load. `skills/seo-content/SKILL.md` parsed fine.
   **Action taken:** the `ai-crawlers` description was quoted in this same
   ticket; after the fix, `loadSkills()` discovers `ai-crawlers` from
   `.pi/skills/` with zero diagnostics and renders it into the
   `<available_skills>` prompt block (re-run, 2026-12-17).

Not verified: an end-to-end model-driven skill invocation (needs a provider
API key; no key in the investigation environment). The discovery/loading
mechanism itself is verified with Pi's own code; the label in the README is
therefore `tested (discovery + loading; model invocation not run)`.

## Install on Pi (drop-in)

```bash
# from a checkout of this repo
mkdir -p .pi/skills            # or ~/.pi/agent/skills for global
cp -r skills/* .pi/skills/     # each skill is an Agent Skills directory
# AGENTS.md router: Pi loads it automatically from the working directory
```

Or per-invocation: `pi --skill /path/to/geo-seo-skills/skills/ai-crawlers`.

## Sources

- https://github.com/earendil-works/pi (README, `packages/coding-agent/docs/skills.md`,
  `configuration.md`, `extensions.md`, `mcp.md`) — read 2026-12-17
- https://agentskills.io/specification — read 2026-12-17
- Verification run: npm package `@earendil-works/pi-coding-agent@0.74.2`,
  `dist/core/skills.js` + `dist/core/resource-loader.js`, 2026-12-17