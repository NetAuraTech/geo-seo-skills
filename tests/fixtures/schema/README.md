# Fixtures for `scripts/schema_validator.py` (ticket #25).

Kept separate from `tests/fixtures/site/` (#9 harness) and
`tests/fixtures/fetch_page/` (#5) — none of those files are modified.

- `graph.html` — one `@graph` block (3 entities) + one top-level list
  (2 entities): extraction + flattening.
- `article-valid.html` — a complete Article: status `valid`.
- `product-invalid.html` — a Product with wrong data types
  (name not a string, image not a URL): status `invalid`.
- `hollow.html` — @type present but required properties empty/missing:
  status `incomplete` with hollow-markup detection.
- `malformed.html` — first block is malformed JSON (recorded per block,
  no crash), second block is a valid WebSite.