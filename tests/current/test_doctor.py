"""Offline checks for the source and installed CLI."""

import json
import sys
from email.message import Message
from importlib import metadata
from pathlib import Path
from types import SimpleNamespace

from packaging.requirements import Requirement

import agentic_systems as sdk
from agentic_systems import _doctor
from agentic_systems.cli import main


def test_doctor_requirement_parity(monkeypatch, capsys):
    assert main(["doctor"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["interpreter"] == sys.executable
    assert report["sdk_path"] == sdk.__file__
    assert report["distribution"] == "agentic-systems"
    flags = report["optional_dependencies"]
    assert set(flags) == {"langgraph", "openai", "openai-agents", "strands", "bedrock", "mcp"}
    assert all(type(value) is bool for value in flags.values())

    # Compare the wheel's Requires-Dist with the checkout, even in installed tests.
    source = Path(__file__).parents[2] / "src/agentic_systems/__init__.py"
    monkeypatch.setattr(_doctor, "sdk_file", str(source))
    origin, groups = _doctor._requirements(None)
    assert origin == "pyproject.toml"
    expected = {req.name for items in groups.values() for req in items}
    assert report["dependencies"].keys() == expected
    for group, items in groups.items():
        for req in items:
            row = report["dependencies"][req.name]
            assert row["distribution"] == req.name
            assert row["requirements_by_extra"][group] == str(req.specifier)
            assert row["required"] == (group == "")
            if group:
                assert group in row["extras"]
    graph = report["dependencies"]["langgraph"]
    assert graph["installed_version"] == metadata.version("langgraph")
    assert graph["import_ok"] and graph["import_error"] is None
    assert report["dependencies"]["openai-agents"]["module"] == "agents"
    assert report["dependencies"]["strands-agents"]["module"] == "strands"
    if sdk.__file__ != str(source):
        assert report["requirements_source"] == "Requires-Dist"
        assert report["distribution_version"] == sdk.__version__


def test_no_unrelated_metadata(monkeypatch):
    def missing(name):
        raise metadata.PackageNotFoundError(name)

    monkeypatch.setattr(_doctor, "sdk_file", "/site-packages/agentic_systems/__init__.py")
    monkeypatch.setattr(metadata, "distribution", missing)
    report = _doctor.report()
    assert report["distribution_version"] is None
    assert report["requirements_source"] == "unavailable"
    assert report["dependencies"] == {}
    assert _doctor._requirements(SimpleNamespace(version="2.0.0")) == ("unavailable", {})


def test_doctor_can_diagnose_its_own_missing_parser(monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, "packaging.requirements", None)
    assert main(["doctor"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["requirements_source"] == "unavailable"
    row = report["dependencies"]["packaging"]
    assert row["required"] and not row["import_ok"]
    assert row["install_argv"] == [sys.executable, "-m", "pip", "install", "packaging"]


def test_installed_requirements_use_active_markers(monkeypatch):
    monkeypatch.setattr(_doctor, "sdk_file", "/site-packages/agentic_systems/__init__.py")
    headers = Message()
    headers["Provides-Extra"] = "bedrock"
    headers["Provides-Extra"] = "dev"
    distribution = SimpleNamespace(
        version=sdk.__version__, metadata=headers,
        requires=["langgraph>=1", 'boto3; extra == "bedrock"', 'pytest; extra == "dev"',
                  'future; python_version >= "9"'],
    )
    origin, groups = _doctor._requirements(distribution)
    assert origin == "Requires-Dist"
    assert {key: [item.name for item in items] for key, items in groups.items()} == {
        "": ["langgraph"], "bedrock": ["boto3"]
    }


def test_probe_distinguishes_module_and_distribution(monkeypatch):
    def broken(module):
        print("provider banner")
        raise ImportError("private detail")

    monkeypatch.setattr(_doctor, "import_module", broken)
    row = _doctor._probe(Requirement("typing-extensions>=4"))
    assert row["module"] == "typing_extensions"
    assert row["installed_version"] and not row["import_ok"] and row["status"] == "broken"
    assert row["import_error"] == "ImportError"
    assert "private detail" not in json.dumps(row)
    missing = _doctor._probe(Requirement("nonexistent-sdk-test-package"))
    assert missing["installed_version"] is None and missing["status"] == "missing"


def test_doctor_preserves_presence_and_explains_conflicts(monkeypatch, capsys):
    original_version = metadata.version
    original_import = _doctor.import_module

    def version(name):
        if name == "langgraph":
            return "1.0.7"
        if name == "openai-agents":
            return "0.18.3"
        if name == "strands-agents":
            raise metadata.PackageNotFoundError(name)
        return original_version(name)

    def load(module):
        if module == "agents":
            raise OSError("native extension failed")
        if module == "strands":
            raise ModuleNotFoundError(module)
        return original_import(module)

    monkeypatch.setattr(metadata, "version", version)
    monkeypatch.setattr(_doctor, "import_module", load)
    monkeypatch.setattr(_doctor, "_present", lambda name: name != "strands")
    assert main(["doctor"]) == 0
    report = json.loads(capsys.readouterr().out)
    flags, rows = report["optional_dependencies"], report["dependencies"]
    assert flags["langgraph"] and flags["openai-agents"] and not flags["strands"]
    graph = rows["langgraph"]
    assert graph["required"] and graph["import_ok"] and not graph["version_ok"]
    assert graph["status"] == "incompatible"
    assert "1.0.7" in graph["reason"] and graph["required_version"] in graph["reason"]
    command = graph["install_argv"]
    assert command[:-1] == [sys.executable, "-m", "pip", "install"]
    assert Requirement(command[-1]) == Requirement("langgraph>=1.2.11,<2")
    assert rows["strands-agents"]["status"] == "missing"
    assert not rows["strands-agents"]["required"]
    assert rows["openai-agents"]["status"] == "broken"
    assert rows["openai-agents"]["import_error"] == "OSError"
    assert not rows["openai-agents"]["required"]


def test_unversioned_or_invalid_distribution(monkeypatch):
    assert _doctor._probe(Requirement("sys"))["status"] == "unmanaged"
    monkeypatch.setattr(metadata, "version", lambda name: "invalid")
    assert _doctor._probe(Requirement("sys>=1"))["status"] == "incompatible"
    monkeypatch.setitem(sys.modules, "test_missing_spec", SimpleNamespace(__spec__=None))
    assert not _doctor._present("test_missing_spec")
