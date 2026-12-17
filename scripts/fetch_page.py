#!/usr/bin/env python3
"""
fetch_page.py — Fetch and extract metadata from a web page.

Usage:
    python scripts/runner.py fetch_page.py <url>

Extracts: title, meta (name + property), canonical, headings H1-H6,
internal/external links, images (src, alt, width, height, loading),
JSON-LD with @graph flattening, security headers, redirect chain,
SSR/SPA detection (measured before DOM decomposition), charset handling
(CJK-aware word counting, no mojibake), scheme validation (http/https only).

JSON output on stdout. Fixes vs geo-seo-claude: charset detection from
headers/content sniffing, CJK-aware word counting, scheme validation.
"""
import json
import re
import sys
import urllib.request
from urllib.parse import urlparse, urljoin
from urllib.request import Request
from urllib.error import HTTPError, URLError

from bs4 import BeautifulSoup
from charset_normalizer import from_bytes

# SSR/SPA detection: root div IDs that indicate client-side rendering
SPA_ROOT_IDS = ["app", "root", "__next", "__nuxt"]

# Text thresholds for SPA heuristic (measured before DOM decomposition)
SPA_TEXT_CHAR_LIMIT = 50
SPA_WORD_COUNT_LIMIT = 200

# CJK character ranges (Unicode)
CJK_RANGES = [
    (0x4E00, 0x9FFF),    # CJK Unified Ideographs
    (0x3400, 0x4DBF),    # CJK Extension A
    (0x20000, 0x2A6DF),  # CJK Extension B
    (0x2A700, 0x2B73F),  # CJK Extension C
    (0x2B740, 0x2B81F),  # CJK Extension D
    (0xF900, 0xFAFF),    # CJK Compatibility Ideographs
    (0x3040, 0x309F),    # Hiragana
    (0x30A0, 0x30FF),    # Katakana
    (0x31F0, 0x31FF),    # Katakana extensions
    (0xAC00, 0xD7AF),    # Hangul syllables
    (0x1100, 0x11FF),    # Hangul Jamo
    (0xA960, 0xA97F),    # Hangul Jamo Extended-A
    (0xD7B0, 0xD7FF),    # Hangul Jamo Extended-B
]


def is_cjk(char):
    """Return True if char is in a CJK Unicode range."""
    code = ord(char)
    return any(start <= code <= end for start, end in CJK_RANGES)


def count_words_cjk_aware(text):
    """
    Count words with CJK awareness: CJK chars count individually,
    non-CJK text splits on whitespace.
    """
    if not text:
        return 0
    
    # Split into runs of CJK and non-CJK
    runs = []
    current_run = []
    current_is_cjk = None
    
    for char in text:
        char_is_cjk = is_cjk(char)
        if char_is_cjk != current_is_cjk:
            if current_run:
                runs.append((current_is_cjk, "".join(current_run)))
            current_run = [char]
            current_is_cjk = char_is_cjk
        else:
            current_run.append(char)
    
    if current_run:
        runs.append((current_is_cjk, "".join(current_run)))
    
    # Count: CJK chars individually, non-CJK words split on whitespace
    word_count = 0
    for is_cjk_run, run_text in runs:
        if is_cjk_run:
            word_count += len(run_text)
        else:
            words = run_text.split()
            word_count += len(words)
    
    return word_count


def detect_charset(headers, content):
    """
    Detect charset from Content-Type header, fallback to content sniffing.
    Returns charset string or None.
    """
    # 1. Check Content-Type header for charset parameter
    content_type = headers.get("Content-Type", "").lower()
    if "charset=" in content_type:
        match = re.search(r'charset=["\']?([^;"\s]+)', content_type)
        if match:
            return match.group(1)
    
    # 2. Fallback: use charset-normalizer to sniff
    result = from_bytes(content)
    if result.best():
        return str(result.best().encoding)
    
    return None


def decode_content(content, charset):
    """
    Decode bytes to string using charset, with fallback to utf-8.
    """
    if charset:
        try:
            return content.decode(charset)
        except (UnicodeDecodeError, LookupError):
            pass
    
    # Fallback chain
    for fallback in ["utf-8", "latin-1"]:
        try:
            return content.decode(fallback)
        except UnicodeDecodeError:
            continue
    
    # Last resort: decode with replacement
    return content.decode("utf-8", errors="replace")


def extract_meta(soup):
    """Extract all meta tags: both name and property attributes."""
    meta_dict = {}
    for meta in soup.find_all("meta"):
        # name-based metas
        if meta.get("name"):
            meta_dict[f"name:{meta['name']}"] = meta.get("content", "")
        # property-based metas (OpenGraph, etc.)
        if meta.get("property"):
            meta_dict[f"property:{meta['property']}"] = meta.get("content", "")
        # charset
        if meta.get("charset"):
            meta_dict["charset"] = meta["charset"]
    
    return meta_dict


