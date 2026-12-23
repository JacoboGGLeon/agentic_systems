"""Check current lessons against the loaded SDK, including opt-in cells statically."""
import ast
import json

import pytest

import agentic_systems as toolkit
from scripts.update_tutorial_contract import ROOT, check_lesson, inventory, validate_code

LESSONS = inventory()


def test_inventory_matches_active_learning_tree():
    paths = [row["path"] for row in LESSONS]
    expected = {
        p.relative_to(ROOT).as_posix()
        for folder in ("tutorials", "examples")
        for p in (ROOT / folder).rglob("*.ipynb")
        if not {"history", ".ipynb_checkpoints"}.intersection(p.relative_to(ROOT).parts)
    }
    assert set(paths) == expected
    assert len(paths) == len(expected) == len({row["id"] for row in LESSONS})
    assert all(row["lesson"] and row["acceptance"] for row in LESSONS)


@pytest.mark.parametrize("row", LESSONS, ids=lambda row: row["id"])
def test_tutorial_contract(row):
    check_lesson(row, set(toolkit.__all__))


@pytest.mark.parametrize(("code", "reason"), [
    ("toolkit.api_contract()", "unknown public name"),
    ("toolkit = None", "shadowed toolkit"),
    ("from openai import OpenAI", "direct provider"),
    ("graph.invoke({})", "manual graph"),
    ("toolkit.RunResult(data={})", "reconstruction"),
])
def test_rejects_invalid_lessons(code, reason):
    with pytest.raises(ValueError, match=reason):
        validate_code(ast.parse(code), set(toolkit.__all__), tutorial=True)


def test_bakery_translations_execute_the_same_code():
    def code(path):
        notebook = json.loads((ROOT / path).read_bytes())
        return ["".join(c["source"]) for c in notebook["cells"] if c["cell_type"] == "code"]

    english = code("examples/bakery/London.ipynb")
    assert english and english == code("docs/es/Londres.ipynb")
