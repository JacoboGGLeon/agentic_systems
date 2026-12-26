"""Historical profiles require exact provenance, not blanket old-version waivers."""
import hashlib
import json
from pathlib import Path
import runpy

import pytest

module = runpy.run_path(str(Path(__file__).parents[2] / 'scripts/check_learning_docs.py'))


def fixture(tmp_path):
    (tmp_path / 'quality').mkdir()
    (tmp_path / 'src/agentic_systems').mkdir(parents=True)
    (tmp_path / 'src/agentic_systems/__init__.py').write_text('__version__ = "2.4.0.dev0"')
    data = b'# Historical 2.2.0\n'
    (tmp_path / 'guide.md').write_bytes(data)
    profile = {'format_version': 1, 'sdk_version': '2.4.0.dev0',
        'baseline_commit': '84c8ad9211e12d13234f8476ac7b0ee2592927a4', 'compatibility_claim': False,
        'historical': {'guide.md': {'version': '2.2.0', 'sha256': hashlib.sha256(data).hexdigest()}}}
    path = tmp_path / 'quality/learning-profiles.json'
    path.write_text(json.dumps(profile))
    return profile, path


def test_historical_target_needs_matching_bytes(tmp_path):
    fixture(tmp_path)
    assert module['learning_profiles'](tmp_path)['guide.md']['version'] == '2.2.0'
    (tmp_path / 'guide.md').write_text('# Changed historical content 2.2.0')
    with pytest.raises(AssertionError, match='Historical artifact changed'):
        module['learning_profiles'](tmp_path)


@pytest.mark.parametrize('key,value', [('format_version', 99), ('sdk_version', '2.5.0'),
                                      ('compatibility_claim', True)])
def test_unknown_or_misleading_profile_fails(tmp_path, key, value):
    profile, path = fixture(tmp_path)
    profile[key] = value
    path.write_text(json.dumps(profile))
    with pytest.raises(AssertionError):
        module['learning_profiles'](tmp_path)


def test_new_unclassified_page_stays_current(tmp_path):
    fixture(tmp_path)
    assert 'new-guide.md' not in module['learning_profiles'](tmp_path)
    with pytest.raises(AssertionError):
        module['check_page_version'](tmp_path / 'new-guide.md', '# Stale 2.2.0', '2.4.0.dev0')
