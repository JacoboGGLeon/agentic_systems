"""Explicit legacy loading and native execution; no external transport."""

from contextlib import contextmanager
import gc
import inspect
import sys

from pydantic import BaseModel, ConfigDict, Field
import pytest

import agentic_systems as toolkit
from agentic_systems import _tools as native


@contextmanager
def diagnostic(kind, message):
    """Pin caller-visible 2.2 diagnostics separately from business outcomes.

    Exact args preserve spelling of identifiers, file names and remediation.
    An intentional copy edit requires review, not a change to the public API.
    """
    with pytest.raises(kind) as caught:
        yield
    assert caught.value.args == (message,)


def loaded_modules():
    return {name for name in sys.modules if name.startswith("_loaded_skill_")}


@pytest.mark.parametrize("missing", ["SKILL.md", "skill.py"])
def test_load_requires_both_explicit_files_before_executing_code(tmp_path, missing):
    if missing != "SKILL.md":
        (tmp_path / "SKILL.md").write_text(
            "# Synthetic caller-owned fixture\n", encoding="utf-8"
        )
    if missing != "skill.py":
        (tmp_path / "skill.py").write_text(
            'raise AssertionError("must not execute")\n', encoding="utf-8"
        )
    (tmp_path / "__init__.py").write_text(
        'raise AssertionError("must not execute")\n', encoding="utf-8"
    )
    before = loaded_modules()
    with diagnostic(ValueError, "Skill requires SKILL.md and skill.py"):
        toolkit.load_skill(tmp_path)
    assert not (loaded_modules() - before)


@pytest.mark.parametrize(
    "body,error",
    [
        ("not_a_factory = 1\n", ValueError),
        ("build_skill = 1\n", ValueError),
        ("def build_skill():\n    return {}\n", TypeError),
    ],
)
def test_failed_legacy_factory_removes_only_its_new_module_registration(
    tmp_path, body, error
):
    (tmp_path / "SKILL.md").write_text("# Synthetic legacy fixture\n", encoding="utf-8")
    (tmp_path / "skill.py").write_text(body, encoding="utf-8")
    before = loaded_modules()
    message = (
        "skill.py must define build_skill()"
        if error is ValueError
        else "build_skill must return skill(...)"
    )
    with diagnostic(error, message):
        toolkit.load_skill(tmp_path)
    assert not (loaded_modules() - before)


@pytest.mark.parametrize("with_init", [False, True])
def test_loaded_module_is_registered_for_self_import_and_owned_relative_imports(
    tmp_path, with_init
):
    (tmp_path / "SKILL.md").write_text(
        "# Synthetic executable legacy fixture\n", encoding="utf-8"
    )
    if with_init:
        (tmp_path / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "values.py").write_text("UNIT = 4410\n", encoding="utf-8")
    (tmp_path / "skill.py").write_text(
        "import importlib\nimport agentic_systems as toolkit\n"
        "SELF_MODULE = importlib.import_module(__name__)\n"
        "@toolkit.tool\n"
        "def quote(quantity: int) -> dict:\n"
        "    from .values import UNIT\n"
        '    return {"total_cents": quantity * UNIT}\n'
        "def build_skill():\n"
        '    return toolkit.skill(name="synthetic-legacy", tools=(quote,))\n',
        encoding="utf-8",
    )
    loaded = toolkit.load_skill(tmp_path)
    operation = loaded.tools[0]
    assert operation is loaded.tools["quote"]
    module_name = operation._function.__module__
    package = module_name.rsplit(".", 1)[0]
    try:
        assert (
            operation._function.__globals__["SELF_MODULE"] is sys.modules[module_name]
        )
        assert sys.modules[package].__path__ == [str(tmp_path.resolve())]
        outcome = operation.run({"quantity": 6})
        assert outcome.ok and outcome.data == {"total_cents": 26460}
        assert outcome.check_invariants().ok and package + ".values" in sys.modules
    finally:
        del loaded, operation
        gc.collect()
    assert not any(
        name == package or name.startswith(package + ".") for name in sys.modules
    )


