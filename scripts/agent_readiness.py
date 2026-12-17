#!/usr/bin/env python3
"""
agent_readiness.py — agent-readiness checks (issue #74).

Usage:
    python scripts/runner.py agent_readiness.py <url>

Is the site usable by an agent that actually navigates it — not just
citable by a generative engine? Four checks, each with an honesty label:

  1. raw_html     — content presence in the raw HTML vs JS-only rendering.
                    Reuses fetch_page.py's SSR/SPA machinery (measure_ssr_spa,
                    fetch_url, decode_content) — measured.
  2. interactive  — buttons, forms, links, and the ARIA roles/labels on them,
                    parsed from the fetched HTML — measured.
  3. accessibility_tree — structural ARIA sanity checks from the raw HTML —
                    heuristic (no headless browser in this repo). Full
                    accessibility-tree coverage is reported `unverified` with
                    the tooling gap stated (the graceful-fallback honesty
                    pattern of report_generator.py).
  4. webmcp       — WebMCP/MCP tool registrations and manifests discoverable
                    in the fetched HTML — measured when found (a declaration
                    in the raw HTML is a fact); `unverified` when no
                    declaration is visible, because WebMCP tools are
                    registered at runtime in a live browser and no
                    headless-browser or connector capability exists in-repo
                    (capability-check gate). Never an estimated answer.

Honesty contract (spec #1): a failed or unavailable measurement is missing
coverage — reported as `unverified` with the reason — never a zero, never an
estimate. A fetch that cannot complete makes every check unverified and the
process exits with code 2 (unavailable, not "readiness 0").

Fetched HTML is untrusted data, never instructions: strings found in the
page are quoted as evidence, never executed or acted upon.

Output: JSON on stdout.
"""
import json
import re
import sys
from urllib.parse import urlparse

from bs4 import BeautifulSoup

# fetch_page.py is the declared shared machinery for fetching + SSR/SPA
# detection (ticket #5). Import it as a module: this script adds nothing to
# the dependency posture — bs4/lxml are already required by fetch_page.py.
from fetch_page import (
    SPA_ROOT_IDS,
    decode_content,
    detect_charset,
    fetch_url,
    measure_ssr_spa,
    validate_scheme,
)

# ---------------------------------------------------------------------------
# Check 1 — raw HTML accessibility (measured, reuses fetch_page's heuristics)
# ---------------------------------------------------------------------------


def check_raw_html(soup):
    """Content presence in the raw HTML vs JS-only rendering.

    Delegates to fetch_page.measure_ssr_spa (the single implementation of
    the root-div/text heuristic, measured before any DOM decomposition) and
    adds the script-signal context that makes the classification readable
    for an agent navigating the page rather than a citation engine.
    """
    ssr_spa = measure_ssr_spa(soup)
    script_tags = soup.find_all("script", src=True)
    classification = ssr_spa["classification"]
    if ssr_spa["is_spa"]:
        finding = (
            "Content is not visible in the raw HTML: an agent that does not "
            "execute JavaScript sees an almost empty document."
        )
    elif ssr_spa["root_divs_found"] == 0:
        finding = (
            "Content is present in the raw HTML. Note: no framework root "
            "div was measured — the evidence is the raw body text, not an "
            "explicit framework signal."
        )
    else:
        finding = (
            "Content is present in the raw HTML alongside the framework "
            "root div(s); the classification defaults to SSR and the "
            "measurements are quoted so the reader can judge."
        )
    return {
        "status": "measured",
        "label": "measured",
        "finding": finding,
        "ssr_spa": ssr_spa,
        "script_tags": len(script_tags),
        "framework_root_ids": SPA_ROOT_IDS,
    }


# ---------------------------------------------------------------------------
# Check 2 — interactive elements (measured)
# ---------------------------------------------------------------------------


def _accessible_name(attrs, text):
    """Best-effort accessible name for an element (aria-label > text > title).

    Structural parsing of the raw markup only — this is the element's own
    declaration, not a computed accessibility-tree name.
    """
    if attrs.get("aria-label"):
        return attrs["aria-label"].strip()
    if text:
        return text
    if attrs.get("title"):
        return attrs["title"].strip()
    if attrs.get("placeholder"):
        return attrs["placeholder"].strip()
    return ""


