"""Clean, offline contracts for native operations, snapshots and diagnostics."""
from __future__ import annotations

import asyncio
from email.message import Message
from importlib.metadata import PackageNotFoundError
from pathlib import Path
import sys
from types import SimpleNamespace

from packaging.requirements import Requirement
import pytest
from pydantic import BaseModel, ConfigDict

from agentic_systems import Context, Memory, RunResult
from agentic_systems import _context, _doctor, _tools


def test_canonical_unicode_snapshot():
    assert _context._encode({"z": [1, 2], "a": "café"}) == '{"a":"café","z":[1,2]}'


def test_merge_keeps_distinct_sources_and_latest_episode_by_identity():
    parent = Context({"region": "west"}, sources=("prior", "shared"))
    local = Context({"region": "west", "level": 4}, sources=("shared", "current"))
    merged = _context._scope_context(
        parent, local,
        episodes=({"execution_id": "e1", "ok": False}, {"execution_id": "e1", "ok": True}),
        lineage=({"execution_id": "r1", "answer": "done"},),
    )
    assert merged.to_dict() == {
        "data": {"region": "west", "level": 4},
        "sources": ["prior", "shared", "current"],
        "episodes": [{"execution_id": "e1", "ok": True}],
        "lineage": [{"execution_id": "r1", "answer": "done"}],
    }


def test_sources_reject_a_list_of_valid_labels():
    with pytest.raises(TypeError, match="tuple of nonempty source identifiers"):
        Context({}, sources=["east"])


def test_sources_reject_truthy_nonstring_label():
    with pytest.raises(TypeError, match="tuple of nonempty source identifiers"):
        Context({}, sources=(17,))


def test_sources_retain_valid_nonempty_labels():
    assert Context({}, sources=("east",)).sources == ("east",)


def test_memory_rejects_bool_even_though_it_compares_as_one():
    with pytest.raises(ValueError, match="positive integer"):
        Memory(capacity=True)


def test_scoped_memory_view_is_its_own_delegate():
    memory = Memory()
    with _context._isolated_memory():
        scope = _context._memory_scope.get()
        view = memory._view_in(scope)
        assert view is not memory
        assert view._view_in(scope) is view


def test_memory_reads_the_local_revision_and_entries():
    memory = Memory()
    with _context._isolated_memory():
        memory.remember(RunResult(execution_id="local"))
        revision, entries = memory._snapshot()
        assert revision == 1
        assert [entry["execution_id"] for entry in entries] == ["local"]
        assert memory.read() == entries


class ExactPath(type(Path())):
    """Model case-sensitive checkout lookup even on a case-insensitive volume."""

    def is_file(self):
        return super().is_file() and self.name in {p.name for p in self.parent.iterdir()}


def test_checkout_requirements_take_precedence_with_exact_paths(tmp_path, monkeypatch):
    project = tmp_path / "checkout"
    package = project / "src" / "agentic_systems"
    package.mkdir(parents=True)
    (project / "pyproject.toml").write_text(
        '[project]\ndependencies = ["core>=1"]\n'
        '[project.optional-dependencies]\n'
        'demo = ["addon==2"]\ndev = ["lint"]\nall = ["extras"]\n', encoding="utf-8",
    )
    monkeypatch.setattr(_doctor, "Path", ExactPath)
    monkeypatch.setattr(_doctor, "sdk_file", str(package / "__init__.py"))
    source, groups = _doctor._requirements(None)
    assert source == "pyproject.toml"
    assert groups == {"": [Requirement("core>=1")], "demo": [Requirement("addon==2")]}


def test_wheel_requirements_keep_only_matching_runtime_extras(tmp_path, monkeypatch):
    monkeypatch.setattr(_doctor, "sdk_file", str(tmp_path / "site" / "pkg" / "__init__.py"))
    metadata = Message()
    for extra in ("dev", "all", "demo", "other"):
        metadata["Provides-Extra"] = extra
    wheel = SimpleNamespace(
        version=_doctor.__version__, metadata=metadata,
        requires=["core>=1", 'addon==2; extra == "demo"'],
    )
    source, groups = _doctor._requirements(wheel)
    assert source == "Requires-Dist"
    assert groups == {
        "": [Requirement("core>=1")],
        "demo": [Requirement('addon==2; extra == "demo"')],
        "other": [],
    }


def test_other_distribution_version_has_no_current_requirements(tmp_path, monkeypatch):
    monkeypatch.setattr(_doctor, "sdk_file", str(tmp_path / "site" / "pkg" / "__init__.py"))
    assert _doctor._requirements(SimpleNamespace(version="0.0.1")) == ("unavailable", {})


