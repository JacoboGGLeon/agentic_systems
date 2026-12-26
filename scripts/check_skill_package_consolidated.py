"""Validate installed core, bundled Systems and separate PNG companions offline."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tutorials"))
from _offline import blocked_attempts, enforce_offline  # noqa: E402

enforce_offline()
import agentic_systems as toolkit  # noqa: E402
from agentic_systems import _skill_distribution as distribution  # noqa: E402
import pydantic  # noqa: E402


def check(destination):
    assert "site-packages" in Path(toolkit.__file__).parts
    assert toolkit.__version__ == "2.3.0rc1"
    assert all(importlib.util.find_spec(name) is None for name in
               ("openai", "boto3", "agents", "strands", "mcp", "a2a", "agentic_wallet"))
    destination.mkdir(parents=True)  # Never replace artifacts or evidence.
    install = destination / "installed-copy/agentic-systems"
    distribution.install_skill(install)
    cli_zip = distribution.export_skill(destination / "authoring-cli.zip")
    packages = destination / "packages"
    packages.mkdir()
    sources = {"agentic-systems": install,
               "agentic-wallet": ROOT / "examples/skill_packages_interop/agentic-wallet"}
    assert len(distribution.skill_info()["files"]) == 16
    assert toolkit.SkillPackage(cli_zip).metadata["name"] == "agentic-systems"

    @toolkit.tool
    def quote(count: int) -> dict:
        """Quote synthetic Tokyo units without external effects."""
        assert count == 2
        return {"total": 6}

    class State(pydantic.BaseModel):
        count: int
        total: int = 0

    class CountInput(pydantic.BaseModel):
        count: int

    cases = []
    for name, source in sources.items():
        package = toolkit.SkillPackage(source)
        output = package.export(packages / f"{name}.zip")
        assert toolkit.SkillPackage(output).verify()
        for kind, path in (("directory", source), ("zip", output)):
            package = toolkit.SkillPackage(path)
            bound = package.bind(tools=(quote,))
            assert bound.tools == (quote,)
            assert type(bound) is type(toolkit.skill(name="control", tools=(quote,)))
            actor = toolkit.Agent("tokyo", skills=(bound,),
                                  runtime=toolkit.runtime(provider="python-runtime", max_retries=0))
            graph = toolkit.Graph(State)
            graph.add_node("quote", actor, input_schema=CountInput)
            graph.add_edge(toolkit.START, "quote")
            graph.add_edge("quote", toolkit.END)
            result = toolkit.System("consolidated", graph=graph).run({"count": 2}, timeout_s=5)
            assert result.ok and result.data == {"count": 2, "total": 6}
            assert result.check_invariants().ok
            events = [event for node in result.walk() for event in node.tool_events
                      if event.name == "quote" and event.ok]
            assert len(events) == 1 and events[0].input == {"count": 2}
            cases.append({"name": name, "input_kind": kind, "status": "PASS",
                          "state": result.data, "tool_executions": 1, "lineage": "PASS"})

    logos = {}
    for name, source in sources.items():
        filename = "logo_agentic_systems.png" if name == "agentic-systems" else "agentic-wallet.png"
        data = (source / "assets" / filename).read_bytes()
        assert data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) < 1024 * 1024
        logos[name] = {"bytes": len(data), "dimensions": struct.unpack(">II", data[16:24]),
                       "sha256": hashlib.sha256(data).hexdigest()}
    assert blocked_attempts() == 0
    report = {"status": "PASS", "version": toolkit.__version__,
              "installed_file": str(Path(toolkit.__file__).resolve()),
              "core_only": True, "bundled_resources": 16, "cases": cases, "logos": logos,
              "wallet_python_sdk_installed": False, "new_inference_requests": 0,
              "package_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in packages.iterdir()},
              "integrity_is_trust": False}
    (destination / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    check(parser.parse_args().destination.resolve())