def extract_headings(soup):
    """Extract all headings H1-H6."""
    headings = {}
    for i in range(1, 7):
        heading_tags = soup.find_all(f"h{i}")
        if heading_tags:
            headings[f"h{i}"] = [tag.get_text(strip=True) for tag in heading_tags]
    
    return headings


def extract_links(soup, base_url):
    """Extract internal and external links."""
    parsed_base = urlparse(base_url)
    internal = []
    external = []
    
    for a in soup.find_all("a", href=True):
        href = a["href"]
        text = a.get_text(strip=True)
        
        # Skip anchors, javascript:, mailto:
        if href.startswith("#") or href.startswith("javascript:") or href.startswith("mailto:"):
            continue
        
        # Parse the link
        parsed_link = urlparse(href)
        
        # Relative links are internal
        if not parsed_link.scheme:
            internal.append({"href": href, "text": text})
        # Absolute links: check domain
        elif parsed_link.netloc == parsed_base.netloc:
            internal.append({"href": href, "text": text})
        else:
            external.append({"href": href, "text": text})
    
    return {"internal": internal, "external": external}


def extract_images(soup):
    """Extract images with src, alt, width, height, loading."""
    images = []
    for img in soup.find_all("img"):
        image_data = {
            "src": img.get("src", ""),
            "alt": img.get("alt", ""),
            "width": img.get("width"),
            "height": img.get("height"),
            "loading": img.get("loading"),
        }
        images.append(image_data)
    
    return images


def flatten_jsonld(data):
    """
    Flatten JSON-LD: expand @graph arrays so each entity becomes its own block.
    Handles lists and objects recursively.
    """
    if isinstance(data, list):
        result = []
        for item in data:
            result.extend(flatten_jsonld(item))
        return result
    
    if isinstance(data, dict):
        # If this is a @graph wrapper, expand it
        if "@graph" in data:
            result = []
            graph = data["@graph"]
            result.extend(flatten_jsonld(graph))
            return result
        
        # Otherwise, return as-is (each entity already has @type)
        return [data]
    
    return [data]


def extract_jsonld(soup):
    """Extract all JSON-LD blocks and flatten @graph."""
    jsonld_blocks = []
    
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            content = script.string
            if content:
                data = json.loads(content)
                # Flatten @graph
                flattened = flatten_jsonld(data)
                jsonld_blocks.extend(flattened)
        except (json.JSONDecodeError, AttributeError):
            # Skip malformed JSON-LD
            continue
    
    return jsonld_blocks


def extract_security_headers(headers):
    """Extract security-relevant headers."""
    security_headers = {}
    
    # List of security headers to extract
    security_header_names = [
        "Strict-Transport-Security",
        "Content-Security-Policy",
        "X-Frame-Options",
        "X-Content-Type-Options",
        "Referrer-Policy",
        "Permissions-Policy",
    ]
    
    for header in security_header_names:
        # Headers are case-insensitive
        for key, value in headers.items():
            if key.lower() == header.lower():
                security_headers[header] = value
                break
    
    return security_headers


def measure_ssr_spa(soup):
    """
    Measure SSR/SPA characteristics BEFORE decomposing non-content elements.
    Checks text length inside framework divs (#app, #root, __next, __nuxt).
    
    Returns dict with measurements and classification.
    """
    # Measure text in framework divs (before any decomposition)
    root_texts = []
    for root_id in SPA_ROOT_IDS:
        root_div = soup.find("div", id=root_id)
        if root_div:
            text = root_div.get_text(strip=True)
            root_texts.append(text)
    
    # Also measure total body text
    body = soup.find("body")
    body_text = body.get_text(strip=True) if body else ""
    
    # Count words in body text
    word_count = count_words_cjk_aware(body_text)
    
    # Check root div text
    root_text_combined = " ".join(root_texts) if root_texts else ""
    root_text_length = len(root_text_combined)
    root_word_count = count_words_cjk_aware(root_text_combined)
    
    # Heuristic: if root div exists and has < 50 chars AND < 200 words
    # → client-side only (SPA)
    is_spa = False
    if root_texts and root_text_length < SPA_TEXT_CHAR_LIMIT and root_word_count < SPA_WORD_COUNT_LIMIT:
        is_spa = True
    
    return {
        "root_divs_found": len(root_texts),
        "root_text_length": root_text_length,
        "root_word_count": root_word_count,
        "body_text_length": len(body_text),
        "body_word_count": word_count,
        "is_spa": is_spa,
        "classification": "client-side (SPA)" if is_spa else "server-side rendered (SSR)",
    }


