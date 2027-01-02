"""Offline regression checks for the release workflow. Never start an Actions job."""
import hashlib
import importlib.util
from pathlib import Path
import sys
import zipfile

import pytest


def load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parents[2] / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def runs():
    return load('check_release_runs')


@pytest.fixture
def bundle(monkeypatch):
    monkeypatch.setattr(sys, 'path', list(sys.path))
    return load('review_bundle_240')


def validate(runs, workflow='mutation', artifact='mutation-certified-240', *, version='2.4.0',
             change=None, missing=False, duplicate=False, expired=False):
    run = dict(id=42, head_sha='a'*40, head_branch='main', head_repository={'full_name': 'org/repo'},
               event='push', path=f'.github/workflows/{workflow}.yml', status='completed', conclusion='success')
    run.update(change or {})
    names = ['mutation'] if workflow == 'mutation' else sorted(runs.QUALITY_240)
    jobs = [dict(run_id=42, name=n, conclusion='success') for n in names]
    artifacts = [dict(name=artifact, expired=expired, size_in_bytes=100)]
    return runs.validate(run, jobs[1:] if missing else jobs, artifacts * (2 if duplicate else 1),
                         version=version, workflow=workflow, commit='a'*40, repo='org/repo', run_id='42')


@pytest.mark.parametrize('change', [dict(head_sha='b'*40), dict(head_branch='dev'), dict(event='pull_request'),
                                    dict(head_repository={'full_name': 'fork/repo'}), dict(conclusion='failure'),
                                    dict(path='.github/workflows/quality.yml'), dict(id=43)])
def test_m25_provenance(runs, change):
    with pytest.raises(ValueError, match='provenance'):
        validate(runs, change=change)


@pytest.mark.parametrize('option', [dict(duplicate=True), dict(expired=True), dict(artifact='mutation-review-240'),
                                    dict(artifact='mutation-results-221'), dict(artifact='mutation-results')])
def test_m25_no_substitution(runs, option):
    with pytest.raises(ValueError, match='artifact'):
        validate(runs, **option)


def test_m25_metadata_only(runs):
    assert validate(runs) == 'mutation-certified-240'
    assert validate(runs, artifact='mutation-results-221', version='2.2.1') == 'mutation-results-221'
    assert validate(runs, 'quality', 'current-candidate-bytes') == 'current-candidate-bytes'
    with pytest.raises(ValueError, match='matrix'):
        validate(runs, 'quality', 'current-candidate-bytes', missing=True)


@pytest.mark.parametrize('name', ['../outside', 'a/../b', 'x\\file', 'a//b', '/absolute'])
def test_m25_no_extraction(bundle, tmp_path, name):
    path = tmp_path / 'input.zip'
    with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(name, b'not code')
    if '\\' in name:
        # Windows normalizes separators while writing. Restore the raw archive spelling.
        path.write_bytes(path.read_bytes().replace(b'x/file', name.encode()))
    with pytest.raises(ValueError, match='member'):
        bundle.replay(path, hashlib.sha256(path.read_bytes()).hexdigest())


def test_m25_digest_before_parsing(bundle, tmp_path):
    path = tmp_path / 'input.zip'
    path.write_bytes(b'not zip')
    with pytest.raises(ValueError, match='Untrusted'):
        bundle.replay(path, '0'*64)


def test_m25_review_cannot_authorize(bundle, tmp_path, monkeypatch):
    path = tmp_path / 'input.zip'
    with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('data', b'raw')

    def bad_report(snapshot):
        (snapshot / 'data').open('rb')
        return dict(release_ready=True)
    monkeypatch.setattr(bundle.verifier, 'verify_adjudication', bad_report)
    with pytest.raises(ValueError, match='cannot grant'):
        bundle.replay(path, hashlib.sha256(path.read_bytes()).hexdigest())
