#!/usr/bin/env python3
"""Generate the raw-byte fixtures that cannot be committed as UTF-8 text.

Run from anywhere: python3 tests/fixtures/site/make_fixtures.py

Outputs (byte-exact, do not hand-edit):
- mojibake.html  latin-1 encoded HTML with NO charset declared anywhere
                 (served by the fixture server without a charset header)
"""
import pathlib

SITE = pathlib.Path(__file__).parent

MOJIBAKE_HTML = (
    b"<!DOCTYPE html>\n"
    b"<html>\n"
    b"<head><title>Caf\xe9 na\xefve \x97 mojibake fixture</title></head>\n"
    b"<body>\n"
    b"<h1>La fa\xe7ade du caf\xe9 \xe9ait d\xe9licieuse</h1>\n"
    b"<p>\xc7'a \xe9t\xe9 une exp\xe9rience/go\xfbts: na\xefvet\xe9, r\xe9sum\xe9, \xe0 propos.</p>\n"
    b"</body>\n"
    b"</html>\n"
)


def main() -> None:
    (SITE / "mojibake.html").write_bytes(MOJIBAKE_HTML)
    print(f"wrote {SITE / 'mojibake.html'} ({len(MOJIBAKE_HTML)} bytes, latin-1)")


if __name__ == "__main__":
    main()