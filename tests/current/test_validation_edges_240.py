"""Public local contract failures must precede execution and model/server access."""
import pytest
from pydantic import BaseModel
import agentic_systems as toolkit


class State(BaseModel):
    value: int


def graph():
    result = toolkit.Graph(State)
    def identity(state):
        raise AssertionError("Invalid configuration must not execute a node")
    result.add_node("identity", identity)
    result.add_edge(toolkit.START, "identity")
    result.add_edge("identity", toolkit.END)
    return result


def test_invalid_artifact_cannot_start_a_model_server():
    with pytest.raises(TypeError, match="Pass model_artifact"):
        toolkit.model_server(object())


def test_invalid_runtime_and_framework_fail_during_compile():
    with pytest.raises(TypeError, match="Use runtime"):
        toolkit.Agent("invalid-runtime", runtime=object()).compile()
    @toolkit.tool
    def operation(value: int) -> dict:
        raise AssertionError("Compile must not execute business code")
    capability = toolkit.skill(name="one-operation", tools=(operation,))
    with pytest.raises(TypeError, match="Use framework"):
        toolkit.Agent("invalid-framework", runtime=toolkit.runtime(provider="python-runtime"),
                      framework=object(), skills=(capability,)).compile()


@pytest.mark.parametrize("field,kind", [("context", "Context"), ("memory", "Memory")])
def test_graph_context_channels_reject_service_objects(field, kind):
    with pytest.raises(TypeError, match="Use " + kind):
        toolkit.Agent("invalid-channel", graph=graph(), **{field: object()}).compile()
