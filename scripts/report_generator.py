#!/usr/bin/env python3
"""report_generator.py — PDF + HTML generation for client-ready audit reports.

Takes the Markdown report produced by render_report.py (#4) and generates:

1. A styled HTML file with inline CSS: color-coded scores (green/blue/amber/
   orange/red bands), callout blocks for critical/high findings, a cover page
   (navy gradient, score badge or "score omitted" badge, metadata), and a page
   break per section.
2. A PDF when pandoc and headless Chrome are both available: Markdown -> HTML
   (pandoc) -> print-to-pdf (headless Chrome --print-to-pdf).

Graceful fallback (spec #1): when pandoc or Chrome are absent, the generator
emits only the styled HTML and prints a clear message — "PDF generation
requires pandoc + Chrome". There is no hard external dependency: the HTML
path runs on the Python standard library alone.

Usage:
    python scripts/runner.py report_generator.py <report.md> [--out-dir DIR]
                                                  [--no-pdf] [--title TEXT]

Output files (named after the Markdown report, extension swapped):
    <report-stem>.html          — always written
    <report-stem>.pdf           — when pandoc + headless Chrome are available

Honesty contract (spec #1, "Scoring contract"):
  * The overall geo score may be OMITTED from the report (required checks
    unverified). The generator never estimates it: the cover page then shows
    a neutral "score omitted" badge, and the report section keeps its
    original omission text.
  * Every score is a labeled heuristic — the cover and footer carry that
    label.

Stdlib only. External tools (pandoc, Chrome/Chromium) are probed with
shutil.which and used only when present; see docs/INSTALLATION.md for how to
install them.
"""

from __future__ import annotations

import argparse
import html
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    from _honesty import score_omission
except ImportError:  # imported as part of the `scripts` package
    from scripts._honesty import score_omission

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = REPO_ROOT / "templates" / "report"

# Chrome/Chromium executables probed, in order of preference.
CHROME_CANDIDATES = (
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
    "chrome",
)

# ---------------------------------------------------------------------------
# Markdown report parsing (stdlib only)
# ---------------------------------------------------------------------------

SCORE_RE = re.compile(r"\*\*\s*(\d{1,3})\s*/\s*100\s*\*\*")
OMITTED_RE = re.compile(r"\*\*Omitted\*\*", re.IGNORECASE)
H1_RE = re.compile(r"^#\s+(.*)$", re.MULTILINE)
DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")


def extract_metadata(markdown: str) -> dict:
    """Extract the report metadata from the rendered Markdown.

    Returns a dict with keys: brand, domain, date, geo_score (int or None),
    score_omitted (bool), title.

    The geo score is read from the "## Overall score" section only — that is
    the section the renderer controls, so a stray number elsewhere in the
    report can never leak into the cover badge. When the section says the
    score is omitted (honesty contract), geo_score is None and score_omitted
    is True.
    """
    title = "Audit Report"
    h1 = H1_RE.search(markdown)
    if h1:
        title = h1.group(1).strip()

    domain = title
    if domain.lower().startswith("audit report"):
        domain = domain[len("Audit report") :].lstrip(" :–-")
    if not domain:
        domain = "unknown"

    date_match = DATE_RE.search(markdown)
    date = date_match.group(1) if date_match else "unknown"

    # Overall score: only the "## Overall score" section counts.
    geo_score = None
    score_omitted = False
    sections = re.split(r"^##\s+", markdown, flags=re.MULTILINE)
    for section in sections[1:]:
        name = section.split("\n", 1)[0].strip().lower()
        if name != "overall score":
            continue
        body = section.split("\n", 1)[1] if "\n" in section else ""
        if OMITTED_RE.search(body):
            score_omitted = True
        else:
            score_match = SCORE_RE.search(body)
            if score_match:
                geo_score = int(score_match.group(1))
        break
    # No score anywhere and no explicit omission: still treat the score as
    # absent (never estimated) — the cover shows the "score omitted" badge.

    return {
        "brand": "geo-seo-skills",
        "domain": domain.strip() or "unknown",
        "date": date,
        "geo_score": geo_score,
        "score_omitted": score_omitted or geo_score is None,
        "title": title,
    }