def test_incompatible_importable_alias_reports_every_field_and_fix(monkeypatch):
    imported = []
    monkeypatch.setattr(_doctor, "metadata", SimpleNamespace(version=lambda name: "1.0"))
    monkeypatch.setattr(_doctor, "import_module", imported.append)
    actual = _doctor._probe(Requirement("openai-agents>=2"))
    assert imported == ["agents"]
    assert actual == {
        "distribution": "openai-agents", "module": "agents", "required_version": ">=2",
        "installed_version": "1.0", "version_ok": False, "import_ok": True, "import_error": None,
        "status": "incompatible", "reason": "openai-agents 1.0 does not satisfy >=2",
        "install_argv": [sys.executable, "-m", "pip", "install", "openai-agents>=2"],
    }


def test_missing_distribution_and_module_require_installation(monkeypatch):
    def absent(name):
        raise PackageNotFoundError(name)

    def missing(name):
        raise ModuleNotFoundError(name)

    monkeypatch.setattr(_doctor, "metadata", SimpleNamespace(
        version=absent, PackageNotFoundError=PackageNotFoundError,
    ))
    monkeypatch.setattr(_doctor, "import_module", missing)
    monkeypatch.setattr(_doctor, "_present", lambda name: False)
    result = _doctor._probe(Requirement("demo>=3"))
    assert result["status"] == "missing"
    assert result["install_argv"] == [sys.executable, "-m", "pip", "install", "demo>=3"]


def test_report_missing_parser_and_distribution_keep_diagnostic_schema(monkeypatch):
    def absent(name):
        raise PackageNotFoundError(name)

    def parse(distribution):
        assert distribution is None
        raise ModuleNotFoundError(name="packaging")

    monkeypatch.setattr(_doctor, "metadata", SimpleNamespace(
        distribution=absent, PackageNotFoundError=PackageNotFoundError,
    ))
    monkeypatch.setattr(_doctor, "_present", lambda name: False)
    monkeypatch.setattr(_doctor, "_requirements", parse)
    row = _doctor.report()
    assert row["distribution_version"] is None
    assert row["requirements_source"] == "unavailable"
    assert row["dependencies"] == {"packaging": {
        "distribution": "packaging", "module": "packaging", "required": True, "extras": [],
        "status": "missing", "import_ok": False, "import_error": "ModuleNotFoundError",
        "version_ok": None, "required_version": None, "installed_version": None,
        "install_argv": [sys.executable, "-m", "pip", "install", "packaging"],
    }}


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    amount: int


class Reply(BaseModel):
    total: int


def calculate(payload: Request, *, context: Context) -> dict:
    return {"total": payload.amount + context.data.get("offset", 0)}


def increment(value: int) -> dict:
    return {"total": value + 1}


def test_tool_infers_function_name_and_preserves_callable():
    operation = _tools.tool(increment)
    assert operation.name == "increment"
    assert operation.run({"value": 8}).data == {"total": 9}


def test_transport_alias_and_both_model_schemas_survive_instrumentation():
    operation = _tools.transport_tool(
        calculate, name="remote_total", input_schema=Request, output_schema=Reply, receipt=lambda: None,
    )
    assert operation.inspect() == {
        "name": "remote_total", "description": "Explicitly authorized remote Tool remote_total",
        "input_schema": Request.model_json_schema(), "output_schema": Reply.model_json_schema(),
        "metadata": {"retryable": False},
    }


def test_transport_collection_materializes_once_in_order():
    left = _tools.tool(increment)
    right = _tools.tool(increment, name="second")
    result = _tools.transport_tools(iter([right, left]))
    assert len(result) == 2
    assert result[0] is right and result[1] is left


def test_engine_exposes_evaluated_business_annotations_without_context():
    native = _tools._Tool("explicit_alias", "Local total", calculate, Request, Reply)
    engine = native._to_engine()
    assert engine.name == "explicit_alias"
    assert engine.input_schema is Request
    assert engine.output_schema is Reply
    assert engine.function.__annotations__ == {"payload": Request, "return": dict}


def test_engine_rejects_model_incompatible_with_annotated_parameter():
    native = _tools._Tool("invalid", "Invalid signature", increment, Request, Reply)
    with pytest.raises(TypeError, match="single-parameter Tool with input_schema receives that Pydantic model"):
        native._to_engine()


def test_engine_supports_unannotated_model_parameter():
    def untyped(payload) -> dict:
        return {"total": payload.amount}

    native = _tools._Tool("total", "", untyped, Request, Reply)
    assert native._to_engine().run({"amount": 11}).data == {"total": 11}


def test_engine_without_model_accepts_a_single_scalar_parameter():
    native = _tools._Tool("next", "", increment)
    assert native._to_engine().run({"value": 12}).data == {"total": 13}


def test_invocation_reports_explicit_alias_and_context_evidence():
    operation = _tools.tool(calculate, name="add_offset", input_schema=Request, output_schema=Reply)
    context = Context({"offset": 7}, sources=("request", "profile"))
    result = operation.run({"amount": 5}, context=context)
    assert result.ok and result.data == {"total": 12}
    assert result.meta["name"] == "add_offset"
    assert result.meta["kind"] == "tool"
    assert result.meta["context"] == {"fingerprint": context.fingerprint, "sources": ["request", "profile"]}


