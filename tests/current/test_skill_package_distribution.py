"""Regression: the SDK's own authoring bundle must fit its package profile."""
import json
from pathlib import Path

import agentic_systems as toolkit
from agentic_systems import _skill_distribution as distribution
from agentic_systems.cli import main


def test_bundled_authoring_export_is_loadable_with_original_resources(tmp_path):
    installed_copy = distribution.install_skill(tmp_path / "agentic-systems")
    package = toolkit.SkillPackage(installed_copy)
    assert package.metadata["name"] == "agentic-systems"
    instructions = package.read_instructions()
    assert "2.3.0rc1" in instructions and "SkillPackage" in instructions
    original = {"assets/eval_recipes.py", "assets/first_tool.py",
                "references/actor-recipes.md", "references/ada-validation.md",
                "references/execution-results.md"}
    assert original <= set(distribution.skill_info()["files"])
    assert "Portable Skill packages" in package.read_reference("references/skill-packages.md")
    logo = (installed_copy / "assets/logo_agentic_systems.png").read_bytes()
    assert logo.startswith(b"\x89PNG\r\n\x1a\n") and len(logo) == 377932
    exported = distribution.export_skill(tmp_path / "cli.zip")
    imported = toolkit.SkillPackage(exported)
    assert imported.read_instructions() == instructions
    roundtrip = imported.export(tmp_path / "verified.zip")
    assert toolkit.SkillPackage(roundtrip).verify()


def test_cli_bundle_identity_and_separate_wallet_companion(tmp_path, capsys):
    assert main(["skill", "info"]) == 0
    info = json.loads(capsys.readouterr().out)
    assert info["sdk_version"] == toolkit.__version__
    assert "references/skill-packages.md" in info["files"]
    assert all("wallet" not in name.lower() for name in info["files"])
    wallet = Path(__file__).resolve().parents[2] / "examples/skill_packages_interop/agentic-wallet"
    package = toolkit.SkillPackage(wallet)
    assert package.metadata["name"] == "agentic-wallet"
    assert (wallet / "assets/agentic-wallet.png").stat().st_size == 435542
    assert toolkit.SkillPackage(package.export(tmp_path / "wallet.zip")).verify()
