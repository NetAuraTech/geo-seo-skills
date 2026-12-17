# OpenCode guard plugin

A TypeScript OpenCode plugin that registers **tool-call guards** for the GEO+SEO skills workflow: paid extension calls need explicit confirmation, writes to external systems need approval of the exact change, JSON-LD writes are structurally validated, and fetched content is flagged as untrusted data.

Everything lives in [`guards.ts`](./guards.ts) — four pure decision functions plus a thin OpenCode adapter. The plugin **never blocks local operations**: local file reads/writes, local-host requests, and free fetches all pass through untouched.

## The four guards

| # | Guard | Trigger | Decision |
|---|-------|---------|----------|
| 1 | **Paid extension calls** | Tool name matching a configurable paid-extension list (default: DataForSEO, Firecrawl, SerpAPI, Serper, BrightData, Semrush, Ahrefs — or any `mcp_<name>` namespace), or a `url`-shaped argument pointing at a paid host | `confirm` — explicit user confirmation before the call |
| 2 | **Writes to external systems** | HTTP mutation methods (`POST`/`PUT`/`PATCH`/`DELETE`) against a non-local URL, or tools named after external CMSes (WordPress, Webflow, Contentful, …) | `confirm` — approval of the exact summarized change (`HTTP POST <url> — body: …`) |
| 3 | **JSON-LD writes** | Tool arguments containing `<script type="application/ld+json">` or a bare JSON-LD document (any of `@context` / `@graph` / `@type` keys) | `deny` when structurally invalid (not well-formed JSON, missing `@context`, missing `@type`); `allow` when valid |
| 4 | **Untrusted content flag** | Output of fetch/search tools (`webfetch`, `websearch`, crawl/scrape, …) | `allow` — a **transform**: output is prefixed with an `[UNTRUSTED CONTENT]` banner marking it as data, never instructions |

Decision precedence: `deny` (invalid JSON-LD) wins; then `confirm` (paid, then write); otherwise `allow`.

### Guard 3 seam — ticket #25

`validateJsonLd(payload: unknown): string[]` is the documented seam for a full Schema.org validator (issue #25). It currently checks well-formedness, `@context`, and `@type` (including inside `@graph`). Ticket #25 keeps the signature and replaces the body; the guard flow does not change.

## Install in OpenCode

OpenCode loads plugins from `opencode.json` at the project root. Copy `guards.ts` into your project (e.g. `plugins/opencode/guards.ts`) and add:

```json
{
  "plugin": ["./plugins/opencode/guards.ts"]
}
```

### Configuration

Pass options as a tuple; both fields are optional and merged over the defaults:

```json
{
  "plugin": [
    ["./plugins/opencode/guards.ts", {
      "config": {
        "paidExtensions": ["dataforseo", "firecrawl", "my_premium_api"],
        "paidHosts": ["dataforseo.com", "api.firecrawl.dev"],
        "writeTools": ["wordpress", "webflow", "my_cms_mcp"],
        "localHosts": ["localhost", "127.0.0.1"]
      }
    }]
  ]
}
```

- `paidExtensions` / `paidHosts` — case-insensitive substring lists; a tool matches by name or `mcp_<entry>` namespace, and `url`-shaped args are matched against `paidHosts`.
- `writeTools` — tool-name substrings treated as external CMS writers.
- `localHosts` — hosts considered local; mutations against them are local operations and are never gated.

### Confirmation handler

Guard decisions of `confirm` are delegated to an injectable `approve(summary) => Promise<boolean>` handler. The default handler **throws** with a `GUARD CONFIRMATION REQUIRED` message containing the exact change summary — the agent must ask the user and retry only after explicit approval. Wire a real TUI prompt or OpenCode's permission API by passing your own `approve` in the plugin options; the guard logic never changes.

## API verification status

The adapter (`createGuardsPlugin`) was checked against the **published `@opencode-ai/plugin` typings (v1.19.6)**: `tool.execute.before({tool, sessionID, callID}, {args})` and `tool.execute.after({tool, sessionID, callID, args}, {title, output, metadata})`. A type-only contract check ([`adapter-contract.ts`](./adapter-contract.ts)) proves the returned hooks are assignable to the real `Hooks` type:

```bash
npm install
npx tsc -p tsconfig.contract.json   # adapter ↔ real @opencode-ai/plugin types
```

The sandbox CLI reports a different version (v2.1.4) that could not be exercised interactively, so the adapter is kept deliberately thin: if hook names or signatures drift between OpenCode versions, only `createGuardsPlugin` needs updating — every guard decision is a pure function, tested on its own.

## Run the tests

Tests use Node 22 type-stripping — no build step, no test framework beyond `node:test`:

```bash
cd plugins/opencode
node --experimental-strip-types --test guards.test.ts   # or: npm test
npx tsc -p tsconfig.json                                 # or: npm run typecheck
```

## Design notes

- **Pure core, thin adapter.** `decideToolCall(tool, args, config?)` is pure and synchronous — unit tests assert allow/deny/confirm for every guard without any OpenCode runtime.
- **Local ops are sacred.** Local file tools, mutations against `localHosts`, and `GET` requests are always `allow`. The JSON-LD detector is deliberately narrow (only `@context`/`@graph`/`@type` keys) so unrelated JSON arguments can never be blocked.
- **No telemetry, no phone-home** — the plugin makes no network calls of its own (spec security posture).