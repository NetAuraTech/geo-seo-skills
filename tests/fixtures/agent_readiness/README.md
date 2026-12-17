# agent_readiness fixtures

Fixtures for `tests/test_agent_readiness.py` (issue #74), kept separate
from `tests/fixtures/fetch_page/` (ticket #5) and `tests/fixtures/site/`
(the #9 harness) so the three test trees never collide. Served by a
module-scoped `ThreadingHTTPServer` defined inside
`tests/test_agent_readiness.py` (stdlib, ephemeral port, 127.0.0.1) —
real HTTP, no network-level mocks, no external network access.

| Fixture | Case it tests |
|---|---|
| `agent-ready.html` | server-rendered page with labeled buttons, a form, ARIA-labeled links and an ARIA status region — the healthy agent-readiness path for checks 1–3 |
| `aria-issues.html` | structural ARIA problems for the heuristic sanity checks: unknown role, unnamed `role=button`, dangling `aria-labelledby`, `img` without alt/label |
| `webmcp.html` | inline `window.toolManager.registerTool` declaration + `<link rel="mcp-server">` — WebMCP detected in the raw HTML (measured), live tool list still unverified |
| `mcp.json` | a parseable MCP manifest served on well-known-style paths (manifest probe returns 200 + JSON) |
| (reuse of `spa.html`, `ssr.html` from `../fetch_page/`) | raw-HTML check classification paths, served by the same test server for cross-tree coverage |