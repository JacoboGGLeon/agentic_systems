"""Offline installed-wheel smoke, optionally exercising real local Wallet 1.5.0."""
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tutorials"))
from _offline import enforce_offline, blocked_attempts  # noqa: E402

enforce_offline()
import agentic_systems as toolkit  # noqa: E402

assert "site-packages" in Path(toolkit.__file__).parts
package = toolkit.SkillPackage(ROOT / "examples/skill_packages_tokyo/tokyo-quote")


@toolkit.tool
def quote(portions: int) -> dict:
    """Quote fictional bread portions."""
    return {"total": portions * 3}


actor = toolkit.Agent("tokyo", skills=(package.bind(tools=(quote,)),),
                      runtime=toolkit.runtime(provider="python-runtime"))
if "--wallet" in sys.argv:
    import agentic_wallet as wallet
    from packaging.requirements import Requirement
    assert wallet.__version__ == "1.5.0"
    requirement = next(Requirement(value) for value in importlib.metadata.requires("agentic-wallet")
                       if Requirement(value).name == "agentic-systems")
    assert not requirement.specifier.contains("2.3.0")
    with tempfile.TemporaryDirectory() as temporary:
        with wallet.capture(path=Path(temporary) / "wallet") as capture:
            result = actor.run({"portions": 4})
        assert result.ok and result.data == {"total": 12}
        assert capture.history().total == 1
        execution = wallet.open(path=Path(temporary) / "wallet").execution(result.execution_id)
        assert execution.output == {"total": 12}
        print(json.dumps({"wallet": wallet.__version__, "local_capture": "PASS",
                          "systems_requirement": str(requirement),
                          "resolver_allows_2.3.0": False}))
else:
    assert all(importlib.util.find_spec(name) is None
               for name in ("openai", "boto3", "strands", "agents", "mcp", "a2a"))
    result = actor.run({"portions": 4})
    assert result.ok and result.data == {"total": 12}
    import runpy
    runpy.run_path(str(ROOT / "examples/skill_packages_tokyo/application.py"), run_name="__main__")
    print(json.dumps({"installed_core": "PASS", "optional_sdks_present": False}))
assert blocked_attempts() == 0
print("Offline guard: blocked attempts=0; real inference requests=0")
