"""Candidate CI checks the requested bytes without release or secret authority."""
from pathlib import Path
import re

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]


def workflow(name):
    # BaseLoader keeps GitHub's `on` key as text rather than YAML 1.1 boolean.
    return yaml.load((ROOT / '.github/workflows' / name).read_text(), Loader=yaml.BaseLoader)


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
    assert 'type(count) is int and count > 0' in job['steps'][review]['run']
    assert int(job['timeout-minutes']) <= 150
    commands = '\n'.join(s.get('run', '') for s in job['steps'])
    assert 'mutmut==3.10.0' in commands
    assert 'scripts/run_mutation_offline.py' in commands
    assert '--policy ../../mutation-policy-230.json --offline-run ..' in commands
    assert 'mutation-equivalents.json' not in commands
    assert '--max-children 2 --timeout 7200' in commands
