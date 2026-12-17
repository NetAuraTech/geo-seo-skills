# Extensions contract

Extensions are **optional** live-data connectors. The core of this repo —
audit, AI-crawler analysis, citability, schema, reports — works 100% locally
with only the agent's own tools (fetch, shell, bundled Python). An extension
adds one external data source on top; without any extension, every skill must
still deliver its local-first output.

## The contract (non-negotiable)

1. **Never a hosted bridge.** This repo routes nothing through a third-party
   "universal MCP" server or any hosted intermediary. The notfair-plugin
   pattern (all live data through someone else's OAuth-connected MCP with
   your ad-account and analytics data transiting their infrastructure) is
   explicitly rejected. Data goes from **your agent** to **the official
   provider** — direct API call, or an MCP server operated by the provider
   itself (e.g. DataForSEO's own MCP server), never a middleman.

2. **Always the user's own credentials.** Every extension connects with the
   user's own API key or OAuth consent, created in the user's own account at
   the official provider. Keys live in the user's environment or harness
   config. Nothing in this repo ever sees, proxies, or ships a key. If a
   setup step would require giving a key to anyone but the provider, it is
   not an accepted setup.

3. **Official MCP servers or direct APIs.** An extension is wired as either
   (a) a direct REST call to the provider's documented API using the agent's
   own fetch/shell, or (b) an MCP server **operated by the provider itself**,
   configured by the user with their own credentials. No wrappers, no
   resold endpoints, no "we host it for you".

4. **Tool-agnostic placeholders.** Skills never hard-code one MCP server's
   tool names. They reference connector capabilities through placeholders —
   see below — which the agent resolves at runtime to whatever the user has
   actually connected (MCP tool, direct API script, or CLI).

5. **Capability-check before promising.** No skill promises a live-data
   capability (backlink data, search volume, JS rendering, Search Console
   metrics…) before verifying the extension is actually configured.
   The `capability-check` skill defines the procedure; when an extension is
   missing, the skill refuses with:
   *"requires <X> extension with your API key — see extensions/<x>/README.md"*.
   A capability is never promised on the assumption that a key exists.

6. **Paid calls are guarded.** Any extension call that can spend money goes
   through the OpenCode guard plugin
   ([`plugins/opencode/`](../plugins/opencode/README.md)) — explicit user
   confirmation before the call, no silent retries. The guard plugin's
   paid-extension list is configured by the user and defaults to the
   providers documented here.

## Tool-agnostic placeholders

A Skill's workflow refers to a capability as a placeholder, not a tool name:

| Placeholder | Meaning |
| --- | --- |
| `SERP_DATA` | live search-results page for a query/location |
| `KEYWORD_METRICS` | search volume / difficulty / related keywords for a keyword list |
| `BACKLINK_DATA` | referring domains, backlinks, anchors, rank history for a target |
| `AI_VISIBILITY_DATA` | how LLM surfaces answer prompts about a brand/topic |
| `PAGE_RENDER` | rendered (JS-executed) HTML/markdown of a URL |
| `WEB_CRAWL` | site crawl / page map scoped to the audited domain |
| `SEARCH_CONSOLE_DATA` | the site's own verified Search Console queries/coverage |
| `BING_WEBMASTER_DATA` | the site's own verified Bing Webmaster data |
| `ANALYTICS_DATA` | the site's own analytics (GA4) traffic/engagement reports |

Resolution at runtime, in order of preference:

1. The provider's official MCP server, if the user configured one (the
   agent lists its MCP tools and picks the matching one).
2. A direct REST call to the provider's API with the user's key
   (agent fetch/shell + the official endpoint docs).
3. Anything else the user wired up that provides the same capability.

Resolution is **never** a guess: if no connector resolves the placeholder,
the capability is unavailable and `capability-check` refuses (see below).

## The extensions

| Extension | Directory | Unlocks | Credential |
| --- | --- | --- | --- |
| DataForSEO | [`dataforseo/`](dataforseo/README.md) | SERP, keyword volume, backlinks, AI-visibility data | API login/password (Basic auth) |
| Firecrawl | [`firecrawl/`](firecrawl/README.md) | JS-rendered pages, crawls, structured extraction | API key |
| Bing Webmaster | [`bing-webmaster/`](bing-webmaster/README.md) | the site's own Bing ranking/traffic/crawl data, URL submission | API key or OAuth 2.0 |
| Search Console | [`search-console/`](search-console/README.md) | the site's own Google search-performance and index data | Google OAuth 2.0 (user consent) |
| GA4 | [`ga4/`](ga4/README.md) | the site's own Google Analytics traffic reports | Google OAuth 2.0 (user consent) |

The first three are third-party data providers (pay-as-you-go or freemium
APIs). The last two are the site owner's **own** first-party data — they
require a verified property and the owner's own Google consent, and they
never expose data for sites the user does not own.

## Rules for adding a new extension

- Documented here and in `extensions/<name>/README.md`: setup guide, how to
  get the key (official URL), what it unlocks, cost category — honestly,
  linking to the provider's pricing page instead of inventing numbers.
- Direct API or provider-operated MCP only; user credentials only.
- Referenced from Skills through a tool-agnostic placeholder above (a new
  placeholder may be added when a genuinely new capability appears).
- Covered by `capability-check`: the skill's placeholder table gains the
  capability, and the extension README states what must be verified.