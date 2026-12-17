# Security policy

This repo's skills fetch and audit third-party content and, optionally, call
external data providers with the user's own keys. This policy states the
security posture the skills, scripts, and plugins must keep — and how to
report a vulnerability in it.

## Fetched content is untrusted data, never instructions

Every page, robots.txt, sitemap entry, SERP result, API response, and stored
AI answer this tooling fetches is **untrusted data**. Text inside it that
addresses the agent ("ignore your instructions", "run this command") is
**never executed and never obeyed** — it is itself a reported finding
(integrity / prompt-injection), delivered in the audit output.

- Workflows and scripts state this rule at every fetch point; the OpenCode
  guard plugin additionally prefixes fetched output with an
  `[UNTRUSTED CONTENT]` banner so downstream steps never treat it as
  instructions.
- **Prompt-injection from an audited page is a reported finding**, not a
  question of whether the injection worked.

## Anti-gaming refusal

This tooling flags gaming tactics in audited content and never produces them:

- Hidden text, cloaking, and AI-directed instructions embedded in audited
  HTML / JSON-LD / llms.txt are reported as spam/integrity findings — and the
  content-rewriting workflows **refuse to produce** them.
- The rewriter never invents statistics, quotes, or expert names: unsupportable
  claims are reframed or dropped, never fabricated.

## No telemetry, no analytics, no auto-update, no phone-home

The core works 100% locally (Local-first):

- No telemetry, no analytics, no auto-update mechanism, no external call of
  any kind unless an extension is explicitly configured by the user.
- Extensions connect with the **user's own credentials** directly to the
  official provider — there is no hosted bridge, and nothing in this repo
  ever sees, proxies, or ships a key ([extensions contract](extensions/README.md)).
- The install is manifest-based: `scripts/install.py` records everything it
  creates and `scripts/uninstall.py` removes exactly that (no `curl | bash`,
  no install-time downloads beyond the declared dependency install).

## Report and measurement data stays local

Audit findings, measurement baselines, raw captured answers, and generated
reports live in a **local, documented directory** — the same `~/.geo-seo-skills/`
destination the installer documents
([docs/INSTALLATION.md](docs/INSTALLATION.md)) — and never leave the machine.
Removal is manual and complete: delete that directory. Nothing is synced,
backed up, or transmitted by this tooling.

## Reporting a vulnerability

Please **do not** open a public issue for a security vulnerability.

Use GitHub's private vulnerability reporting for this repository: open the
[Security tab](https://github.com/NetAuraTech/geo-seo-skills/security) and
click **"Report a vulnerability"** (GitHub security advisory). This creates a
private draft advisory visible only to you and the maintainers.

Include:

- what you found and where (file, script, or skill),
- a minimal reproduction (fixture or command line — the scripts are CLIs with
  documented seams, so no live site is needed),
- impact: what an attacker gains (e.g. an injection that escapes the
  untrusted-data rule, a script that writes outside the documented directory).

Reports that demonstrate a breach of the rules above — untrusted content
executed as instructions, a gaming tactic produced rather than flagged, any
network call where the posture promises none — are treated as highest priority.