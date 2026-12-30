"""Public invariant reports remain reusable after a consumer edits its export."""

import json

import agentic_systems as toolkit


def test_valid_report_exports_an_independent_empty_issue_list():
    report = toolkit.RunResult(execution_id="tokyo").check_invariants()
    view = report.to_dict()
    assert view == {"ok": True, "issues": []}
    view["issues"].append({"code": "client-note"})
    assert report.to_dict() == {"ok": True, "issues": []}


def test_export_preserves_diagnostics_and_detaches_each_issue():
    child = toolkit.RunResult(execution_id="quote", usage={"requests": -1})
    report = toolkit.RunResult(
        execution_id="tokyo", children=(child,)
    ).check_invariants()
    expected = {
        "ok": False,
        "issues": [
            {"code": "parent_mismatch", "path": "quote"},
            {"code": "negative_usage", "path": "quote"},
        ],
    }
    view = report.to_dict()
    assert view == expected
    assert json.loads(json.dumps(view)) == expected
    view["issues"][0]["path"] = "edited"
    view["issues"].pop()
    assert report.to_dict() == expected