class Quantity(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    quantity: int = Field(gt=0)


class Total(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    total_cents: int


def test_contextual_schema_mismatch_is_rejected_at_public_tool_declaration():
    calls = []

    def incompatible(payload: int, *, context: toolkit.Context) -> dict:
        calls.append(True)
        return {"total_cents": 0}

    with diagnostic(
        TypeError,
        "A single-parameter Tool with input_schema receives that Pydantic model; annotate the parameter accordingly",
    ):
        toolkit.tool(incompatible, input_schema=Quantity, output_schema=Total)
    assert calls == []


@pytest.mark.parametrize("kind", ["positional-context", "untyped-context"])
def test_injected_context_declaration_requires_keyword_only_and_context_type(kind):
    def positional(quantity: int, context: toolkit.Context) -> dict:
        return {"total_cents": quantity}

    def untyped(quantity: int, *, context) -> dict:
        return {"total_cents": quantity}

    message = (
        "Injected Tool context must be keyword-only"
        if kind == "positional-context"
        else "Injected Tool context must be annotated with Context"
    )
    with diagnostic(TypeError, message):
        toolkit.tool(positional if kind == "positional-context" else untyped)


def test_actual_engine_bridge_strips_context_signature_annotations_and_keeps_metadata():
    @toolkit.tool(
        input_schema=Quantity,
        output_schema=Total,
        description="Synthetic authorized pricing contract",
        metadata={"retryable": False, "tag": "fixture"},
    )
    def quote(payload: Quantity, *, context: toolkit.Context) -> dict:
        return {"total_cents": payload.quantity * context.data.get("price", 1)}

    menu = toolkit.Context({"price": 4410})
    engine = quote._to_engine(context=menu)
    assert "context" not in inspect.signature(engine.function).parameters
    assert "context" not in engine.function.__annotations__
    assert engine.info()["description"] == quote.inspect()["description"]
    assert engine.info()["metadata"] == {"retryable": False, "tag": "fixture"}
    outcome = quote.run({"quantity": 6}, context=menu)
    assert (
        outcome.ok
        and outcome.data == {"total_cents": 26460}
        and outcome.check_invariants().ok
    )
    assert set(outcome.tool_events[0].input) == {"quantity"}


class Basket(BaseModel):
    quantity: int
    context: dict
    total_cents: int = 0


def test_public_graph_tool_does_not_treat_state_context_as_business_input_or_semantic_authority():
    @toolkit.tool
    def quote(quantity: int, *, context: toolkit.Context) -> dict:
        return {"total_cents": quantity * context.data["price"]}

    graph = toolkit.Graph(Basket)
    graph.add_node("quote", quote)
    graph.add_edge(toolkit.START, "quote")
    graph.add_edge("quote", toolkit.END)
    report = toolkit.System(
        "synthetic-pricing", graph=graph, context=toolkit.Context({"price": 4410})
    ).run({"quantity": 6, "context": {"price": 999}})
    assert (
        report.ok
        and report.data["total_cents"] == 26460
        and report.check_invariants().ok
    )
    tools = [run for run in report.walk() if run.meta.get("kind") == "tool"]
    assert tools
    for run in tools:
        assert "context" not in run.meta["input"]
        assert run.tool_events[0].input == {"quantity": 6}


def test_reject_non_path_before_module_registration():
    before = loaded_modules()
    with diagnostic(TypeError, "load_skill accepts a filesystem path"):
        toolkit.load_skill(object())
    assert not (loaded_modules() - before)


def test_tool_failure_outside_graph_preserves_business_reason():
    @toolkit.tool
    def quote(quantity: int) -> dict:
        raise ValueError("Tokyo quantity must be positive")

    with pytest.raises(RuntimeError) as caught:
        quote({"quantity": -1})
    assert "Tokyo quantity must be positive" in str(caught.value)


@pytest.mark.parametrize("quantity", [6, -1])
def test_graph_retains_the_latest_tool_outcome_once_even_on_failure(quantity):
    # Check the execution cursor at the Tool boundary, before Graph reduces
    # children by ID. A duplicate child can otherwise mask a lost cursor.
    from agentic_systems._context import _active_execution

    observed = []

    @toolkit.tool
    def quote(quantity: int) -> dict:
        if quantity <= 0:
            raise ValueError("Tokyo quantity must be positive")
        return {"total_cents": quantity * 4410}

    def price(state: Basket) -> dict:
        delta = quote({"quantity": state.quantity})
        scope = _active_execution.get()
        observed.append((scope.last_result, tuple(scope.child_results)))
        return delta

    graph = toolkit.Graph(Basket)
    graph.add_node("price", price)
    graph.add_edge(toolkit.START, "price")
    graph.add_edge("price", toolkit.END)
    report = toolkit.System("bakery", graph=graph).run(
        {"quantity": quantity, "context": {}}
    )
    assert len(observed) == 1
    latest, children = observed[0]
    assert len(children) == 1 and latest is children[0]
    assert latest.ok is (quantity > 0)
    assert sum(run.execution_id == latest.execution_id for run in report.walk()) == 1
    if quantity > 0:
        assert report.ok and report.data["total_cents"] == 26460
    else:
        assert "Tokyo quantity must be positive" in str(latest.errors)


def test_skill_at_filesystem_root_keeps_absolute_package_search_path(monkeypatch):
    """An image can contain a Skill at its root. Never consult the host root."""
    from importlib import util
    from types import SimpleNamespace
    import os
    from pathlib import Path
    from agentic_systems import _tools

    root = "C:\\" if os.name == "nt" else "/"

    class VirtualRoot(type(Path())):
        def resolve(self):
            assert str(self) == root
            return self

        def is_file(self):
            assert str(self.parent) == root
            assert self.name in {"SKILL.md", "skill.py", "__init__.py"}
            return self.name in {"SKILL.md", "skill.py"}

    def load_fixture(module):
        package = sys.modules[module.__package__]
        module.build_skill = lambda: toolkit.skill(
            name="root-skill", metadata={"locations": list(package.__path__)}
        )

    # Keep CPython's actual spec creation and package detection. Only the
    # filesystem and the user-supplied factory are simulated.
    monkeypatch.setattr(_tools, "Path", VirtualRoot)

    def spec(name, source, **options):
        assert name.startswith("_loaded_skill_") and str(source.parent) == root
        result = util.spec_from_file_location(name, source, **options)
        if name.endswith(".skill"):
            assert source.name == "skill.py"
            result.loader.exec_module = load_fixture
        else:
            assert source.name == "__init__.py"
        return result

    virtual = SimpleNamespace(
        spec_from_file_location=spec, module_from_spec=util.module_from_spec
    )
    monkeypatch.setattr(_tools, "importlib", SimpleNamespace(util=virtual))
    loaded = toolkit.load_skill(root)
    assert loaded.inspect()["metadata"]["locations"] == [root]


def test_generic_transport_preserves_native_context_single_event_and_consumes_receipts():
    calls, consumed = [], []
    receipts = [{'synthetic_transport': {'id': 'synthetic-call-1'}}, None]

    def quote(payload: Quantity, *, context: toolkit.Context) -> dict:
        """UNTRUSTED_FUNCTION_DETAIL_NOT_THE_AUTHORIZED_DESCRIPTOR."""
        calls.append(payload.quantity)
        return {'total_cents': payload.quantity * context.data.get('price', 1)}

    def receipt():
        consumed.append(True)
        return receipts.pop(0)

    operation = native.transport_tool(quote, name='quote', input_schema=Quantity,
                                      output_schema=Total, receipt=receipt)
    assert operation.description == 'Explicitly authorized remote Tool quote'
    assert operation.inspect()['metadata'] == {'retryable': False}
    result = operation.run({'quantity': 6}, context=toolkit.Context({'price': 4410}))
    assert result.ok and result.data == {'total_cents': 26460} and len(result.tool_events) == 1
    assert result.meta['synthetic_transport'] == result.tool_events[0].meta['synthetic_transport'] == {
        'id': 'synthetic-call-1'}
    invalid = operation.run({'quantity': False})
    assert not invalid.ok and calls == [6] and len(consumed) == 2
    assert 'synthetic_transport' not in invalid.meta
    assert 'synthetic_transport' not in invalid.tool_events[0].meta


def test_generic_transport_calls_real_engine_with_its_explicit_execution_metadata_context():
    def quote(payload: Quantity) -> dict:
        return {'total_cents': payload.quantity * 4410}

    operation = native.transport_tool(quote, name='quote', input_schema=Quantity,
                                      output_schema=Total, receipt=lambda: None)
    engine = operation._to_engine()
    selected = {'channel': 'synthetic-owned-engine-context'}
    result = engine.run({'quantity': 6}, selected)
    assert result.ok and result.data == {'total_cents': 26460}
    assert result.meta['context'] == selected and len(result.tool_events) == 1
    assert result.tool_events[0].input == {'quantity': 6}