def split_sections(markdown: str) -> list:
    """Split the Markdown report into (heading, body) sections.

    The part before the first H2 is the preamble (title, date line, score
    note) and is kept as a heading-less section so nothing is lost. Each
    H2 section is one report section; its body is rendered as a block and
    gets a page break in the HTML/PDF output.
    """
    parts = re.split(r"^(##\s+.*)$", markdown, flags=re.MULTILINE)
    sections = []
    preamble = parts[0].strip()
    if preamble:
        sections.append((None, preamble))
    i = 1
    while i < len(parts):
        heading = parts[i].lstrip("#").strip()
        body = parts[i + 1].strip() if i + 1 < len(parts) else ""
        sections.append((heading, body))
        i += 2
    return sections


# ---------------------------------------------------------------------------
# Minimal Markdown -> HTML rendering (stdlib only; enough for the report)
# ---------------------------------------------------------------------------


def _inline(text: str) -> str:
    """Render inline Markdown (bold, italic, code, links) to escaped HTML."""
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(
        r"\[([^\]]+)\]\((https?://[^\s)]+)\)",
        r'<a href="\2">\1</a>',
        text,
    )
    # Emphasis last: after bold/code/links consumed their asterisks, a
    # single *...* pair is italic. The underscore form only matches when the
    # delimiters are not glued to word characters (never inside snake_case).
    text = re.sub(r"\*(?!\s)(.+?)(?<!\s)\*", r"<em>\1</em>", text)
    text = re.sub(r"(?<!\w)_(?!\s)(.+?)(?<!\s)_(?!\w)", r"<em>\1</em>", text)
    return text


def _is_table_separator(line: str) -> bool:
    stripped = line.strip()
    return bool(re.match(r"^\|?\s*:?-{3,}", stripped)) and set(stripped) <= set(
        "|-: "
    )


def _table_rows(block: list) -> list:
    """Split a table block into header row and body rows (list of cell lists)."""
    rows = []
    for line in block:
        stripped = line.strip().strip("|")
        if _is_table_separator(line):
            continue
        cells = [c.strip() for c in stripped.split("|")]
        rows.append(cells)
    return rows


def markdown_to_html_body(markdown: str) -> str:
    """Render Markdown (the report subset) to an HTML fragment.

    Supported: headings (#..######), tables, unordered/ordered lists,
    blockquote, bold/italic/code/links, horizontal rules, paragraphs.
    """
    lines = markdown.split("\n")
    out = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # Fenced code block (rare in reports, but cheap to support).
        if stripped.startswith("```"):
            i += 1
            code_lines = []
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(html.escape(lines[i], quote=False))
                i += 1
            i += 1  # skip closing fence
            out.append("<pre><code>" + "\n".join(code_lines) + "</code></pre>")
            continue

        # Heading.
        heading = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if heading:
            level = len(heading.group(1))
            out.append(f"<h{level}>{_inline(heading.group(2))}</h{level}>")
            i += 1
            continue

        # Horizontal rule.
        if re.match(r"^(-{3,}|\*{3,}|_{3,})$", stripped):
            out.append("<hr>")
            i += 1
            continue

        # Table: a header line, a separator line, then body lines.
        if "|" in stripped and i + 1 < n and _is_table_separator(lines[i + 1]):
            table_block = [line]
            i += 1
            while i < n and "|" in lines[i]:
                table_block.append(lines[i])
                i += 1
            rows = _table_rows(table_block)
            if rows:
                header = rows[0]
                body = rows[1:]
                out.append("<table>")
                out.append("<thead><tr>" + "".join(f"<th>{_inline(c)}</th>" for c in header) + "</tr></thead>")
                out.append("<tbody>")
                for row in body:
                    out.append(
                        "<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in row) + "</tr>"
                    )
                out.append("</tbody></table>")
            continue

        # Lists (unordered or ordered), one level deep.
        list_match = re.match(r"^(\s*)([-*+]|\d+\.)\s+(.*)$", line)
        if list_match:
            ordered = list_match.group(2)[0].isdigit()
            tag = "ol" if ordered else "ul"
            items = []
            while i < n:
                item = re.match(r"^(\s*)([-*+]|\d+\.)\s+(.*)$", lines[i])
                if not item:
                    break
                items.append(f"<li>{_inline(item.group(3))}</li>")
                i += 1
            out.append(f"<{tag}>" + "".join(items) + f"</{tag}>")
            continue

        # Blockquote.
        if stripped.startswith(">"):
            quote_lines = []
            while i < n and lines[i].strip().startswith(">"):
                quote_lines.append(_inline(lines[i].strip().lstrip(">").strip()))
                i += 1
            out.append("<blockquote>" + " ".join(quote_lines) + "</blockquote>")
            continue

        # Paragraph: consecutive non-empty, non-special lines.
        para = [stripped]
        i += 1
        while i < n:
            nxt = lines[i].strip()
            if (
                not nxt
                or re.match(r"^#{1,6}\s", nxt)
                or re.match(r"^(-{3,}|\*{3,}|_{3,})$", nxt)
                or re.match(r"^(\s*)([-*+]|\d+\.)\s", lines[i])
                or nxt.startswith(">")
                or nxt.startswith("```")
                or ("|" in nxt and i + 1 < n and _is_table_separator(lines[i + 1]))
            ):
                break
            para.append(nxt)
            i += 1
        out.append("<p>" + _inline(" ".join(para)) + "</p>")

    return "\n".join(out)


