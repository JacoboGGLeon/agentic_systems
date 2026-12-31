"""Dependency-report boundary, synthetic metadata/imports only; not provider CLI."""

from email.message import Message
from importlib import metadata
import json
import os
import subprocess
import sys
from types import SimpleNamespace

from packaging.requirements import Requirement
import packaging.markers
import pytest

try:
    import tomllib
except ImportError:
    import tomli as tomllib

from agentic_systems import _doctor as doctor


@pytest.fixture(autouse=True)
def synthetic_boundary(monkeypatch, tmp_path):
    state = SimpleNamespace(
        versions={},
        errors={},
        present=set(),
        imports=[],
        distribution=None,
        parsers=[],
        process_attempts=[],
    )

    def version(name):
        if name not in state.versions:
            raise metadata.PackageNotFoundError(name)
        return state.versions[name]

    def load(name):
        if name in ("tomli", "tomllib"):
            state.parsers.append(name)
            return tomllib
        assert name in {
            "fixture_demo",
            "fixture_shared",
            "fixture_extra",
            "agents",
            "strands",
        }
        state.imports.append(name)
        print("SYNTHETIC_IMPORT_BANNER")
        if name in state.errors:
            raise state.errors[name]("SYNTHETIC_IMPORT_DETAIL")
        return SimpleNamespace()

    def distribution(name):
        assert name == "agentic-systems"
        if state.distribution is None:
            raise metadata.PackageNotFoundError(name)
        return state.distribution

    def no_process(*args, **kwargs):
        state.process_attempts.append(True)
        raise AssertionError("No process permitted in dependency-report tests")

    monkeypatch.setattr(doctor.metadata, "version", version)
    monkeypatch.setattr(doctor.metadata, "distribution", distribution)
    monkeypatch.setattr(doctor, "import_module", load)
    monkeypatch.setattr(doctor, "_present", lambda name: name in state.present)
    monkeypatch.setattr(
        doctor, "sdk_file", str(tmp_path / "site-packages/agentic_systems/__init__.py")
    )
    monkeypatch.setattr(
        doctor,
        "sys",
        SimpleNamespace(version_info=sys.version_info, executable="synthetic-python"),
    )
    monkeypatch.setattr(subprocess, "Popen", no_process)
    monkeypatch.setattr(os, "system", no_process)
    # Marker fixtures use declared OS/Python metadata, not host probing/config.
    monkeypatch.setattr(
        packaging.markers,
        "default_environment",
        lambda: {
            "implementation_name": "cpython",
            "implementation_version": "3.14.8",
            "os_name": "synthetic",
            "platform_machine": "fixture",
            "platform_release": "fixture",
            "platform_system": "fixture",
            "platform_version": "fixture",
            "python_full_version": "3.14.8",
            "python_version": "3.14",
            "platform_python_implementation": "CPython",
        },
    )
    yield state
    assert state.process_attempts == []


@pytest.mark.parametrize(
    "installed,present,error,status,version_ok",
    [
        (None, False, None, "missing", False),
        (None, True, None, "unmanaged", False),
        ("0.5", True, None, "incompatible", False),
        ("invalid-version", True, None, "incompatible", False),
        ("1.5", True, OSError, "broken", True),
        ("1.5", True, None, "ok", True),
    ],
)
def test_probe_distinguishes_distribution_import_and_version_and_gives_safe_repair(
    synthetic_boundary, capsys, installed, present, error, status, version_ok
):
    state = synthetic_boundary
    if installed is not None:
        state.versions["fixture-demo"] = installed
    if present:
        state.present.add("fixture_demo")
    if error:
        state.errors["fixture_demo"] = error
    row = doctor._probe(Requirement('fixture-demo>=1; python_version >= "3.10"'))
    assert row["status"] == status and row["version_ok"] is version_ok
    assert row["import_ok"] is (error is None)
    assert row["import_error"] == (error.__name__ if error else None)
    assert row["distribution"] == "fixture-demo" and row["module"] == "fixture_demo"
    assert row["installed_version"] == installed and row["required_version"] == ">=1"
    if status in ("missing", "incompatible"):
        assert row["install_argv"] == [
            "synthetic-python",
            "-m",
            "pip",
            "install",
            "fixture-demo>=1",
        ]
    else:
        assert "install_argv" not in row
    assert state.imports == ["fixture_demo"]
    assert capsys.readouterr().out == ""
    assert "SYNTHETIC_IMPORT_DETAIL" not in json.dumps(row)


def source_project(tmp_path, monkeypatch, text):
    package = tmp_path / "src/agentic_systems"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(text, encoding="utf-8")
    monkeypatch.setattr(doctor, "sdk_file", str(package / "__init__.py"))


