#!/usr/bin/env python3
"""Generate the raw-byte fixtures that cannot be committed as UTF-8 text.

Run from anywhere: python3 tests/fixtures/fetch_page/make_fixtures.py

Outputs (byte-exact, do not hand-edit):
- mojibake-latin1.html  latin-1 encoded HTML, charset declared in the
                        Content-Type HEADER only (header-driven detection)
"""
import pathlib

FIXTURES = pathlib.Path(__file__).parent

MOJIBAKE_LATIN1_HTML = (
    b"<!DOCTYPE html>\n"
    b"<html>\n"
    b"<head><title>Caf\xe9 na\xefve \x97 header charset fixture</title></head>\n"
    b"<body>\n"
    b"<h1>Le \xe7a c'\xe9tait d\xe9licieux</h1>\n"
    b"<p>Na\xefvet\xe9, r\xe9sum\xe9, \xe0 propos \x97 latin-1 bytes.</p>\n"
    b"</body>\n"
    b"</html>\n"
)


def main() -> None:
    (FIXTURES / "mojibake-latin1.html").write_bytes(MOJIBAKE_LATIN1_HTML)
    print(
        f"wrote {FIXTURES / 'mojibake-latin1.html'} "
        f"({len(MOJIBAKE_LATIN1_HTML)} bytes, latin-1)"
    )


if __name__ == "__main__":
    main()