# WORKFLOW: /capability-check <capability>

Canonical procedure for the `capability-check` skill: verify that an
optional extension is actually configured **before** any skill promises a
live-data capability. This skill is the gate the extensions contract
(`extensions/README.md`) requires — no capability is ever promised on the
assumption that a key exists.

Honesty contract (spec #1, "Extensions contract") — non-negotiable:

- **Never promise a live-data capability without verification.** If the
  check in step 2 does not pass, the capability is refused — not estimated,
  not simulated, not "probably available".
- **User keys only, never a hosted bridge.** Verification looks for the
  user's own credential or the user's own MCP connection — nothing else
  counts.
- A refusal is a **success state** of this skill, not a failure: it is the
  honest output that keeps the rest of the repo's reports trustworthy.

## Step 1 — Map the requested capability to a placeholder and extension

The user (or a calling skill) names a capability in plain language
("backlink analysis", "search volume", "crawl the SPA", "my Search Console
queries", …). Map it to the tool-agnostic placeholder from
[extensions/README.md](../../extensions/README.md#tool-agnostic-placeholders):

| Requested capability | Placeholder | Extension |
| --- | --- | --- |
| live SERP / ranking snapshots | `SERP_DATA` | dataforseo |
| search volume / difficulty / related keywords | `KEYWORD_METRICS` | dataforseo |
| referring domains / backlinks / anchors | `BACKLINK_DATA` | dataforseo |
| brand mentions in LLM surfaces | `AI_VISIBILITY_DATA` | dataforseo |
| JS-rendered page content | `PAGE_RENDER` | firecrawl |
| site crawl / URL map (rendered) | `WEB_CRAWL` | firecrawl |
| the site's own Bing data | `BING_WEBMASTER_DATA` | bing-webmaster |
| the site's own Google Search data | `SEARCH_CONSOLE_DATA` | search-console |
| the site's own analytics data | `ANALYTICS_DATA` | ga4 |

If the capability maps to no placeholder, it is not an extension capability:
say so and continue without one (the local core may still cover it).

## Step 2 — Verify the extension is actually configured

Check, in this order, and **stop at the first positive**:

1. **Credential present in the environment/config** — the user's own key or
   credentials for the extension are set (e.g. `DATAFORSEO_USERNAME` +
   `DATAFORSEO_PASSWORD`, `FIRECRAWL_API_KEY`, `BING_WEBMASTER_API_KEY`;
   for the Google extensions, an OAuth token/credential the user created
   themselves). Check the environment and the harness's documented config
   locations. Never read, print, or echo the secret's value — checking that
   it is *set* is enough; a check that displays the key is a leak.
2. **MCP server connected** — the harness has an MCP server for this
   provider configured and reachable (the provider-operated one from the
   extension's README, e.g. `mcp.dataforseo.com`, the Firecrawl MCP server).
   A configured-but-unreachable server does **not** count.
3. **Explicit user statement in this session** — the user just confirmed
   the connector is live (e.g. "I've connected my DataForSEO MCP"). This
   counts only when stated in the current session, never inferred from an
   earlier one.

Rules:

- **Credential alone without a working route is enough to proceed** (the
  direct-API path is legitimate under the contract) — but the first real
  call must handle an auth failure gracefully: report it and fall back to
  the refusal message, never retry silently (the guard plugin's no-silent-
  retries rule).
- **Never** count as configured: a key held by a third party, a hosted
  universal MCP the user did not set up, a demo/sandbox endpoint, or an
  assumption from a previous conversation.
- First real use doubles as the connectivity check: if it fails with
  auth/quota errors, treat the capability as unavailable from that point on
  in this session and say why.

## Step 3a — Available: proceed, resolving the placeholder

When the check passes:

1. **Resolve the placeholder at runtime** — pick the concrete connector the
   user actually has, in the contract's preference order (provider-operated
   MCP tool → direct REST call with the user's key → other user-wired
   connector). Announce the resolution in one line ("backlink data via your
   DataForSEO key, direct API") so the user knows which route and whose
   credentials are in play.
2. **Note the cost exposure before spending money**: the call goes to a
   paid provider on the user's account; the
   [OpenCode guard plugin](../../plugins/opencode/README.md) demands
   explicit confirmation for paid calls — do not pre-approve on the user's
   behalf, and never retry a failed paid call silently.
3. Hand control back to the calling skill with the resolved capability
   named.

## Step 3b — Unavailable: refuse with the clear message

When the check fails, refuse — do not promise, estimate, simulate, or
substitute silently. The refusal names the extension, the credential, and
the exact setup guide:

> **"<capability> requires the <x> extension with your API key — see
> extensions/<x>/README.md."**

(example: "Backlink analysis requires the DataForSEO extension with your API
key — see extensions/dataforseo/README.md.")

Then:

- State plainly what the rest of the work **can** still do without the
  extension (the local-first fallback), and continue with that if the user
  wants — a refusal of the *live data*, never of the whole task.
- Never suggest a hosted third-party service as the workaround; the
  contract's only sanctioned routes are the ones documented in
  `extensions/<x>/README.md`.

## Step 4 — Report the check itself

In the calling skill's output, record the capability-check outcome as a
fact: capability, extension, verification route (credential / MCP /
user statement), and the resolution or refusal message. Downstream reports
must show `unverified`/`unavailable` for anything this skill refused —
a refused capability never degrades into a guessed number.

## Evals

Behavioral cases live in [evals/evals.json](evals/evals.json) (schema
validated by `tests/test_evals_schema.py`): capability available (proceeds
with placeholder resolution), capability unavailable (refusal with the clear
message), non-extension capability (no false promise).