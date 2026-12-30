"""Runtime inspection must not consult the provider or expose its credentials."""

import json

import pytest

import agentic_systems as toolkit


class BorrowedSession:
    region_name = "us-east-2"

    def __bool__(self):
        return False

    def client(self, *args, **kwargs):
        raise AssertionError("Inspection must not create a client")

    def get_credentials(self):
        raise AssertionError("Inspection must not resolve credentials")


@pytest.mark.parametrize(
    ("options", "has_key", "has_session", "mode"),
    [
        ({"session": BorrowedSession()}, False, True, "aws-session-iam"),
        ({"api_key": "synthetic-only"}, True, False, "provider-configuration"),
        ({}, False, False, "provider-configuration"),
    ],
)
def test_bedrock_reports_explicit_authentication_without_disclosing_it(
    options, has_key, has_session, mode
):
    runtime = toolkit.runtime(
        provider="bedrock-runtime", model="tokyo", region="us-east-2", **options
    )
    view = runtime.inspect()
    assert view["authentication_mode"] == mode
    assert view["session_configured"] is has_session
    assert view["api_key_configured"] is has_key
    assert view["region"] == "us-east-2"
    assert {"session", "api_key"}.isdisjoint(view)
    assert "synthetic-only" not in json.dumps(view)
