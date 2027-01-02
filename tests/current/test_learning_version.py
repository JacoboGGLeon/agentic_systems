"""Release targets can move independently of recorded evidence."""
import json
from pathlib import Path
import runpy

import pytest


checks = runpy.run_path(str(Path(__file__).parents[2] / "scripts/check_learning_docs.py"))
check_page = checks["check_page_version"]


def test_mcp_appendix_is_reviewed_separately_from_frozen_walkthrough(monkeypatch):
    root = Path(__file__).resolve().parents[2]
    read = Path.read_bytes

    def altered(path):
        data = read(path)
        return data + b"Unexpected 2.4.0 content" if path == root / "README.md" else data

    monkeypatch.setattr(Path, "read_bytes", altered)
    with pytest.raises(ValueError, match="changed MCP appendix"):
        checks["learning_profile"](root)


@pytest.mark.parametrize("text", [
    "# Agentic Systems 2.1.0",
    "# Agentic Systems 2.3.0",
    "The current SDK release is 2.1.0",
    "The current SDK is 2.2.0.dev1",
])
def test_stale_active_version(tmp_path, text):
    with pytest.raises(AssertionError):
        check_page(tmp_path / "guide.md", text, "2.2.0")


def test_release_pages_follow_minor_version(tmp_path):
    assert checks["release_pages"](tmp_path, "2.2.0") == {
        tmp_path / "docs/RELEASE_NOTES_220.md",
        tmp_path / "docs/VALIDATION_220.md",
    }


def test_recorded_versions_are_independent_of_target(tmp_path):
    page = tmp_path / "viewer.md"
    metadata = {"agentic_systems": {"recorded_sdk_version": "2.1.8", "target_sdk_version": "2.2.0"}}
    page.with_suffix(".ipynb").write_text(json.dumps({"metadata": metadata}), encoding="utf-8")
    check_page(page, "# Outputs 2.1.8", "2.2.0")
    with pytest.raises(AssertionError):
        check_page(page, "# Outputs 2.2.0", "2.2.0")
    record = tmp_path / "skills/agentic-systems/references/ada-validation.md"
    check_page(record, "# Published-wheel ADA validation · 2.1.11 target", "2.2.0")
    with pytest.raises(AssertionError):
        check_page(record, "# Published-wheel ADA validation · 2.2.0 target", "2.2.0")
