"""Local distribution and import checks for the doctor command."""

import sys
from contextlib import redirect_stdout
from importlib import import_module, metadata, util
from pathlib import Path

from . import __file__ as sdk_file, __version__


_MODULES = {"openai-agents": "agents", "strands-agents": "strands"}
_LEGACY = {
    "langgraph": "langgraph", "openai": "openai", "openai-agents": "agents",
    "strands": "strands", "bedrock": "boto3", "mcp": "mcp",
}


def _requirements(distribution):
    """Use the checkout's declarations when running uninstalled source."""
    from packaging.requirements import Requirement

    root = Path(sdk_file).resolve().parents[2]
    project = root / "pyproject.toml"
    if Path(sdk_file).parent.parent.name == "src" and project.is_file():
        tomllib = import_module("tomllib" if sys.version_info >= (3, 11) else "tomli")
        config = tomllib.loads(project.read_text(encoding="utf-8"))["project"]
        groups = {"": config["dependencies"], **config["optional-dependencies"]}
        return "pyproject.toml", {
            extra: [Requirement(raw) for raw in items]
            for extra, items in groups.items() if extra not in ("dev", "all")
        }
    if distribution is None or distribution.version != __version__:
        return "unavailable", {}
    extras = distribution.metadata.get_all("Provides-Extra", [])
    groups = {key: [] for key in ["", *extras] if key not in ("dev", "all")}
    for raw in distribution.requires or ():
        req = Requirement(raw)
        if req.marker is None or req.marker.evaluate({"extra": ""}):
            groups[""].append(req)
        else:
            for extra in extras:
                if extra in groups and req.marker.evaluate({"extra": extra}):
                    groups[extra].append(req)
    return "Requires-Dist", groups


def _present(module):
    try:
        return util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def _probe(req):
    from packaging.version import InvalidVersion, Version

    module = _MODULES.get(req.name, req.name.replace("-", "_"))
    try:
        installed = metadata.version(req.name)
    except metadata.PackageNotFoundError:
        installed = None
    error = None
    try:
        # Third-party banners must not corrupt the JSON stream.
        with redirect_stdout(None):
            import_module(module)
    except Exception as exc:
        error = type(exc).__name__
    try:
        compatible = installed is not None and req.specifier.contains(Version(installed))
    except InvalidVersion:
        compatible = False
    row = {
        "distribution": req.name, "module": module,
        "required_version": str(req.specifier), "installed_version": installed,
        "import_ok": error is None, "import_error": error, "version_ok": compatible,
    }
    if installed is None:
        row["status"] = "unmanaged" if _present(module) else "missing"
    elif not compatible:
        row["status"] = "incompatible"
        row["reason"] = f"{req.name} {installed} does not satisfy {req.specifier}"
    elif error:
        row["status"] = "broken"
    else:
        row["status"] = "ok"
    if row["status"] in ("missing", "incompatible"):
        # Use argv so paths containing spaces and shell operators in ranges are safe.
        target = str(req).split(";")[0].strip()
        row["install_argv"] = [sys.executable, "-m", "pip", "install", target]
    return row


def report():
    try:
        distribution = metadata.distribution("agentic-systems")
    except metadata.PackageNotFoundError:
        distribution = None
    flags = {name: _present(module) for name, module in _LEGACY.items()}
    checks = {}
    try:
        source, groups = _requirements(distribution)
    except ImportError as exc:
        # The requirement parser itself may be the missing dependency.
        source, groups = "unavailable", {}
        name = "tomli" if exc.name == "tomli" else "packaging"
        checks[name] = {
            "distribution": name, "module": name, "required": True, "extras": [],
            "status": "broken" if _present(name) else "missing",
            "import_ok": False, "import_error": type(exc).__name__,
            "version_ok": None, "required_version": None, "installed_version": None,
            "install_argv": [sys.executable, "-m", "pip", "install", name],
        }
    for extra, requirements in groups.items():
        for req in requirements:
            if req.name not in checks:
                checks[req.name] = {**_probe(req), "required": not extra, "extras": []}
            checks[req.name].setdefault("requirements_by_extra", {})[extra] = str(req.specifier)
            if extra:
                checks[req.name]["extras"].append(extra)
    return {
        "version": __version__, "scope": "installed-dependencies-only",
        "services_checked": False, "inference_executed": False,
        "optional_dependencies": flags,
        "interpreter": sys.executable, "sdk_path": sdk_file,
        "distribution": "agentic-systems",
        "distribution_version": distribution.version if distribution else None,
        "requirements_source": source, "dependencies": checks,
    }