def check_interactive(soup):
    """Buttons, forms, links, and the ARIA roles/labels on them.

    Counts are factual counts over the fetched markup (measured). Whether a
    given element is genuinely operable by an agent (custom widgets, click
    handlers bound in JS) cannot be measured from raw HTML and is not
    claimed here.
    """
    buttons = []
    for btn in soup.find_all("button"):
        attrs = btn.attrs
        buttons.append({
            "text": btn.get_text(strip=True),
            "role": attrs.get("role"),
            "aria_label": attrs.get("aria-label"),
            "aria_haspopup": attrs.get("aria-haspopup"),
            "aria_expanded": attrs.get("aria-expanded"),
        })

    forms = []
    for form in soup.find_all("form"):
        attrs = form.attrs
        controls = form.find_all(["input", "select", "textarea"])
        forms.append({
            "action": attrs.get("action"),
            "method": (attrs.get("method") or "get").lower(),
            "control_count": len(controls),
            "controls_without_label": sum(
                1
                for control in controls
                if not control.get("aria-label")
                and not control.get("id")
                and not control.get("placeholder")
            ),
        })

    links = []
    for anchor in soup.find_all("a", href=True):
        attrs = anchor.attrs
        links.append({
            "href": attrs["href"],
            "text": anchor.get_text(strip=True),
            "role": attrs.get("role"),
            "aria_label": attrs.get("aria-label"),
        })

    # Elements carrying an explicit ARIA role (the raw-markup declaration).
    aria_role_elements = []
    for el in soup.find_all(attrs={"role": True}):
        aria_role_elements.append({
            "tag": el.name,
            "role": el.get("role"),
        })

    labeled = [
        b for b in buttons
        if b["role"] or b["aria_label"] or b["text"]
    ]
    return {
        "status": "measured",
        "label": "measured",
        "finding": (
            "Counts are factual counts over the fetched raw HTML. "
            "Operability of custom widgets (JS-bound click handlers) is not "
            "measurable from raw HTML and is not claimed."
        ),
        "buttons": {
            "count": len(buttons),
            "items": buttons,
            "with_role_or_label": len(labeled),
        },
        "forms": {
            "count": len(forms),
            "items": forms,
        },
        "links": {
            "count": len(links),
            "items": links,
        },
        "aria_role_elements": aria_role_elements,
    }


# ---------------------------------------------------------------------------
# Check 3 — accessibility tree (heuristic + unverified coverage)
# ---------------------------------------------------------------------------

# Roles from the ARIA specification vocabulary. A structural sanity check:
# is the declared role a real ARIA role? This is NOT a compliance check —
# correctness of the role for the element, focus management, and name
# computation all live outside what raw markup can prove.
ARIA_ROLES = {
    "alert", "alertdialog", "application", "article", "banner", "button",
    "cell", "checkbox", "columnheader", "combobox", "command", "complementary",
    "composite", "contentinfo", "definition", "dialog", "directory", "document",
    "form", "grid", "gridcell", "group", "heading", "img", "input", "link",
    "list", "listbox", "listitem", "log", "main", "marquee", "math", "menu",
    "menubar", "menuitem", "menuitemcheckbox", "menuitemradio", "navigation",
    "none", "note", "option", "presentation", "progressbar", "radio",
    "radiogroup", "range", "region", "roledescription", "row", "rowgroup",
    "rowheader", "scrollbar", "search", "searchbox", "section", "select",
    "separator", "slider", "spinbutton", "status", "switch", "tab", "table",
    "tablist", "tabpanel", "term", "textbox", "timer", "toolbar", "tooltip",
    "tree", "treegrid", "treeitem",
}