# ---------------------------------------------------------------------------
# Score color bands (green / blue / amber / orange / red)
# ---------------------------------------------------------------------------

# Bands are a presentation choice for a labeled heuristic — they color the
# number, they never rename or re-grade it.
SCORE_BANDS = (
    (90, "green"),
    (75, "blue"),
    (60, "amber"),
    (40, "orange"),
    (0, "red"),
)


def score_band(score: int) -> str:
    """Map a 0-100 score to its color band name."""
    for threshold, band in SCORE_BANDS:
        if score >= threshold:
            return band
    return "red"


def classify_severity(heading: str) -> str:
    """Return the severity of a heading ('critical'|'high'|'medium'|'low')."""
    lowered = heading.strip().lower()
    for severity in ("critical", "high", "medium", "low"):
        if severity in lowered:
            return severity
    return ""


def render_findings_body(body: str) -> str:
    """Render a findings section body with callout blocks per finding.

    The report groups findings under H3 severity headings ("### Critical",
    "### High", ...) and each finding is an H4 block ("#### F-001: ...").
    Every critical/high finding becomes its own callout block (bordered,
    severity-labeled); medium/low findings stay in the section flow.
    """
    # Split the body at H4 finding boundaries, tracking the active H3.
    parts = re.split(r"^(#{3,4}\s+.*)$", body, flags=re.MULTILINE)
    blocks = []
    active_severity = ""
    i = 0
    while i < len(parts):
        part = parts[i].strip()
        if part.startswith("### "):
            active_severity = classify_severity(part.lstrip("#").strip())
            blocks.append(markdown_to_html_body(part))
        elif part.startswith("#### "):
            # A finding block: this heading plus everything until the next
            # heading (parts[i + 1] is the next heading or end).
            chunk = part
            j = i + 1
            while j < len(parts) and not parts[j].strip().startswith("#"):
                chunk += "\n" + parts[j]
                j += 1
            severity = active_severity or classify_severity(chunk)
            chunk_html = markdown_to_html_body(chunk)
            if severity in ("critical", "high"):
                blocks.append(
                    f'<div class="callout callout-{severity}">\n'
                    f'<p class="callout-label callout-label-{severity}">'
                    f"{severity.capitalize()} finding</p>\n"
                    f"{chunk_html}\n"
                    f"</div>"
                )
            else:
                blocks.append(chunk_html)
            i = j
            continue
        elif part:
            blocks.append(markdown_to_html_body(part))
        i += 1
    return "\n".join(blocks)


# ---------------------------------------------------------------------------
# HTML assembly (templates + inline CSS)
# ---------------------------------------------------------------------------


def _load_template(name: str, default: str = "") -> str:
    """Load an editable template file from templates/report/ (or default)."""
    path = TEMPLATE_DIR / name
    if path.is_file():
        return path.read_text(encoding="utf-8")
    return default


def render_cover_html(metadata: dict) -> str:
    """Render the cover page from the editable cover template.

    The badge decision is the shared omission rule (scripts/_honesty.py,
    #73) applied to the metadata mapping: a missing geo_score is the same
    state as an omitted overall score — the badge says omitted, never a
    number, and never an estimate.
    """
    score, _reason = score_omission({"overall": metadata["geo_score"]})
    if score is None:
        badge_class = "score-badge score-badge-omitted"
        badge_value = "Score omitted"
        badge_note = (
            "Required checks were unverified — the overall score is never "
            "estimated. See the report for details."
        )
    else:
        badge_class = f"score-badge score-badge-{score_band(score)}"
        badge_value = f"{score}/100"
        badge_note = "Heuristic — a way of prioritizing a checklist."
    replacements = {
        "{{TITLE}}": html.escape(metadata["title"], quote=False),
        "{{BRAND}}": html.escape(metadata["brand"], quote=False),
        "{{DOMAIN}}": html.escape(metadata["domain"], quote=False),
        "{{DATE}}": html.escape(metadata["date"], quote=False),
        "{{BADGE_CLASS}}": badge_class,
        "{{BADGE_VALUE}}": html.escape(badge_value, quote=False),
        "{{BADGE_NOTE}}": html.escape(badge_note, quote=False),
    }
    template = _load_template(
        "cover.html",
        '<div class="cover">\n'
        '  <div class="cover-brand">{{BRAND}}</div>\n'
        '  <h1 class="cover-title">{{TITLE}}</h1>\n'
        '  <div class="cover-meta">\n'
        '    <div><span class="cover-label">Site</span> {{DOMAIN}}</div>\n'
        '    <div><span class="cover-label">Audit date</span> {{DATE}}</div>\n'
        '  </div>\n'
        '  <div class="{{BADGE_CLASS}}">\n'
        '    <div class="score-value">{{BADGE_VALUE}}</div>\n'
        '    <div class="score-note">{{BADGE_NOTE}}</div>\n'
        '  </div>\n'
        '</div>',
    )
    for placeholder, value in replacements.items():
        template = template.replace(placeholder, value)
    return template


