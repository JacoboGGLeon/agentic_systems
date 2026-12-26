"""Agentic Systems 2.4.0.dev0: native grammar with optional MCP transport."""
from importlib import import_module as _import_module
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ._mcp import mcp_server, mcp_client
    from ._context import Context, Memory
    from ._control import pause
    from ._configuration import framework, model_artifact, model_server, runtime
    from ._grammar import Agent, Environment, Eval, System
    from ._results import RunResult
    from ._tools import load_skill, skill, tool
    from langgraph.graph import StateGraph as Graph, START, END
    from langgraph.types import Command, Send

del TYPE_CHECKING

__version__ = "2.4.0.dev0"
__all__ = ["tool", "skill", "load_skill", "Agent", "System",
           "Environment", "Eval", "RunResult", "Context", "Memory", "pause", "runtime", "framework", "model_artifact", "model_server",
           "Graph", "START", "END", "Command", "Send", "mcp_server", "mcp_client", "__version__"]

# Keep the CLI and authoring files usable even with an incomplete runtime.
_MODULES = {
    "._mcp": ("mcp_server", "mcp_client"),
    "._context": ("Context", "Memory"),
    "._control": ("pause",),
    "._configuration": ("framework", "model_artifact", "model_server", "runtime"),
    "._grammar": ("Agent", "Environment", "Eval", "System"),
    "._results": ("RunResult",),
    "._tools": ("load_skill", "skill", "tool"),
    "langgraph.graph": ("Graph", "START", "END"),
    "langgraph.types": ("Command", "Send"),
}


def __getattr__(name):
    for module, names in _MODULES.items():
        if name in names:
            value = getattr(_import_module(module, __name__), "StateGraph" if name == "Graph" else name)
            globals()[name] = value
            return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__():
    return sorted(set(globals()).union(__all__))