def fetch_url(url):
    """
    Fetch URL with redirects, tracing the chain (manual following so each
    hop is observable). Returns (response, redirect_chain). The response
    object has a read() method that returns the content (preserved across
    the context manager).
    """
    redirect_chain = []
    current_url = url
    max_redirects = 10

    # Opener that does NOT follow redirects: each hop is observed manually.
    class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    opener = urllib.request.build_opener(NoRedirectHandler)

    for _ in range(max_redirects):
        try:
            req = Request(current_url)
            req.add_header("User-Agent", "Mozilla/5.0 (compatible; GeoSeoBot/1.0)")

            with opener.open(req, timeout=10) as response:
                # Read content inside the context manager (before it closes)
                content = response.read()

                # Final response (200, 404, etc.)
                redirect_chain.append({
                    "status": response.status,
                    "url": current_url,
                })

                # Create a wrapper that preserves the content
                class ResponseWrapper:
                    def __init__(self, resp, content):
                        self.status = resp.status
                        self.headers = resp.headers
                        self._content = content

                    def read(self):
                        return self._content

                return ResponseWrapper(response, content), redirect_chain

        except HTTPError as e:
            # Redirect codes: record the hop and follow manually
            if e.code in [301, 302, 303, 307, 308]:
                location = e.headers.get("Location")
                if not location:
                    raise Exception(f"Redirect {e.code} without Location header")

                next_url = urljoin(current_url, location)

                # Loop detection: same Location repeated → stop, report loop
                if any(hop.get("redirect_to") == next_url for hop in redirect_chain):
                    redirect_chain.append({
                        "status": e.code,
                        "url": current_url,
                        "redirect_to": next_url,
                        "loop": True,
                    })
                    raise Exception(
                        f"Redirect loop detected: {next_url} repeats "
                        f"(same Location on every hop)"
                    )

                redirect_chain.append({
                    "status": e.code,
                    "url": current_url,
                    "redirect_to": next_url,
                })

                current_url = next_url
                continue

            # Non-redirect HTTP error
            redirect_chain.append({
                "status": e.code,
                "url": current_url,
            })
            content = e.read()

            class ErrorWrapper:
                def __init__(self, err, content):
                    self.status = err.code
                    self.headers = err.headers
                    self._content = content

                def read(self):
                    return self._content

            return ErrorWrapper(e, content), redirect_chain

        except URLError as e:
            raise Exception(f"Network error: {e}")

    # Too many redirects
    raise Exception("Too many redirects")


def fetch_page(url):
    """
    Fetch a page and extract all metadata.
    Returns dict with extracted data.
    """
    # Fetch the page, tracing redirects
    response, redirect_chain = fetch_url(url)
    
    # Extract final URL and status
    final_url = redirect_chain[-1]["url"] if redirect_chain else url
    status_code = redirect_chain[-1]["status"] if redirect_chain else response.status
    
    # Get headers
    headers = dict(response.headers)
    
    # Get raw content
    content = response.read()
    
    # Detect and decode charset
    charset = detect_charset(headers, content)
    html = decode_content(content, charset)
    
    # Parse HTML
    soup = BeautifulSoup(html, "lxml")
    
    # SSR/SPA detection: measure BEFORE any DOM decomposition
    ssr_spa = measure_ssr_spa(soup)
    
    # Extract all metadata
    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else ""
    
    meta = extract_meta(soup)
    
    # Canonical
    canonical_tag = soup.find("link", rel="canonical")
    canonical = canonical_tag["href"] if canonical_tag and canonical_tag.get("href") else None
    
    headings = extract_headings(soup)
    links = extract_links(soup, final_url)
    images = extract_images(soup)
    jsonld = extract_jsonld(soup)
    security_headers = extract_security_headers(headers)
    
    # Extract body text for word counting
    body = soup.find("body")
    body_text = body.get_text(strip=True) if body else ""
    word_count = count_words_cjk_aware(body_text)
    
    return {
        "url": final_url,
        "status": status_code,
        "charset": charset,
        "title": title,
        "meta": meta,
        "canonical": canonical,
        "headings": headings,
        "links": links,
        "images": images,
        "jsonld": jsonld,
        "security_headers": security_headers,
        "redirect_chain": redirect_chain,
        "ssr_spa": ssr_spa,
        "word_count": word_count,
    }


def validate_scheme(url):
    """
    Validate URL scheme: only http/https allowed.
    Raises ValueError for file://, javascript:, etc.
    """
    parsed = urlparse(url)
    if parsed.scheme not in ["http", "https"]:
        raise ValueError(
            f"Invalid URL scheme '{parsed.scheme}'. Only http and https are allowed."
        )


def main():
    if len(sys.argv) != 2:
        print("Usage: python scripts/runner.py fetch_page.py <url>", file=sys.stderr)
        sys.exit(1)

    url = sys.argv[1]

    try:
        # Validate scheme first
        validate_scheme(url)

        # Fetch and extract
        data = fetch_page(url)

        # Output as JSON
        print(json.dumps(data, indent=2, ensure_ascii=False))
        sys.exit(0)

    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()