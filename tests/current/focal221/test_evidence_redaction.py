"""Redaction of structured evidence. All markers are synthetic."""

from copy import deepcopy
import json

import pytest

import agentic_systems as toolkit
from agentic_systems._results import _redact


@pytest.mark.parametrize(
    "field",
    [
        "current_API_KEY_value",
        "Proxy-Authorization",
        "Account_PassWord_Hint",
        "saved_ACCESS_token",
        "Legacy_Secret_Key_id",
        "Session_Token_Backup",
    ],
)
def test_matching_keys_retain_spelling_and_replace_entire_value(field):
    rows = (
        {"city": "Tokyo", field: {"values": ["fixture-only", 6]}},
        [{"amount": 26460}],
    )
    original = deepcopy(rows)
    safe = _redact(rows)
    assert safe == [{"city": "Tokyo", field: "[REDACTED]"}, [{"amount": 26460}]]
    assert _redact(safe) == safe
    safe[1][0]["amount"] = 0
    assert rows == original


@pytest.mark.parametrize("value", [None, False, 0, "", [], {}])
def test_key_alone_is_sufficient_even_for_empty_values(value):
    assert _redact({"api_key": value, "count": 0}) == {
        "api_key": "[REDACTED]",
        "count": 0,
    }


def test_public_data_survives_without_key_or_type_changes():
    public = {
        "tokens": 42,
        "is_cached": False,
        "session_id": None,
        "key_count": 2,
        "notes": ["password requirements", "authorization policy", 0.25, {}, []],
    }
    assert json.dumps(_redact(public)) == json.dumps(public)


def test_public_nested_run_and_event_exports_are_safe_to_reopen():
    marker = "synthetic-private-value"
    payload = {"header": {"Authorization": marker}, "quantity": 6}
    child = toolkit.RunResult(
        execution_id="price",
        parent_execution_id="tokyo",
        tool_events=[
            {
                "id": "q",
                "name": "quote",
                "input": payload,
                "output": {"total": 26460, "session_token": marker},
                "meta": {"secret_key": marker},
            }
        ],
    )
    root = toolkit.RunResult(
        execution_id="tokyo",
        children=(child,),
        raw_responses=[{"api_key": marker}],
        meta={"access_token": marker},
    )
    exported = root.evidence()
    assert marker not in json.dumps(exported)
    assert payload["header"]["Authorization"] == marker
    restored = toolkit.RunResult(**exported)
    assert restored.evidence() == exported
    assert restored.meta["access_token"] == "[REDACTED]"
    assert restored.raw_responses == ({"api_key": "[REDACTED]"},)
    (event,) = restored.children[0].tool_events
    assert event.input == {"header": {"Authorization": "[REDACTED]"}, "quantity": 6}
    assert event.output == {"total": 26460, "session_token": "[REDACTED]"}
    assert event.meta == {"secret_key": "[REDACTED]"}
