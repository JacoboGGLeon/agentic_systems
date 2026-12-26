"""Candidate CI checks the requested bytes without release or secret authority."""
from pathlib import Path
import hashlib
import json
import re

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]


def workflow(name):
    # BaseLoader keeps GitHub's `on` key as text rather than YAML 1.1 boolean.
    return yaml.load((ROOT / '.github/workflows' / name).read_text(encoding='utf-8'), Loader=yaml.BaseLoader)


@pytest.mark.parametrize('name', ['quality.yml', 'mutation.yml'])
def test_candidate_workflows_bind_head_and_have_read_only_authority(name):
    data = workflow(name)
    assert data['permissions'] == {'contents': 'read'}
    assert 'pull_request' in data['on'] and 'pull_request_target' not in data['on']
    assert data['on']['push']['branches'] == ['main']
    for job in data['jobs'].values():
        for step in job['steps']:
            if step.get('uses', '').startswith('actions/checkout@'):
                assert step['with']['ref'] == '${{ github.event.pull_request.head.sha || github.sha }}'
                assert step['with']['persist-credentials'] == 'false'
            command = step.get('run', '')
            assert not any(forbidden in command for forbidden in (
                'twine upload', 'gh release create', 'scripts/finalize_release.py',
                'scripts/seal_release.py', 'scripts/live_release_budget.py',
            ))
            assert re.search(r'\$\{\{\s*secrets\.', str(step)) is None


def test_quality_matrix_uses_same_built_artifact_and_keeps_integrity_job():
    jobs = workflow('quality.yml')['jobs']
    assert jobs['offline']['strategy']['matrix']['python-version'] == ['3.10', '3.11', '3.12', '3.13', '3.14']
    assert jobs['windows-portability']['strategy']['matrix']['python-version'] == ['3.10', '3.14']
    for name in ('offline', 'windows-portability', 'release-integrity'):
        assert jobs[name]['needs'] == 'build'
        downloads = [s for s in jobs[name]['steps'] if s.get('uses', '').startswith('actions/download-artifact@')]
        assert len(downloads) == 1 and downloads[0]['with']['name'] == 'current-candidate-bytes'
    integrity = '\n'.join(s.get('run', '') for s in jobs['release-integrity']['steps'])
    assert 'reference_resource_sha256' in integrity
    assert 'verify_logic' in integrity and 'git' in integrity and 'manifest' in integrity


def test_mutation_ci_uses_inherited_offline_runner_and_fresh_policy():
    job = workflow('mutation.yml')['jobs']['mutation']
    review = next(i for i, step in enumerate(job['steps']) if step.get('name') == 'Require reviewed RC mutation policy')
    install = next(i for i, step in enumerate(job['steps']) if 'pip install' in step.get('run', ''))
    assert review < install
    assert "policy.get('review_status') == 'REVIEWED'" in job['steps'][review]['run']
    assert 'type(count) is int and count >= (0 if discover else 1)' in job['steps'][review]['run']
    assert int(job['timeout-minutes']) <= 150
    commands = '\n'.join(s.get('run', '') for s in job['steps'])
    assert 'mutmut==3.10.0' in commands
    assert 'scripts/run_mutation_offline.py' in commands
    assert '--policy ../../mutation-policy-230.json --offline-run ..' in commands
    assert 'mutation-equivalents.json' not in commands
    assert '--max-children 2 --timeout 7200' in commands
    assert workflow('mutation.yml')['on']['workflow_dispatch']['inputs']['discover_catalogue']['default'] == 'false'
    assert "github.event_name == 'workflow_dispatch'" in job['env']['CATALOGUE_DISCOVERY']
    assert 'NEEDS_REVIEW' in commands and 'exit 2' in commands
    enforce = next(step for step in job['steps'] if step.get('name') == 'Enforce mutation result')
    assert '!(' in enforce['if'] and 'discover_catalogue' in enforce['if']


def execute_policy_precheck(tmp_path, monkeypatch, *, discover, reviewed, count, corrupt=False):
    """Run the actual stdlib CI precheck against explicitly synthetic source files."""
    paths = ['src/agentic_systems/' + name + '.py' for name in ('_configuration', '_contracts', '_results', '_skill_package')]
    hashes = {}
    for name in paths:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b'# synthetic fixture; never imported\n')
        hashes[name] = hashlib.sha256(target.read_bytes()).hexdigest()
    if corrupt:
        hashes[paths[0]] = '0' * 64
    (tmp_path / 'mutation-policy-230.json').write_text(json.dumps({'review_status': 'REVIEWED' if reviewed else 'UNREVIEWED_FAIL_CLOSED', 'versions': {'python': '3.14.8', 'mutmut': '3.10.0'}, 'mutants_by_file': dict.fromkeys(paths, count), 'source_sha256': hashes}), encoding='utf-8')
    (tmp_path / 'pyproject.toml').write_text('[tool.mutmut]\nonly_mutate=' + json.dumps(paths), encoding='utf-8')
    step = next(step for step in workflow('mutation.yml')['jobs']['mutation']['steps'] if step.get('name') == 'Require reviewed RC mutation policy')
    lines = step['run'].splitlines()
    assert lines[0] == "python - <<'PY'" and lines[-1] == 'PY'
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv('CATALOGUE_DISCOVERY', 'true' if discover else 'false')
    # CI deliberately runs this precheck on 3.14 before installing packages.
    # The cross-version test suite uses the same TOML parser API on 3.10.
    import sys
    if sys.version_info < (3, 11):
        import tomli
        monkeypatch.setitem(sys.modules, 'tomllib', tomli)
    exec(compile('\n'.join(lines[1:-1]), '<actual-ci-policy-precheck>', 'exec'), {})


@pytest.mark.parametrize('discover,reviewed,count,accepted', [(False, False, 0, False), (False, True, 1, True), (True, False, 0, True), (True, True, 1, True)])
def test_explicit_discovery_collects_without_granting_normal_policy_review(tmp_path, monkeypatch, discover, reviewed, count, accepted):
    if accepted:
        execute_policy_precheck(tmp_path, monkeypatch, discover=discover, reviewed=reviewed, count=count)
    else:
        with pytest.raises(AssertionError, match='not reviewed'):
            execute_policy_precheck(tmp_path, monkeypatch, discover=discover, reviewed=reviewed, count=count)


@pytest.mark.parametrize('discover', [False, True])
def test_discovery_does_not_waive_source_integrity(tmp_path, monkeypatch, discover):
    with pytest.raises(AssertionError):
        execute_policy_precheck(tmp_path, monkeypatch, discover=discover, reviewed=True, count=1, corrupt=True)
