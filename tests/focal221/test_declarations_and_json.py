"""Public, inert evidence boundaries. Construct results during tests, never at collection."""

import pytest


def test_declared_model_and_log_destination_survive_without_starting():
    import agentic_systems as toolkit

    server = toolkit.model_server(
        toolkit.model_artifact("fixture-weights"),
        served_model_name="tokyo-menu",
        log_path="synthetic/tokyo.log",
    )
    declared = server.inspect()["configuration"]
    assert declared["artifact"]["model"] == "fixture-weights"
    assert declared["served_model_name"] == "tokyo-menu"
    assert server.endpoint.model == "tokyo-menu"
    assert not server.endpoint.owned and server.endpoint.pid is None
    assert declared["log_path"] == "synthetic/tokyo.log"


def test_nested_json_round_trip_preserves_nulls_boolean_and_explicit_zero():
    import agentic_systems as toolkit

    payload = {
        "items": [{"units": 0, "label": "東京", "accepted": False}],
        "rate": None,
    }
    run = toolkit.RunResult(data=payload)
    payload["items"][0]["units"] = 6
    saved = run.evidence()
    assert saved["data"] == {
        "items": [{"units": 0, "label": "東京", "accepted": False}],
        "rate": None,
    }
    assert type(saved["data"]["items"][0]["units"]) is int
    assert saved["data"]["items"][0]["accepted"] is False
    assert toolkit.RunResult(**saved).evidence() == saved


@pytest.mark.parametrize("key", [0, None, ("unit",)])
def test_non_string_nested_object_keys_rejected(key):
    import agentic_systems as toolkit

    with pytest.raises(TypeError, match="JSON keys"):
        toolkit.RunResult(data={"entries": [{key: "value"}]})


def test_decorating_a_native_tool_accepts_empty_and_structured_metadata():
    import agentic_systems as toolkit

    def quote(quantity: int) -> dict:
        return {"total_cents": quantity * 4410}

    plain = toolkit.tool(quote)
    assert dict(plain.metadata) == {}
    declared = {"menu": {"units": ["piece", "box"]}}
    tagged = toolkit.tool(metadata=declared)(quote)
    declared["menu"]["units"].clear()
    assert dict(tagged.metadata) == {"menu": {"units": ["piece", "box"]}}
