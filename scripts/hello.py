#!/usr/bin/env python3
"""Sample script: proves the runner can invoke bundled scripts with arguments.

Usage:
    python scripts/runner.py hello.py [args...]

Replace or extend this script as real skill scripts land (fetch_page.py, etc.).
"""

import sys


def main(argv):
    print("Hello from geo-seo-skills!")
    if argv:
        print("Arguments received: " + " ".join(argv))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))