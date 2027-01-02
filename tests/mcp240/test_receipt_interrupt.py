"""An interrupted local output validator must not attribute old RPCs to later failures."""
import pytest
from pydantic import BaseModel, ConfigDict, model_validator

pytest.importorskip("mcp")
from test_client import QuoteInput  # noqa: E402


def test_transport_rejects_non_native_objects_before_binding():
    from agentic_systems._tools import transport_tools

    with pytest.raises(TypeError, match="native Tools"):
        transport_tools((object(),))


class InterruptedOutput(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    total_cents: int

    @model_validator(mode="after")
    def interrupt(self):
        raise KeyboardInterrupt("synthetic local output interruption")


def test_interrupted_output_cannot_leave_a_stale_rpc_receipt(endpoint):
    endpoint.descriptor["outputSchema"] = InterruptedOutput.model_json_schema()
    with endpoint.client() as client:
        client.discover()
        operation = client.tool("quote", input_schema=QuoteInput, output_schema=InterruptedOutput)
        with pytest.raises(KeyboardInterrupt):
            operation.run({"quantity": 6})
        # Invalid input never dispatches and must have no previous RPC attached.
        invalid = operation.run({"quantity": False})
        assert not invalid.ok and len(endpoint.business()) == 1
        assert "mcp" not in invalid.meta
        assert "mcp" not in invalid.tool_events[0].meta