def test_invocation_requires_a_native_context():
    operation = _tools.tool(increment)
    with pytest.raises(TypeError, match="^Tool context must be a Context or None$"):
        operation.run({"value": 4}, context={"offset": 7})


def test_async_invocation_keeps_arguments_and_explicit_context():
    operation = _tools.tool(calculate, input_schema=Request, output_schema=Reply)
    context = Context({"offset": 9}, sources=("async",))
    result = asyncio.run(operation.arun({"amount": 4}, context=context))
    assert result.ok and result.data == {"total": 13}
    assert result.meta["context"] == {"fingerprint": context.fingerprint, "sources": ["async"]}


def test_graph_call_binds_model_fields_only_and_rejects_state_injection():
    operation = _tools.tool(calculate, input_schema=Request, output_schema=Reply)
    state = {"amount": 31, "context": {"offset": 100}, "unrelated": True}
    assert operation(state) == {"total": 31}


def test_graph_call_without_schema_projects_function_parameters():
    operation = _tools.tool(increment)
    assert operation({"value": 41, "unused": 100}) == {"total": 42}


def test_skill_preserves_defaults_and_forwards_operations_to_engine():
    operation = _tools.tool(increment)
    collection = _tools.skill(name="basic", tools=(operation,), metadata={"local": True})
    assert collection.inspect() == {
        "name": "basic", "description": "", "instructions": "", "version": "0.1.0",
        "tools": [operation.inspect()], "metadata": {"local": True},
    }
    engine_operation, = collection._to_engine().tools
    assert engine_operation.name == "increment"
    assert engine_operation.run({"value": 7}).data == {"total": 8}


def test_skill_requires_a_nonblank_name():
    with pytest.raises(ValueError, match="^Skill name is required$"):
        _tools.skill(name=" ")


def test_skill_rejects_duplicate_operation_identity():
    operation = _tools.tool(increment)
    with pytest.raises(ValueError, match="^Duplicate Tool identity in Skill$"):
        _tools.skill(name="basic", tools=(operation, operation))


def test_module_cleanup_has_exact_package_boundaries(monkeypatch):
    registry = dict.fromkeys(("demo", "demo.skill", "demo.tools.child", "demo_extra", "keep"))
    monkeypatch.setattr(_tools, "sys", SimpleNamespace(modules=registry))
    _tools._remove_modules("demo")
    assert registry == {"demo_extra": None, "keep": None}


def test_invalid_skill_cleans_up_the_entire_imported_package(tmp_path):
    (tmp_path / "SKILL.md").write_text("# Empty", encoding="utf-8")
    (tmp_path / "skill.py").write_text("missing_factory = True\n", encoding="utf-8")
    previous = {k for k in sys.modules if k.startswith("_loaded_skill_")}
    try:
        with pytest.raises(ValueError, match="skill.py must define build_skill"):
            _tools.load_skill(tmp_path)
        assert {k for k in sys.modules if k.startswith("_loaded_skill_")} == previous
    finally:
        for key in tuple(sys.modules):
            if key.startswith("_loaded_skill_") and key not in previous:
                sys.modules.pop(key, None)


def test_loaded_skill_keeps_lazy_imports_alive_and_owns_exact_cleanup(tmp_path, monkeypatch):
    (tmp_path / "SKILL.md").write_text("# Local", encoding="utf-8")
    (tmp_path / "__init__.py").write_text("BIAS = 6\n", encoding="utf-8")
    (tmp_path / "skill.py").write_text(
        "from agentic_systems import skill, tool\n"
        "from . import BIAS\n"
        "def build_skill():\n"
        "    @tool\n"
        "    def add(value: int) -> dict:\n"
        "        from .later import STEP\n"
        "        return {'total': value + BIAS + STEP}\n"
        "    return skill(name='local', tools=(add,))\n", encoding="utf-8",
    )
    (tmp_path / "later.py").write_text("STEP = 2\n", encoding="utf-8")
    # Capture the finalizer at its registration boundary, avoiding collection timing.
    registrations = []

    def register(owner, callback, *args):
        registrations.append((owner, callback, args))

    monkeypatch.setattr(_tools, "Path", ExactPath)
    monkeypatch.setattr(_tools, "weakref", SimpleNamespace(finalize=register))
    previous = {k for k in sys.modules if k.startswith("_loaded_skill_")}
    try:
        operation, = _tools.load_skill(str(tmp_path)).tools
        package, = {k for k in sys.modules if k.startswith("_loaded_skill_") and "." not in k} - previous
        assert operation._function.__module__ == package + ".skill"
        assert sys.modules[package + ".skill"].BIAS == 6
        assert operation.run({"value": 3}).data == {"total": 11}
        (owner, callback, args), = registrations
        assert owner is not None and owner is operation._module_owner
        assert callback is _tools._remove_modules and args == (package,)
        callback(*args)
        assert not any(k == package or k.startswith(package + ".") for k in sys.modules)
    finally:
        for key in tuple(sys.modules):
            if key.startswith("_loaded_skill_") and key not in previous:
                sys.modules.pop(key, None)