@pytest.mark.parametrize(
    "version,parser",
    [
        ((3, 10, 0, "final", 0), "tomli"),
        ((3, 11, 0, "final", 0), "tomllib"),
        ((3, 14, 8, "final", 0), "tomllib"),
    ],
)
def test_source_requirements_use_real_version_shape_and_filter_development_groups(
    synthetic_boundary, monkeypatch, tmp_path, version, parser
):
    source_project(
        tmp_path,
        monkeypatch,
        '[project]\nname="synthetic-東京"\ndependencies=["fixture-demo>=1"]\n'
        '[project.optional-dependencies]\nfeature=["fixture-extra>=2"]\n'
        'dev=["excluded-dev"]\nall=["excluded-all"]\n',
    )
    monkeypatch.setattr(
        doctor,
        "sys",
        SimpleNamespace(version_info=version, executable="synthetic-python"),
    )
    origin, groups = doctor._requirements(None)
    assert origin == "pyproject.toml"
    assert {key: [req.name for req in values] for key, values in groups.items()} == {
        "": ["fixture-demo"],
        "feature": ["fixture-extra"],
    }
    assert synthetic_boundary.parsers == [parser] and synthetic_boundary.imports == []


def distribution(*, extras=(), requires=()):
    headers = Message()
    for extra in extras:
        headers["Provides-Extra"] = extra
    return SimpleNamespace(
        version=doctor.__version__, metadata=headers, requires=requires
    )


def test_installed_metadata_without_extra_headers_has_an_empty_core_group(
    synthetic_boundary,
):
    origin, groups = doctor._requirements(distribution(requires=None))
    assert origin == "Requires-Dist" and groups == {"": []}


def test_installed_markers_keep_core_and_selected_extras_without_dev_all_or_unprovided_extra(
    synthetic_boundary,
):
    source = distribution(
        extras=("feature", "dev", "all"),
        requires=[
            "fixture-demo>=1",
            'fixture-extra>=2; extra == "feature"',
            'excluded-dev; extra == "dev"',
            'excluded-all; extra == "all"',
            'excluded-weird; extra == "XXXX"',
            'excluded-future; python_version >= "9"',
        ],
    )
    origin, groups = doctor._requirements(source)
    assert origin == "Requires-Dist"
    assert {key: [req.name for req in values] for key, values in groups.items()} == {
        "": ["fixture-demo"],
        "feature": ["fixture-extra"],
    }
    assert synthetic_boundary.imports == []


def test_non_source_project_file_does_not_override_installed_distribution_metadata(
    synthetic_boundary, monkeypatch, tmp_path
):
    (tmp_path / "pyproject.toml").write_text(
        '[project]\ndependencies=["not-the-installed-source"]\n', encoding="utf-8"
    )
    monkeypatch.setattr(
        doctor, "sdk_file", str(tmp_path / "site-packages/agentic_systems/__init__.py")
    )
    origin, groups = doctor._requirements(distribution(requires=["fixture-demo>=1"]))
    assert origin == "Requires-Dist" and [req.name for req in groups[""]] == [
        "fixture-demo"
    ]
    assert synthetic_boundary.parsers == []


@pytest.mark.parametrize(
    "metadata_value", [None, SimpleNamespace(version="not-the-candidate")]
)
def test_unavailable_or_other_version_metadata_cannot_certify_active_requirements(
    synthetic_boundary, metadata_value
):
    assert doctor._requirements(metadata_value) == ("unavailable", {})


def test_report_schema_keeps_capability_presence_separate_from_install_import_and_service_checks(
    synthetic_boundary,
):
    state = synthetic_boundary
    state.distribution = distribution(
        extras=("feature",),
        requires=[
            "fixture-shared>=1",
            'fixture-shared<2; extra == "feature"',
            'fixture-extra>=2; extra == "feature"',
        ],
    )
    state.versions.update({"fixture-shared": "1.5", "fixture-extra": "2.5"})
    state.present.update({"langgraph", "agents", "mcp"})
    report = doctor.report()
    assert set(report) == {
        "version",
        "scope",
        "services_checked",
        "inference_executed",
        "optional_dependencies",
        "interpreter",
        "sdk_path",
        "distribution",
        "distribution_version",
        "requirements_source",
        "dependencies",
    }
    assert report["scope"] == "installed-dependencies-only"
    assert report["services_checked"] is False and report["inference_executed"] is False
    assert report["version"] == report["distribution_version"] == doctor.__version__
    assert (
        report["distribution"] == "agentic-systems"
        and report["requirements_source"] == "Requires-Dist"
    )
    assert (
        report["interpreter"] == "synthetic-python"
        and report["sdk_path"] == doctor.sdk_file
    )
    assert report["optional_dependencies"] == {
        "langgraph": True,
        "openai": False,
        "openai-agents": True,
        "strands": False,
        "bedrock": False,
        "mcp": True,
    }
    assert "configured" not in report and "providers" not in report
    shared = report["dependencies"]["fixture-shared"]
    extra = report["dependencies"]["fixture-extra"]
    assert shared["required"] is True and extra["required"] is False
    assert shared["status"] == extra["status"] == "ok"
    assert shared["required_version"] == ">=1"
    assert extra["required_version"] == ">=2"
    assert shared["requirements_by_extra"] == {"": ">=1", "feature": "<2"}
    assert extra["requirements_by_extra"] == {"feature": ">=2"}
    assert shared["extras"] == extra["extras"] == ["feature"]
    assert state.imports == ["fixture_shared", "fixture_extra"]
    assert json.loads(json.dumps(report)) == report


