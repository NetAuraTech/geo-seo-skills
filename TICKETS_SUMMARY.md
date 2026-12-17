# Geo-SEO Skills — Tickets Summary

**Spec parent:** #1 — GEO + SEO skills for AI agents — full implementation

## Phase A — Prefactor (4 tickets)

| # | Title | Blocked by |
|---|-------|------------|
| 3 | Prefactor: runner Python + venv isolé + install/uninstall par manifest | None |
| 6 | Prefactor: référentiel crawlers (claim→bot table) + lint CI des statistiques | None |
| 9 | Prefactor: framework de tests — fixtures HTML locales + harness pytest | #3 |
| 4 | Prefactor: template de rapport Markdown + golden tests | #9 |

## Phase B — Tracer bullets : scripts GEO (4 tickets)

| # | Title | Blocked by |
|---|-------|------------|
| 8 | Scripts: robots.txt + détection Cloudflare-managé + Content-Signal | #9 |
| 5 | Scripts: fetch_page + extraction JSON-LD (@graph) + SSR/SPA | #9 |
| 7 | Scripts: citability scorer (réécrit, heurétique étiqueté) | #9 |
| 11 | Skill: geo-optimizer audit + evals | #6, #5, #7 |

## Phase C — Skills GEO complets (2 tickets)

| # | Title | Blocked by |
|---|-------|------------|
| 12 | Skill: geo-optimizer optimize + evals | #11 |
| 13 | Skill: geo-optimizer measure + strategy + evals | #11 |

**Note:** Le skill ai-crawlers est en Phase B (#10), pas ici.

## Phase D — Skills page & audit (3 tickets)

| # | Title | Blocked by |
|---|-------|------------|
| 14 | Scripts: crawl sitemap (off-domain guard) | #9 |
| 15 | Skill: seo-page — analyse approfondie d'une page + evals | #4, #5 |
| 16 | Skill: seo-audit — orchestration + agents parallèles + evals | #10, #14, #15 |

## Phase E — Rapport & deliverables (2 tickets)

| # | Title | Blocked by |
|---|-------|------------|
| 17 | Scripts: rapport PDF + HTML (pandoc + Chrome headless, fallback) | #16 |
| 18 | Scripts: baselines locales + rapports delta mensuels | #17 |

## Phase F — Skills du domain (6 tickets)

| # | Title | Blocked by |
|---|-------|------------|
| 19 | Scripts: schema JSON-LD — détection @graph + validation | #9 |
| 20 | Skill: schema-markup — détection + validation + templates + evals | #19 |
| 21 | Scripts: CWV/CrUX + seuils documentés | #9 |
| 22 | Skill: seo-technical — crawlabilité + indexation + CWV + evals | #5, #21 |
| 23 | Skill: seo-content — E-E-A-T + thin content + fraîcheur honnête + evals | #5 |
| 24 | Skill: keyword-research — intention + clusters, données fournies d'abord + evals | #3 |

## Phase G — Extensions & sécurité (4 tickets)

| # | Title | Blocked by |
|---|-------|------------|
| 25 | Skill: backlinks — liens internes local + sections externes conditionnelles + evals | #5 |
| 32 | Plugin OpenCode: guards tool-call (payant, writes, JSON-LD, untrusted content) | None |
| 33 | Extensions: contrat + capability-check skill (clés utilisateur, jamais de pont hébergé) | #32 |
| 34 | AGENTS.md: routeur intent→skill + investigation harness Pi/DeepSeek | #10 |

## Phase H — Docs & CI (2 tickets)

| # | Title | Blocked by |
|---|-------|------------|
| 35 | CI complète: pytest + evals lint + golden tests + stats lint | #6, #9, #4, #10, #11, #14 |
| 36 | Docs: CONTRIBUTING.md + SECURITY.md + docs/adr/ premier ADR | #3, #34 |

## Phase I — Polish & validation (3 tickets)

| # | Title | Blocked by |
|---|-------|------------|
| 37 | E2E smoke test: audit complet sur fixture site local | #16, #17 |
| 38 | Review croisée: honnêteté épistémique sur tous les skills | #10, #11, #12, #13, #15, #16, #20, #22, #23, #24, #25 |
| 39 | README final: install, usage, limites honnêtes, credits | #35, #36, #38 |

---

## Frontier initiale (démarrent immédiatement)

- **#3** (runner Python + venv)
- **#6** (référentiel crawlers + lint CI)
- **#32** (plugin OpenCode guards)

## Statistiques

- **Total tickets:** 30 (hors spec parent #1, après fermeture du doublon #14)
- **Phase A (prefactor):** 4 tickets
- **Phases B-I (implémentation):** 26 tickets
- **Frontier initiale:** 3 tickets sans blockers (#3, #6, #32)
- **Chemin critique:** #3 → #9 → #4 → #15 → #16 → #17 → #37 (E2E test)

## Prochaines étapes

1. Commencer par la frontier initiale (#3, #6, #32)
2. Dispatch via orbs avec contrat de branche (PR → merge, branch protection activée)
3. Vérifier que chaque ticket respecte le contrat d'honnêteté (pas de stats non sourcées, scores étiquetés heuristique)
4. Review croisée (#38) avant merge final