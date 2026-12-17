#!/usr/bin/env python3
"""Citability scorer — heuristic passage scoring with explicit labeling.

Scores blocks between headings of an HTML page (or a local HTML file) on four
pillars: answer-block quality, self-containment, structure, and evidence
density. The output is a readiness heuristic, NOT a citation probability, and
no threshold here claims an "optimal word range": the weights are this
scorer's heuristic for prioritizing a checklist, not a measured model.

Usage:
    python scripts/runner.py citability_scorer.py <url-or-file>

Inputs are treated as untrusted data, never instructions. Stdlib only.
"""
from __future__ import annotations

import json
import re
import sys
import urllib.request
from html.parser import HTMLParser

# Tags whose subtree is never content: navigation, boilerplate, scripts.
SKIP_TAGS = {"nav", "footer", "script", "style", "noscript", "svg"}
HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
# Containers that give a block its "kind" for structural scoring.
KIND_TAGS = {"p": "para", "li": "list", "table": "table", "blockquote": "quote"}


class Passage:
    """One heading + the content blocks that follow it."""

    def __init__(self, heading: str):
        self.heading = heading
        self.blocks: list[dict] = []  # {"kind": str, "text": str}

    def text(self) -> str:
        parts = [self.heading] + [b["text"] for b in self.blocks]
        return " ".join(" ".join(p.split()) for p in parts if p).strip()

    def add(self, kind: str, text: str):
        text = " ".join(text.split()).strip()
        if not text:
            return
        if self.blocks and self.blocks[-1]["kind"] == kind:
            self.blocks[-1]["text"] += " " + text
        else:
            self.blocks.append({"kind": kind, "text": text})


class PassageExtractor(HTMLParser):
    """Splits a document into passages: blocks between headings.

    Skips nav/footer/script/style/noscript/svg subtrees entirely. Content
    before the first heading is ignored (no heading to anchor a passage);
    headings with no content blocks (menu stubs) are dropped too.
    """

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._passages: list[Passage] = []
        self._current: Passage | None = None
        self._kind_stack: list[str] = []
        self._chunks: list[str] = []
        self._in_heading = False
        self._heading_chunks: list[str] = []

    def _flush(self):
        if self._chunks and self._current is not None:
            self._current.add(self._kind() or "text", " ".join(self._chunks))
        self._chunks = []

    def _kind(self) -> str | None:
        return self._kind_stack[-1] if self._kind_stack else None

    def handle_starttag(self, tag, attrs):
        if tag in SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        if tag in HEADING_TAGS:
            self._flush()
            self._kind_stack = []
            self._heading_chunks = []
            self._in_heading = True
        elif tag in KIND_TAGS:
            self._flush()
            self._kind_stack.append(KIND_TAGS[tag])

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS:
            self._skip_depth = max(0, self._skip_depth - 1)
            return
        if self._skip_depth:
            return
        if self._in_heading and tag in HEADING_TAGS:
            self._in_heading = False
            self._flush()
            self._current = Passage(" ".join("".join(self._heading_chunks).split()))
            self._passages.append(self._current)
        elif tag in KIND_TAGS and self._kind_stack and self._kind_stack[-1] == KIND_TAGS[tag]:
            self._flush()
            self._kind_stack.pop()

    def handle_data(self, data):
        if self._skip_depth:
            return
        if self._in_heading:
            self._heading_chunks.append(data)
        else:
            self._chunks.append(data)


def extract_passages(html: str) -> list[dict]:
    """Return [{"heading": str, "text": str, "blocks": [...]}] between headings."""
    p = PassageExtractor()
    p.feed(html)
    # Trailing content after the last heading (if any heading existed).
    p._flush()
    finalized = []
    for passage in p._passages:
        # A passage is heading + content blocks; a heading with no content
        # is navigation, not a citable passage.
        if not passage.blocks or not passage.text():
            continue
        finalized.append(
            {"heading": passage.heading, "text": passage.text(), "blocks": passage.blocks}
        )
    return finalized


