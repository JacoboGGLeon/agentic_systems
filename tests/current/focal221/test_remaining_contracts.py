"""Contract checks for offline configuration, actor outputs and saved evidence."""

import json
from types import SimpleNamespace

import pytest
from pydantic import BaseModel

import agentic_systems as toolkit
from agentic_systems._contracts import (
    _Policy,
    _check_output,
    _policy_model,
    _validate_schema,
)
from agentic_systems._results import _preview, snapshot


def test_borrowed_framework_options_keep_identity_and_selected_engine():
    hook = object()
    config = toolkit.framework(
        "strands", agent_kwargs={"hook": hook}, run_kwargs={"channel": "tokyo"}
    )
    engine = config._to_engine()
    assert engine.name == "strands"
    assert engine.agent_kwargs["hook"] is hook
    assert engine.run_kwargs == {"channel": "tokyo"}


@pytest.mark.parametrize("detail", [None, "", "synthetic-key unavailable"])
def test_server_health_uses_reported_endpoint_and_safe_detail(monkeypatch, detail):
    server = toolkit.model_server(
        toolkit.model_artifact("tokyo"), api_key="synthetic-key"
    )
    resource = server._resource
    observed = resource.endpoint.model_copy(update={"pid": 123, "owned": True})
    monkeypatch.setattr(
        type(resource),
        "health",
        lambda self: SimpleNamespace(
            status="unhealthy", endpoint=observed, detail=detail
        ),
    )
    report = server.health()
    assert report.status == "unhealthy"
    assert report.endpoint.pid == 123 and report.endpoint.owned is True
    assert report.endpoint.model == "tokyo"
    assert report.detail == ("[REDACTED] unavailable" if detail else detail)


def test_policy_retains_explicit_fields_without_materializing_defaults():
    policy = _Policy(repair=False)
    assert _policy_model(policy) is policy
    assert policy.model_fields_set == {"repair"}
    assert _policy_model(None).model_fields_set == set()


def test_schema_walk_checks_nested_references_without_resolving_them():
    schema = {
        "$defs": {"amount": {"type": "integer"}},
        "anyOf": [{"type": "null"}, {"$ref": "#/$defs/amount"}],
    }
    checked = _validate_schema(schema)
    assert checked == schema
    schema["anyOf"][1]["$ref"] = "https://example.invalid/amount"
    assert checked["anyOf"][1]["$ref"] == "#/$defs/amount"
    with pytest.raises(ValueError, match="Schema references must be local"):
        _validate_schema(schema)


@pytest.mark.parametrize("text", ["", "not JSON", '{"amount":1}'])
def test_output_schema_prefers_recorded_data_over_text(text):
    run = toolkit.RunResult(data={"amount": 26460}, text=text)
    result = _check_output(run, {"output_schema": {"required": ["amount"]}})
    assert result.ok and result.data == {"amount": 26460}
    assert result.errors == () and result.text == text


def test_empty_output_is_valid_for_empty_schema_without_text_fallback():
    output = _check_output(toolkit.RunResult(), {"output_schema": {}})
    assert output.ok and output.data == {} and output.errors == ()


def test_output_preserves_previous_errors_and_simultaneous_contract_issues():
    previous = {"code": "previous"}
    run = toolkit.RunResult(
        execution_id="tokyo",
        errors=(previous,),
        data={"amount": -1},
        tool_events=({"id": "q", "name": "quote"},),
    )
    result = _check_output(
        run,
        {
            "output_schema": {"properties": {"amount": {"minimum": 0}}},
            "tool_expectation": {"forbidden": ["quote"]},
            "failure_policy": "allow",
        },
    )
    assert result.ok is False
    assert result.errors[0] == previous
    assert [issue["code"] for issue in result.errors[1:]] == [
        "output_schema_mismatch",
        "forbidden_tool",
    ]
    assert result.validation == {"ok": False, "issues": list(result.errors[1:])}
    assert "allowed_error_ids" not in result.meta


def test_output_allows_only_declared_failures_and_preserves_traversal_order():
    child = toolkit.RunResult(
        execution_id="child", ok=False, parent_execution_id="root"
    )
    run = toolkit.RunResult(
        execution_id="root", children=(child,), meta={"tag": "original"}
    )
    assert _check_output(run, {}).meta == {"tag": "original"}
    result = _check_output(run, {"failure_policy": "allow"})
    assert result.meta == {"tag": "original", "allowed_error_ids": ["root", "child"]}
    assert run.meta == {"tag": "original"}


def test_preview_measures_compact_unicode_after_redaction():
    data = {"city": "\u6771\u4eac", "password": "synthetic-only", "rows": (6, 0)}
    safe = {"city": "\u6771\u4eac", "password": "[REDACTED]", "rows": [6, 0]}
    encoded = json.dumps(safe, ensure_ascii=False, separators=(",", ":"))
    assert _preview(data, len(encoded)) == safe
    assert _preview(data, len(encoded) - 1) == {
        "preview": encoded[:-1],
        "omitted": True,
    }
    assert data["password"] == "synthetic-only"


def test_snapshot_preserves_explicit_nulls_in_nested_sequences():
    class Quote(BaseModel):
        total: int = 26460
        note: str | None = None

    original = {"rows": (Quote(), [Quote(note=None), None, False, 0])}
    assert snapshot(original) == {
        "rows": [{"total": 26460}, [{"total": 26460, "note": None}, None, False, 0]]
    }


def test_snapshot_rejects_non_text_keys_inside_collections():
    with pytest.raises(TypeError, match="JSON keys must be strings"):
        snapshot([{"rows": {1: "invalid"}}])


def test_policy_adapter_explicitly_requests_native_values():
    class NativePolicy(BaseModel):
        def model_dump(self, *, mode, **kwargs):
            assert mode == "python"
            return {"temperature": 0.25}

    assert _policy_model(NativePolicy()).temperature == 0.25


@pytest.mark.parametrize("blocked", [False, True])
def test_text_fallback_preserves_child_tool_policy(blocked):
    child = toolkit.RunResult(
        execution_id="child",
        parent_execution_id="root",
        tool_events=({"id": "q", "name": "quote"},),
    )
    run = toolkit.RunResult(
        execution_id="root", children=(child,), text='{"amount":26460}'
    )
    result = _check_output(
        run,
        {
            "output_schema": {"required": ["amount"]},
            "tool_expectation": {
                "forbidden": ["refund", "quote"] if blocked else ["refund"]
            },
        },
    )
    assert result.ok is not blocked
    assert result.data == {"amount": 26460}
    assert [issue["code"] for issue in result.errors] == (
        ["forbidden_tool"] if blocked else []
    )


def test_failed_output_never_grants_itself_permission():
    run = toolkit.RunResult(ok=False, execution_id="root")
    result = _check_output(run, {"failure_policy": "allow"})
    assert not result.ok and "allowed_error_ids" not in result.meta