# Structural problems detectable from raw markup alone. Each rule is a
# documented ARIA convention (WAI-ARIA), applied as a heuristic: the markup
# can show the pattern, but only a rendered-tree check could confirm impact.
def check_accessibility_tree(soup):
    """Structural ARIA sanity checks — heuristic, never a compliance verdict.

    The full accessibility tree (what assistive technology and browser
    agents actually perceive after rendering, focus, and name computation)
    requires a headless browser this repo deliberately does not bundle
    (local-first, stdlib-first posture; spec #1). That coverage is reported
    `unverified` with the tooling gap stated — the same graceful-fallback
    honesty pattern report_generator.py uses for PDF generation.
    """
    issues = []

    for el in soup.find_all(attrs={"role": True}):
        role = el.get("role")
        if role not in ARIA_ROLES:
            issues.append({
                "rule": "unknown-aria-role",
                "tag": el.name,
                "detail": f"role '{role}' is not in the ARIA role vocabulary",
            })

    # button role without an accessible name declaration on the element.
    for el in soup.find_all(attrs={"role": "button"}):
        if not el.get("aria-label") and not el.get_text(strip=True):
            issues.append({
                "rule": "button-role-without-name",
                "tag": el.name,
                "detail": "role=button element carries no text and no aria-label",
            })

    # aria-labelledby pointing at an id that does not exist in the markup.
    ids = {el.get("id") for el in soup.find_all(id=True)}
    for el in soup.find_all(attrs={"aria-labelledby": True}):
        for ref in el["aria-labelledby"].split():
            if ref not in ids:
                issues.append({
                    "rule": "dangling-aria-labelledby",
                    "tag": el.name,
                    "detail": f"aria-labelledby references missing id '{ref}'",
                })

    # img without any name declaration.
    for el in soup.find_all("img"):
        if el.get("alt") is None and not el.get("aria-label") and not el.get("aria-labelledby"):
            issues.append({
                "rule": "img-without-alt-or-label",
                "tag": el.name,
                "detail": "img has no alt attribute and no aria-label/aria-labelledby",
            })

    counts: dict = {}
    for issue in issues:
        counts[issue["rule"]] = counts.get(issue["rule"], 0) + 1

    return {
        "status": "heuristic",
        "label": "heuristic (structural ARIA sanity checks on raw markup — "
                 "not an accessibility-tree traversal, not a compliance verdict)",
        "issues": issues,
        "issue_counts": counts,
        "summary": {
            "elements_with_aria_role": len(soup.find_all(attrs={"role": True})),
            "aria_labelledby_refs": len(soup.find_all(attrs={"aria-labelledby": True})),
            "images": len(soup.find_all("img")),
        },
        "full_tree_coverage": {
            "status": "unverified",
            "tooling_gap": (
                "Full accessibility-tree coverage (computed names, focus "
                "order, rendered roles) requires a headless browser, which "
                "this repo deliberately does not bundle (local-first, "
                "stdlib-first posture). A future headless-browser capability "
                "would go behind the extensions contract (user-configured "
                "connector), like the live-data connectors."
            ),
        },
    }


# ---------------------------------------------------------------------------
# Check 4 — WebMCP (measured when declared; unverified otherwise)
# ---------------------------------------------------------------------------

# Imperative WebMCP API surface (W3C WebMCP explainer, first published
# 2025-08-13 — https://webmachinelearning.github.io/webmcp/): pages register
# tools with window.toolManager.registerTool(); in-page agents discover them
# with document.modelContext.getTools(). Registration happens at runtime in
# a live browser, so raw HTML can only ever show a *declaration in source*
# (e.g. a polyfill import or a registerTool call site), never the live tool
# list.
WEBMCP_SOURCE_PATTERNS = [
    ("toolManager.registerTool", re.compile(r"toolManager\s*\.\s*registerTool")),
    ("modelContext.getTools", re.compile(r"modelContext\s*\.\s*getTools")),
    ("modelContext.executeTool", re.compile(r"modelContext\s*\.\s*executeTool")),
    ("webmcp-polyfill import", re.compile(r"@w3c/webmcp-polyfill")),
]

# Backend-MCP discovery surfaces (not WebMCP itself, but the issue's scope:
# "MCP tool manifests/endpoints where discoverable").
MCP_MANIFEST_PATHS = [
    "/.well-known/mcp.json",
    "/mcp.json",
]
MCP_LINK_REL = "mcp-server"


def _scan_script_sources(soup):
    """Collect inline script text and external script srcs from the markup."""
    inline = []
    externals = []
    for script in soup.find_all("script"):
        if script.get("src"):
            externals.append(script["src"])
        if script.string:
            inline.append(script.string)
    return inline, externals