@pytest.mark.parametrize(
    "parser,present",
    [("tomli", False), ("tomli", True), ("packaging", False), ("packaging", True)],
)
def test_missing_parser_report_is_actionable_typed_redacted_and_not_a_service_failure(
    synthetic_boundary, monkeypatch, parser, present
):
    if present:
        synthetic_boundary.present.add(parser)

    def missing(_):
        raise ImportError("SYNTHETIC_REQUIREMENT_DETAIL", name=parser)

    monkeypatch.setattr(doctor, "_requirements", missing)
    report = doctor.report()
    assert report["requirements_source"] == "unavailable" and set(
        report["dependencies"]
    ) == {parser}
    row = report["dependencies"][parser]
    assert set(row) == {
        "distribution",
        "module",
        "required",
        "extras",
        "status",
        "import_ok",
        "import_error",
        "version_ok",
        "required_version",
        "installed_version",
        "install_argv",
    }
    assert row["distribution"] == row["module"] == parser and row["required"] is True
    assert row["extras"] == [] and row["status"] == ("broken" if present else "missing")
    assert row["import_ok"] is False and row["import_error"] == "ImportError"
    assert (
        row["version_ok"] is row["required_version"] is row["installed_version"] is None
    )
    assert row["install_argv"] == ["synthetic-python", "-m", "pip", "install", parser]
    assert report["services_checked"] is report["inference_executed"] is False
    assert (
        "SYNTHETIC_REQUIREMENT_DETAIL" not in json.dumps(report)
        and synthetic_boundary.imports == []
    )


def test_no_distribution_report_does_not_claim_installed_or_configured_availability(
    synthetic_boundary,
):
    report = doctor.report()
    assert (
        report["distribution_version"] is None
        and report["requirements_source"] == "unavailable"
    )
    assert report["dependencies"] == {} and not any(
        report["optional_dependencies"].values()
    )
    assert report["services_checked"] is report["inference_executed"] is False
    assert synthetic_boundary.imports == []


def test_source_report_reads_utf8_even_when_locale_defaults_to_ascii(
    synthetic_boundary, monkeypatch, tmp_path
):
    """Simulate a non-UTF8 locale only for the checkout's TOML reader."""
    from pathlib import Path

    class AsciiDefaultPath(type(Path())):
        def read_text(self, encoding=None, **options):
            return super().read_text(encoding=encoding or "ascii", **options)

    source_project(
        tmp_path,
        monkeypatch,
        '# Tokyo 東京\n[project]\ndependencies=["fixture-demo>=1"]\n'
        '[project.optional-dependencies]\nfeature=["fixture-extra>=2"]\n',
    )
    monkeypatch.setattr(doctor, "Path", AsciiDefaultPath)
    report = doctor.report()
    assert report["requirements_source"] == "pyproject.toml"
    assert report["dependencies"]["fixture-demo"]["required"] is True
    assert report["dependencies"]["fixture-extra"]["extras"] == ["feature"]
    assert report["services_checked"] is report["inference_executed"] is False


def test_wheel_metadata_separates_empty_extra_from_selected_extras(synthetic_boundary):
    dist = distribution(
        requires=[
            'fixture-demo; extra == ""',
            'fixture-extra; extra == "feature"',
            'not-installed; extra == "unknown"',
        ]
    )
    dist.metadata["pRoViDeS-ExTrA"] = "feature"
    synthetic_boundary.distribution = dist
    report = doctor.report()
    deps = report["dependencies"]
    assert set(deps) == {"fixture-demo", "fixture-extra"}
    assert (
        deps["fixture-demo"]["required"] is True
        and deps["fixture-demo"]["extras"] == []
    )
    assert deps["fixture-extra"]["required"] is False and deps["fixture-extra"][
        "extras"
    ] == ["feature"]
    assert report["services_checked"] is report["inference_executed"] is False
