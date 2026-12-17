"""pytest configuration: make `tests` importable and expose the fixture server.

The fixture server is a session-scoped fixture defined here (pytest only
collects fixtures from conftest.py); its helpers live in tests/helpers.py.
`python -m pytest tests/` from the repo root works via the sys.path insert.
"""
import sys
from pathlib import Path
from typing import Iterator

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tests.server import FixtureServer  # noqa: E402


@pytest.fixture(scope="session")
def fixture_server() -> Iterator[FixtureServer]:
    """One fixture server for the whole test session (dynamic port, real HTTP)."""
    server = FixtureServer()
    server.start()
    yield server
    server.stop()