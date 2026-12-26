"""Release targets can move independently of recorded evidence."""
import json
from pathlib import Path
import runpy

import pytest


checks = runpy.run_path(str(Path(__file__).parents[2] / "scripts/check_learning_docs.py"))
check_page = checks["check_page_version"]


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


def test_release_candidate_version_is_checked_without_truncation(tmp_path):
    check_page(tmp_path / 'guide.md', '# SDK 2.3.0rc1', '2.3.0rc1')
    for text in ('# SDK 2.3.0', '# SDK 2.3.0rc2', 'The current SDK is 2.3.0rc2'):
        with pytest.raises(AssertionError):
            check_page(tmp_path / 'guide.md', text, '2.3.0rc1')
    assert checks['SDK_PIN'].findall('agentic-systems==2.3.0rc1') == ['2.3.0rc1']
    assert checks['release_pages'](tmp_path, '2.3.0rc1') == {
        tmp_path / 'docs/RELEASE_NOTES_230.md', tmp_path / 'docs/VALIDATION_230.md',
    }


def test_frozen_authoring_fixture_tampering_is_rejected(tmp_path):
    import hashlib
    base = tmp_path / 'examples/skill_packages_interop/agentic-wallet'
    names = ('SKILL.md', 'agents/openai.yaml', 'assets/agentic-wallet.png', 'references/api-notes.md')
    for name in names:
        path = base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'historical fixture')
    manifest = {'role': 'frozen-authoring-interoperability-input',
                'sha256': {name: hashlib.sha256((base / name).read_bytes()).hexdigest() for name in names}}
    (base.parent / 'provenance.json').write_text(json.dumps(manifest))
    assert len(checks['frozen_fixture_pages'](tmp_path)) == 2
    (base / 'SKILL.md').write_bytes(b'changed')
    with pytest.raises(AssertionError):
        checks['frozen_fixture_pages'](tmp_path)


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


@pytest.mark.parametrize('source', [
    "assert toolkit.__version__ == '2.2.0'",
    "assert version('agentic-systems') == '2.2.0', 'Restart kernel.'",
    "assert '2.2.0' == version('agentic-systems')",
])
def test_stale_notebook_sdk_assertions_are_rejected(tmp_path, source):
    with pytest.raises(AssertionError):
        checks['check_notebook_sdk_assertions'](tmp_path / 'demo.ipynb', source, '2.3.0rc1')


def test_notebook_sdk_assertions_preserve_unrelated_and_recorded_versions(tmp_path):
    checks['check_notebook_sdk_assertions'](tmp_path / 'demo.ipynb',
        "assert version('agentic-systems') == '2.3.0rc1'\n"
        "recorded_sdk_version = '2.2.0'\n"
        "assert version('another-package') == '2.2.0'", '2.3.0rc1')