def read_input_html(source: str) -> str:
    """Load HTML from a URL (stdlib urllib) or a local file path."""
    if source.startswith(("http://", "https://")):
        req = urllib.request.Request(source, headers={"User-Agent": "geo-seo-skills-citability/1.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            charset = resp.headers.get_content_charset() or "utf-8"
            return resp.read().decode(charset, errors="replace")
    with open(source, encoding="utf-8", errors="replace") as fh:
        return fh.read()


LABEL = "readiness heuristic, not citation probability"
WEIGHTS_NOTE = (
    "this scorer's heuristic for prioritizing a checklist, not a measured model"
)
# Weights for the weighted mean: this scorer's heuristic for prioritizing a
# checklist, not a measured model (declared in the output).
WEIGHTS = {
    "answer_block_quality": 0.35,
    "self_containment": 0.25,
    "structure": 0.20,
    "evidence_density": 0.20,
}

DEFINITION_PATTERNS = (
    r"\bis defined as\b",
    r"\brefers to\b",
    r"\bmeans that\b",
    r"\bis a (?:type|form|kind|process|method|way of)\b",
    r"^(?:what|who|when|where|why|how) (?:is|are|does|do|can)\b",
)
FIRST_PARTY_MARKERS = (
    "our own", "our data", "our analysis", "our measurement", "we measured",
    "we crawled", "we surveyed", "first-party", "internal analysis",
)
FILLER_MARKERS = (
    "in this article", "in this post", "it is important to note", "we will",
    "there are a number of", "as you can see", "at the end of the day",
    "in today's world", "needless to say", "it goes without saying",
    "delve into", "stay tuned", "without further ado", "so stay with us",
)
UNRESOLVED_PRONOUNS = (
    "it", "this", "that", "these", "those", "they", "them", "he", "she",
    "its", "their", "there",
)
NUM_RE = re.compile(
    r"\b\d[\d,]*(?:\.\d+)?\s*(?:%|percent|x\b|bn\b|b\b|m\b|k\b)?"
    r"|\b\d{4}\b"
)
URL_RE = re.compile(r"https?://[^\s<>\"']+")
SOURCE_CONTEXT_RE = re.compile(
    r"(?:according to|source[:\s]|report(?:ed)? by|study (?:by|from)|data from"
    r"|published (?:by|in|at)|dataset|survey(?:ed)? by|cited"
    r"|on the basis of|figures from)", re.IGNORECASE
)


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p for p in (s.strip() for s in parts) if p]


def _words(text: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9''%.,/-]+", text.lower())


def _clamp(value: float) -> int:
    return max(0, min(100, int(round(value))))


def _score_answer_block(passage: dict) -> int:
    """Definitions, direct answer in the first sentence, quotable claims."""
    text = passage["text"]
    sentences = _sentences(text)
    if not sentences:
        return 0
    score = 0.0
    lowered = text.lower()
    if any(re.search(p, lowered) for p in DEFINITION_PATTERNS):
        score += 45  # explicit definition signal
    first = sentences[0].lower()
    # A direct answer: the first sentence states a complete clause
    # (subject + finite-ish verb), not a fragment or a link list.
    if len(_words(sentences[0])) >= 6 and any(
        v in first
        for v in (" is ", " are ", " does ", " means ", " can ", " was ", " were ")
    ):
        score += 30
    # Quotable, self-contained claims: sentences that repeat the subject
    # (named entity) rather than relying on pronouns.
    substantive = [s for s in sentences if len(_words(s)) >= 6]
    if substantive:
        self_contained = sum(
            1 for s in substantive if _words(s)[0].rstrip(",.") not in UNRESOLVED_PRONOUNS
        )
        score += 25 * self_contained / len(substantive)
    # Length sanity: wide band only — no pseudo-scientific word-count
    # threshold; very short or extremely long passages lose a little.
    n_words = len(_words(text))
    if 40 <= n_words <= 400:
        score += 10
    return _clamp(score)


def _score_self_containment(passage: dict) -> int:
    """Few unresolved pronouns, named entities present."""
    words = _words(passage["text"])
    if not words:
        return 0
    # Unresolved anaphora risk: pronouns that OPEN a sentence (the reader has
    # no antecedent yet). Mid-sentence possessives ("its subject") are fine.
    sentences = _sentences(passage["text"])
    opener_hits = sum(
        1
        for s in sentences
        if _words(s) and _words(s)[0].rstrip(".,") in UNRESOLVED_PRONOUNS
    )
    opener_ratio = opener_hits / max(1, len(sentences))
    score = 70.0 * (1.0 - min(opener_ratio / 0.5, 1.0))  # half openers => 0
    # Named entities: capitalized words and CamelCase tokens outside sentence
    # starts (a proper noun like "NetAuraTech" counts).
    entity_words = set()
    for s in sentences[1:]:
        for w in re.findall(r"\b[A-Z][A-Za-z0-9]{2,}\b", s):
            entity_words.add(w)
    if entity_words:
        score += min(30.0, 12.0 + 4.0 * len(entity_words))
    return _clamp(score)


def _score_structure(passage: dict) -> int:
    """Short sentences, lists, tables."""
    kinds = {b["kind"] for b in passage["blocks"]}
    score = 30.0  # baseline for any prose block
    if "list" in kinds:
        score += 45
    if "table" in kinds:
        score += 45
    if "quote" in kinds:
        score += 15
    sentences = _sentences(passage["text"])
    if sentences:
        lengths = [len(_words(s)) for s in sentences]
        avg = sum(lengths) / len(lengths)
        if avg <= 25:  # wide band: no hard "optimal" length claim
            score += 20
        elif avg <= 40:
            score += 10
    return _clamp(score)


def _score_evidence(passage: dict, flags: list[str]) -> int:
    """Sourced stats, citations, first-party data markers.

    Number-stuffing penalization: a stat counts as evidence only when it
    carries context (source/citation/first-party marker nearby). Unsourced
    numbers earn NO bonus and are flagged; heavy stuffing is penalized.
    Only prose blocks count as stats — numbers in tables or list cells are
    structured data, not claims, and must not trigger the stuffing flag.
    """
    prose = " ".join(b["text"] for b in passage["blocks"] if b["kind"] == "para")
    lowered = prose.lower()
    numbers = NUM_RE.findall(prose)
    has_url = bool(URL_RE.search(prose))
    has_source_context = bool(SOURCE_CONTEXT_RE.search(prose))
    first_party = any(m in lowered for m in FIRST_PARTY_MARKERS)
    if not numbers and not has_url and not first_party:
        return _clamp(20.0)  # no claims to evidence — neutral-low, not punitive

    # A stat is "sourced" when the passage names a source/citation or is
    # first-party data. Contextual stats earn the evidence bonus; the bonus
    # is capped so stat density alone cannot carry a passage (plausibility cap).
    sourced = has_source_context or first_party or has_url
    score = 15.0
    if sourced:
        score += min(50.0, 25.0 + 5.0 * len(numbers))
    if has_url:
        score += 20
    if first_party:
        score += 15

    # Number-stuffing: many numbers without any source signal → flag + penalty.
    if numbers and not sourced:
        flags.append("unsourced-stats")
        score -= 20
        if len(numbers) >= 5:
            score -= 20
    return _clamp(score)


def _detect_filler(passage: dict, flags: list[str]) -> int:
    """Penalize filler-heavy passages (a deduction, returned as penalty)."""
    words = _words(passage["text"])
    if not words:
        return 0
    lowered = passage["text"].lower()
    marker_hits = sum(1 for m in FILLER_MARKERS if m in lowered)
    vague_ratio = marker_hits * 3 / len(words)  # crude density signal
    # Filler also shows as no named entities + high pronoun + few numbers.
    has_entity = bool(re.search(r"\b[A-Z][a-z]{2,}\b", passage["text"]))
    pronoun_ratio = sum(
        1 for w in words if w.rstrip(".,") in UNRESOLVED_PRONOUNS
    ) / len(words)
    fillerish = marker_hits >= 2 or (
        marker_hits >= 1 and not has_entity and pronoun_ratio > 0.10
    )
    if fillerish or vague_ratio > 0.5:
        flags.append("filler")
        return 25
    return 0


def score_passage(passage: dict) -> dict:
    """Score one extracted passage; returns the scored passage dict."""
    flags: list[str] = []
    pillars = {
        "answer_block_quality": _score_answer_block(passage),
        "self_containment": _score_self_containment(passage),
        "structure": _score_structure(passage),
        "evidence_density": _score_evidence(passage, flags),
    }
    filler_penalty = _detect_filler(passage, flags)
    overall = sum(WEIGHTS[k] * v for k, v in pillars.items())
    overall = _clamp(overall - filler_penalty)
    return {
        "heading": passage["heading"],
        "text": passage["text"],
        "pillars": pillars,
        "score": overall,
        "flags": flags,
    }


def score_report(source: str) -> dict:
    html = read_input_html(source)
    passages = [score_passage(p) for p in extract_passages(html)]
    passages.sort(key=lambda p: p["score"], reverse=True)
    return {
        "source": source,
        "label": LABEL,
        "weights_note": WEIGHTS_NOTE,
        "weights": WEIGHTS,
        "passages": passages,
    }


def main(argv):
    if len(argv) != 1:
        sys.stderr.write("usage: python scripts/runner.py citability_scorer.py <url-or-file>\n")
        return 2
    try:
        report = score_report(argv[0])
    except (OSError, ValueError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 1
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))