def render_sections_html(markdown: str) -> str:
    """Render the report body: one <section> per H2, callouts for critical/high."""
    sections = split_sections(markdown)
    blocks = []
    for heading, body in sections:
        if heading is None:
            # Preamble (title + date + score nature): rendered as intro block.
            blocks.append(
                f'<div class="preamble">{markdown_to_html_body(body)}</div>'
            )
            continue
        severity = classify_severity(heading)
        section_classes = ["report-section"]
        heading_html = html.escape(heading, quote=False)
        if heading.lower().startswith("findings"):
            # Findings section: each finding block is classified against its
            # H3 severity heading, and the critical/high ones become callout
            # blocks (the section itself keeps the neutral styling).
            body_html = render_findings_body(body)
        else:
            if severity in ("critical", "high"):
                section_classes.append(f"callout callout-{severity}")
            elif severity:
                section_classes.append(f"severity-{severity}")
            body_html = markdown_to_html_body(body)
        blocks.append(
            f'<section class="{" ".join(section_classes)}">\n'
            f'<h2 class="section-title">{heading_html}</h2>\n'
            f"{body_html}\n"
            f"</section>"
        )
    return "\n".join(blocks)


def render_html(markdown: str, metadata: dict) -> str:
    """Assemble the full styled HTML document from the Markdown report."""
    css = _load_template(
        "report.css",
        "/* report.css missing — inline minimal fallback styles */\n"
        "body { font-family: sans-serif; margin: 2rem; }\n",
    )
    cover = render_cover_html(metadata)
    sections = render_sections_html(markdown)
    footer_text = _load_template(
        "footer.html",
        "<p>Scores are a heuristic for prioritizing a checklist — never a "
        "measured model or a citation probability.</p>",
    )
    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(metadata["title"], quote=False)}</title>
<style>
{css}
</style>
</head>
<body>
{cover}
<main class="report">
{sections}
</main>
<footer class="report-footer">
{footer_text}
</footer>
</body>
</html>
"""
    return doc


# ---------------------------------------------------------------------------
# PDF generation (pandoc -> HTML -> headless Chrome), graceful fallback
# ---------------------------------------------------------------------------


def find_chrome() -> str | None:
    """Return the first available Chrome/Chromium executable, or None."""
    for candidate in CHROME_CANDIDATES:
        path = shutil.which(candidate)
        if path:
            return path
    return None


def pdf_available() -> bool:
    """True when both pandoc and a Chrome/Chromium binary are available."""
    return shutil.which("pandoc") is not None and find_chrome() is not None


def pandoc_markdown_to_html(markdown: str) -> str | None:
    """Convert Markdown to standalone HTML via pandoc; None when unavailable.

    The PDF pipeline is Markdown -> HTML (pandoc) -> print-to-pdf (headless
    Chrome). pandoc's output carries its own default CSS, so the generated
    page is re-styled with the repo's report.css before printing.
    """
    if shutil.which("pandoc") is None:
        return None
    try:
        completed = subprocess.run(
            ["pandoc", "--from=markdown", "--to=html5", "--standalone"],
            input=markdown,
            capture_output=True,
            text=True,
            timeout=120,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout


def style_pandoc_html(pandoc_html: str, css: str) -> str:
    """Inject the repo's report CSS into a pandoc-generated HTML page."""
    if "<head>" in pandoc_html:
        return pandoc_html.replace("<head>", f"<head>\n<style>\n{css}\n</style>", 1)
    return f"<style>\n{css}\n</style>\n{pandoc_html}"


