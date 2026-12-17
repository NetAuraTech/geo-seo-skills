# Agent-readiness checks — definitions and honesty labels

Check definitions for the agent-readiness part of the `seo-technical`
skill (issue #74): is the site usable by an agent that actually navigates
it — not just citable by a generative engine? Produced by
`scripts/agent_readiness.py`.

Rules for this file (honesty contract):

- This file ships **definitional content**, not measured statistics. Every
  honesty label below is the label the script output carries — quote it,
  never upgrade it (a `heuristic` never renders as `measured`).
- The primary-source markers cite the specification vocabulary the checks
  apply (WAI-ARIA, WebMCP); they source the *definitions*, never a
  performance claim.

## The four checks and their labels

| Check | What it measures | Honesty label |
|---|---|---|
| Raw HTML accessibility | Content presence in the raw HTML vs JS-only rendering — the same `measure_ssr_spa` machinery as the SSR/SPA evidence in [technical-checks.md](technical-checks.md) | measured |
| Interactive elements | Factual counts of buttons, forms, links in the fetched markup + the ARIA roles/labels declared on them | measured (counts and declarations only) |
| Accessibility tree | Structural ARIA sanity checks over the raw markup | heuristic; full tree coverage `unverified` |
| WebMCP | Tool-registration declarations and MCP manifests discoverable in the fetched HTML / on the origin | measured when declared; otherwise `unverified` |

Failed or unavailable measurements are **missing coverage** — reported
`unverified` with the reason — never zeros and never estimates (spec #1,
"Scoring contract"). A fetch that cannot complete makes every check
unverified; the script then exits with its error instead of emitting a
result JSON.

## Raw HTML accessibility (measured)

The same evidence path as the SSR/SPA check, aimed at a different reader:
a citation engine needs the text to exist in the raw HTML; a navigating
agent needs the *interactive surface* to exist too. The script reuses
`fetch_page.py`'s `measure_ssr_spa` (single implementation, measured
before DOM decomposition) and quotes its measurements
(`root_divs_found`, `root_text_length`, `body_word_count`, `classification`)
plus the external script count as context. Interpretation rules are
identical to the SSR/SPA section of technical-checks.md, including the
uncertain case (framework root present, body text substantial).

## Interactive elements (measured counts, declared boundary)

- **Buttons, forms, links**: factual counts over the fetched raw HTML,
  with each element's declared ARIA attributes (`role`, `aria-label`,
  `aria-haspopup`, `aria-expanded`) and form controls quoted as found.
- **The boundary, stated in the output**: whether an element is genuinely
  operable (a custom widget whose click handlers are bound in JS, a
  `div role="button"` with no handler) is **not measurable from raw HTML**
  and is never claimed. The check reports declarations, not behavior.
- An element with no accessible-name declaration (no text, no
  `aria-label`, no `title`) is reported as found-but-unlabeled — a fact
  about the markup.

## Accessibility tree (heuristic + unverified coverage)

- **What the script can do without a browser**: structural sanity checks
  over the raw markup — declared roles against the ARIA role vocabulary,
  `role="button"` elements with no name, `aria-labelledby` references that
  resolve to no id in the markup, `img` elements with no `alt` and no
  label. Every rule applies the WAI-ARIA specification's vocabulary
  [source: https://www.w3.org/TR/wai-aria-1.2/, 2023-06-06, verified];
  the *judgments* they produce are **this skill's heuristic** — the markup
  can show the pattern, only a rendered-tree check could confirm impact.
- **What it cannot do, stated as a gap**: the full accessibility tree —
  computed names, focus order, rendered roles after CSS/JS — requires a
  headless browser, which this repo deliberately does not bundle
  (local-first, stdlib-first posture, spec #1). That coverage is reported
  `unverified` with the tooling gap named, in the same graceful-fallback
  honesty pattern `scripts/report_generator.py` uses when pandoc or Chrome
  are absent. A future headless-browser capability goes behind the
  extensions contract (user-configured connector), never bundled.
- No compliance verdict is ever rendered: passing the sanity checks is not
  "accessible", failing them is not "non-compliant".

## WebMCP (measured when declared, unverified otherwise)

WebMCP lets a page expose its client-side functionality as tools for AI
agents: pages register tools with `window.toolManager.registerTool()` and
in-page agents discover them with `document.modelContext.getTools()`
[source: https://webmachinelearning.github.io/webmcp/, 2025-08-13,
verified]. The registration happens **at runtime in a live browser**, so
raw HTML can only ever show a *declaration in source* (a registration call
site, a polyfill import) — a fact about the markup, and the only thing
this repo can measure.

- **Measured**: a `registerTool`/`modelContext` call site, a
  `@w3c/webmcp-polyfill` import, a `<link rel="mcp-server">`, or a
  parseable MCP manifest served on the origin's well-known-style paths
  (`/.well-known/mcp.json`, `/mcp.json` — probed, same origin only).
  Declarations are quoted as untrusted data, never executed. Even when a
  declaration is found, the **live tool list** stays `unverified`: it only
  exists after a browser run this repo cannot do.
- **Unverified**: nothing declared and no manifest served. This is missing
  coverage, **not** a negative answer — "no WebMCP tools" would be an
  estimate about a runtime state the check never observed. The
  capability-check gate applies: without a user-configured connector (a
  rendered-browser or WebMCP capability the user wires up themselves), the
  answer is "not available", never an estimated one.
- A recommendation for a site that *wants* agent-readiness: register the
  page's core actions as WebMCP tools per the specification's guidance,
  with verification by re-running the check — stated as a fix with a
  verification step, never as a predicted usage or traffic number.