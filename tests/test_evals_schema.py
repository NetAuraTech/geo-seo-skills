"""Schema self-check for every skills/*/evals/evals.json.

Behavioral evals are declarative JSON (prompt -> expected_output ->
expectations, notfair's format). CI ticket #35 will lint this format;
this test pre-empts it and keeps the format honest today: every skill
that ships an evals/evals.json must have

  * a top-level object with `skill_name` (string, equal to the skill
    directory name) and `evals` (list),
  * at least 3 cases,
  * each case an object with `prompt`, `expected_output` (non-empty
    strings) and `expectations` (non-empty list of non-empty strings).

Only external behavior is verified here: the shape of the shipped
artifact, nothing internal.
"""

import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO_ROOT / "skills"


def evals_files() -> list[Path]:
    return sorted(SKILLS_DIR.glob("*/evals/evals.json"))


def test_evals_files_exist():
    """At least one skill ships behavioral evals."""
    assert evals_files(), "no skills/*/evals/evals.json found"


@pytest.mark.parametrize("path", evals_files(), ids=lambda p: str(p.relative_to(REPO_ROOT)))
def test_evals_json_is_well_formed(path: Path):
    """Every evals.json parses as JSON and is an object."""
    data = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict), f"{path}: evals.json must be a JSON object"


@pytest.mark.parametrize("path", evals_files(), ids=lambda p: str(p.relative_to(REPO_ROOT)))
def test_evals_json_top_level_shape(path: Path):
    """skill_name matches the directory; evals is a list of >= 3 cases."""
    data = json.loads(path.read_text(encoding="utf-8"))
    skill_dir = path.parent.parent.name
    assert data.get("skill_name") == skill_dir, (
        f"{path}: skill_name must equal the skill directory name '{skill_dir}'"
    )
    evals = data.get("evals")
    assert isinstance(evals, list), f"{path}: 'evals' must be a list"
    assert len(evals) >= 3, f"{path}: a skill ships at least 3 eval cases"


@pytest.mark.parametrize("path", evals_files(), ids=lambda p: str(p.relative_to(REPO_ROOT)))
def test_each_eval_case_has_required_fields(path: Path):
    """Each case carries prompt, expected_output, expectations (declarative format)."""
    data = json.loads(path.read_text(encoding="utf-8"))
    for index, case in enumerate(data["evals"]):
        where = f"{path} case #{index}"
        assert isinstance(case, dict), f"{where}: must be an object"
        prompt = case.get("prompt")
        assert isinstance(prompt, str) and prompt.strip(), f"{where}: 'prompt' must be a non-empty string"
        expected = case.get("expected_output")
        assert isinstance(expected, str) and expected.strip(), (
            f"{where}: 'expected_output' must be a non-empty string"
        )
        expectations = case.get("expectations")
        assert isinstance(expectations, list) and expectations, (
            f"{where}: 'expectations' must be a non-empty list"
        )
        for expectation in expectations:
            assert isinstance(expectation, str) and expectation.strip(), (
                f"{where}: every expectation must be a non-empty string"
            )