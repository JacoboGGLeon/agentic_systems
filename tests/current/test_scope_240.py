"""Negative controls for the offline scope checker."""
import ast
import importlib
from pathlib import Path
import pytest


@pytest.fixture
def rules(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    return importlib.import_module("scope_240")


def test_scope_rejects_unpinned_input(rules):
    with pytest.raises(ValueError, match="scope digest"):
        rules.verify([], {}, b"{}")


@pytest.mark.parametrize("change", ["direction", "value", "method"])
def test_header_rule_cannot_erase_other_changes(rules, change):
    original = "return headers.get('content-type', 'missing')"
    altered = {
        "direction": "return headers.pop('CONTENT-TYPE', 'missing')",
        "value": "return headers.get('CONTENT-TYPE', 'other')",
        "method": "return headers.get('CONTENT-LENGTH', 'missing')",
    }[change]
    old, new = ast.parse(original), ast.parse(altered)
    rules.normalize(old, 1, "HEADER_CASE", False)
    rules.normalize(new, 1, "HEADER_CASE", True)
    assert rules.digest(old) != rules.digest(new)


def test_owner_rule_rejects_unhandled_message(rules):
    with pytest.raises(ValueError):
        rules.normalize(ast.parse("raise _ProtocolError('private')"), 1, "OWNER", False)


def test_final_review_cannot_normalize_accept_encoding_value(rules):
    import final_scope_240 as review
    original = ast.parse("headers = {'Accept-Encoding': 'identity'}")
    altered = ast.parse("headers = {'Accept-Encoding': 'IDENTITY'}")
    assert review.canonical(original, "HEADER_NAME", 1, False) != review.canonical(
        altered, "HEADER_NAME", 1, True
    )
    with pytest.raises(ValueError, match="Unapproved"):
        review.canonical(altered, "OBSERVABLE_HEADER_VALUE", 1, True)


def test_final_review_requires_exact_profile(rules):
    import final_scope_240 as review
    with pytest.raises(ValueError, match="different profile"):
        review.admit([], {}, {"profile": {"python": "CPython 3.13"}})


def test_repeated_validation_must_be_immediate(rules):
    import final_scope_240 as review
    tree = ast.parse("if rejected: pass\nelse:\n    _json_bytes(result)\n    return result")
    with pytest.raises(ValueError):
        review.canonical(tree, "REPEATED_JSON", 3, False)