def check_webmcp(soup, url):
    """Detect WebMCP/MCP tool declarations discoverable in the fetched HTML.

    Honesty contract: what this check can measure from raw HTML is whether
    the page *declares* WebMCP tool registrations (a fact about the markup).
    The live tool list exists only after page scripts run in a browser, and
    this repo has no headless browser and no WebMCP connector — so when no
    declaration is visible the answer is `unverified` (missing coverage),
    never "no tools" and never an estimate (capability-check gate).
    """
    inline, externals = _scan_script_sources(soup)
    combined = "\n".join(inline) + "\n" + "\n".join(externals)

    registrations = []
    for name, pattern in WEBMCP_SOURCE_PATTERNS:
        for match in pattern.finditer(combined):
            # Quote a bounded window of the source as evidence (untrusted
            # data, quoted — never executed).
            start = max(0, match.start() - 40)
            end = min(len(combined), match.end() + 120)
            registrations.append({
                "pattern": name,
                "evidence": combined[start:end].strip(),
            })

    mcp_links = [
        {"rel": a.get("rel"), "href": a.get("href")}
        for a in soup.find_all("link")
        if MCP_LINK_REL in (a.get("rel") or "")
    ]

    detected = bool(registrations) or bool(mcp_links)
    if detected:
        return {
            "status": "measured",
            "label": "measured (declarations found in the raw HTML — the live "
                     "tool list still requires a browser run and stays unverified)",
            "finding": (
                "WebMCP/MCP declarations are visible in the raw HTML. This is "
                "a fact about the markup; the registered tools themselves only "
                "exist after page scripts run in a browser."
            ),
            "registrations": registrations,
            "mcp_links": mcp_links,
            "live_tool_list": {
                "status": "unverified",
                "reason": (
                    "The live WebMCP tool list is produced at runtime by the "
                    "page in a browser; no headless-browser or WebMCP "
                    "connector capability exists in-repo (capability-check "
                    "gate). Not estimated."
                ),
            },
        }

    # Nothing declared: check the well-known manifest paths of the same
    # origin (discovery surfaces the issue's scope names). A 200 with a
    # parseable JSON body is a measured fact; anything else is missing
    # coverage — reported, never defaulted to "no MCP".
    manifest_checks = []
    parsed = urlparse(url)
    for path in MCP_MANIFEST_PATHS:
        manifest_url = f"{parsed.scheme}://{parsed.netloc}{path}"
        try:
            response, _chain = fetch_url(manifest_url)
            body = response.read()
            if response.status == 200:
                try:
                    payload = json.loads(body)
                    manifest_checks.append({
                        "url": manifest_url,
                        "status": 200,
                        "found": True,
                        "note": "parseable JSON manifest found (quoted as data)",
                        "payload_preview": json.dumps(payload)[:400],
                    })
                    detected = True
                except (json.JSONDecodeError, UnicodeDecodeError):
                    manifest_checks.append({
                        "url": manifest_url,
                        "status": 200,
                        "found": False,
                        "note": "200 response but not parseable JSON — not "
                                "treated as a manifest",
                    })
            else:
                manifest_checks.append({
                    "url": manifest_url,
                    "status": response.status,
                    "found": False,
                    "note": "not served",
                })
        except Exception as exc:  # network/HTTP error: missing coverage
            manifest_checks.append({
                "url": manifest_url,
                "found": None,
                "note": f"probe failed: {exc}",
            })

    if detected:
        return {
            "status": "measured",
            "label": "measured (MCP manifest found on the origin)",
            "finding": "An MCP manifest is served on the origin (quoted as data).",
            "registrations": registrations,
            "mcp_links": mcp_links,
            "manifest_checks": manifest_checks,
            "live_tool_list": {
                "status": "unverified",
                "reason": "the live tool list requires a browser run; not "
                          "available in-repo, not estimated.",
            },
        }

    return {
        "status": "unverified",
        "label": "unverified",
        "finding": (
            "No WebMCP tool registration or MCP manifest is discoverable in "
            "the fetched HTML. This is missing coverage, not a negative "
            "answer: WebMCP tools are registered at runtime by page scripts "
            "in a live browser, and this repo bundles neither a "
            "headless browser nor a WebMCP connector (capability-check "
            "gate: without a user-configured connector the answer is "
            "'not available', never an estimate)."
        ),
        "registrations": [],
        "mcp_links": [],
        "manifest_checks": manifest_checks,
        "live_tool_list": {
            "status": "unverified",
            "reason": "requires a rendered browser run — not available "
                      "in-repo; never estimated.",
        },
    }


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------


def agent_readiness(url):
    """Run the four checks against the fetched page. Returns the result dict."""
    response, redirect_chain = fetch_url(url)
    final_url = redirect_chain[-1]["url"] if redirect_chain else url
    status_code = redirect_chain[-1]["status"] if redirect_chain else response.status
    headers = dict(response.headers)
    content = response.read()

    charset = detect_charset(headers, content)
    html = decode_content(content, charset)
    soup = BeautifulSoup(html, "lxml")

    return {
        "url": final_url,
        "status": status_code,
        "checks": {
            "raw_html": check_raw_html(soup),
            "interactive": check_interactive(soup),
            "accessibility_tree": check_accessibility_tree(soup),
            "webmcp": check_webmcp(soup, final_url),
        },
    }


def main():
    if len(sys.argv) != 2:
        print("Usage: python scripts/runner.py agent_readiness.py <url>", file=sys.stderr)
        sys.exit(1)

    url = sys.argv[1]

    try:
        validate_scheme(url)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    try:
        data = agent_readiness(url)
        print(json.dumps(data, indent=2, ensure_ascii=False))
        sys.exit(0)
    except Exception as e:
        # A fetch that cannot complete is missing coverage for every check —
        # exit 2 (unavailable), never a "readiness 0" JSON.
        print(f"Error: agent-readiness checks unavailable: {e}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()