def chrome_print_to_pdf(html_path: Path, pdf_path: Path, chrome: str) -> bool:
    """Print an HTML file to PDF with headless Chrome; True on success.

    Tries the modern headless mode first, then the legacy one (older Chrome
    builds only know --headless).
    """
    for mode in ("--headless=new", "--headless"):
        cmd = [
            chrome,
            mode,
            "--disable-gpu",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--no-pdf-header-footer",
            f"--print-to-pdf={pdf_path}",
            html_path.as_uri(),
        ]
        try:
            completed = subprocess.run(
                cmd, capture_output=True, text=True, timeout=180
            )
        except (OSError, subprocess.SubprocessError):
            continue
        if completed.returncode == 0 and pdf_path.is_file():
            return True
    return False


def generate_pdf(markdown: str, pdf_path: Path) -> tuple[bool, str]:
    """Generate the PDF: Markdown -> HTML (pandoc) -> PDF (headless Chrome).

    Returns (ok, message). The styled HTML is produced in a temporary
    directory; the committed HTML deliverable is written separately by the
    caller (the stdlib-only path). When either tool is missing, the caller
    keeps the HTML-only fallback.
    """
    chrome = find_chrome()
    if chrome is None or shutil.which("pandoc") is None:
        return False, "PDF generation requires pandoc + Chrome"
    pandoc_html = pandoc_markdown_to_html(markdown)
    if pandoc_html is None:
        return False, "pandoc could not convert the Markdown report"
    css = _load_template(
        "report.css",
        "/* report.css missing — inline minimal fallback styles */\n"
        "body { font-family: sans-serif; margin: 2rem; }\n",
    )
    styled = style_pandoc_html(pandoc_html, css)
    with tempfile.TemporaryDirectory(prefix="report-pdf-") as tmpdir:
        html_path = Path(tmpdir) / "report.html"
        html_path.write_text(styled, encoding="utf-8")
        if not chrome_print_to_pdf(html_path, pdf_path, chrome):
            return False, "headless Chrome failed to print the HTML to PDF"
    return True, ""


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

USAGE = """usage: python scripts/runner.py report_generator.py <report.md> [--out-dir DIR] [--no-pdf] [--title TEXT]

Generate a styled HTML report (always) and a PDF (when pandoc + headless
Chrome are available) from a Markdown audit report.

options:
  <report.md>     path to the Markdown report (render_report.py output)
  --out-dir DIR   output directory (default: the report's own directory)
  --no-pdf        skip PDF generation even when pandoc + Chrome are available
  --title TEXT    override the report title (default: extracted from the H1)
"""


def main(argv: list) -> int:
    parser = argparse.ArgumentParser(
        prog="report_generator.py", add_help=False, usage=USAGE
    )
    parser.add_argument("report_md", help="path to the Markdown report")
    parser.add_argument("--out-dir", default=None, help="output directory")
    parser.add_argument("--no-pdf", action="store_true", help="skip PDF generation")
    parser.add_argument("--title", default=None, help="override the report title")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        # argparse prints its own usage; ours is clearer — reprint ours.
        if exc.code not in (0, None):
            sys.stderr.write(USAGE)
        return int(exc.code or 0)

    report_path = Path(args.report_md)
    if not report_path.is_file():
        sys.stderr.write(f"error: report not found: {report_path}\n")
        return 2

    try:
        markdown = report_path.read_text(encoding="utf-8")
    except OSError as exc:
        sys.stderr.write(f"error: cannot read report: {exc}\n")
        return 2

    metadata = extract_metadata(markdown)
    if args.title:
        metadata["title"] = args.title

    out_dir = Path(args.out_dir) if args.out_dir else report_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = report_path.stem
    html_path = out_dir / f"{stem}.html"
    pdf_path = out_dir / f"{stem}.pdf"

    # HTML is always generated (stdlib only — the no-dependency path).
    document = render_html(markdown, metadata)
    html_path.write_text(document, encoding="utf-8")
    print(f"HTML report written: {html_path}")

    # PDF: pandoc + headless Chrome when available, graceful fallback otherwise.
    if args.no_pdf:
        print("PDF generation skipped (--no-pdf).")
        return 0

    if not pdf_available():
        print("PDF generation requires pandoc + Chrome — styled HTML only.")
        return 0

    ok, message = generate_pdf(markdown, pdf_path)
    if not ok:
        print(f"PDF generation failed: {message} — styled HTML only.")
        return 0
    print(f"PDF report written: {pdf_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))