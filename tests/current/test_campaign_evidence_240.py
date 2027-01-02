"""Small boundary tests for the offline campaign reader. No SDK imports."""
import importlib
import json
from pathlib import Path
import sys

import pytest


@pytest.fixture
def campaign(monkeypatch):
    monkeypatch.setattr(sys, 'path', [str(Path(__file__).resolve().parents[2] / 'scripts'), *sys.path])
    return importlib.import_module('campaign_evidence_240')


def test_corrupt_artifact_rejected_before_extracting(campaign, monkeypatch, tmp_path):
    monkeypatch.setattr(campaign, 'D', tmp_path)
    (tmp_path / 'control.zip').write_bytes(b'other')
    meta = [dict(name='control', expired=False, size_in_bytes=5, digest='sha256:' + '0' * 64)]
    with pytest.raises(ValueError, match='artifact digest'):
        campaign.retrieve('control', meta)


@pytest.mark.parametrize('violation', ['duplicate', 'missing', 'altered'])
def test_manifest_refuses_partial_or_changed_membership(campaign, violation):
    cases = json.loads((campaign.D / 'cases.json').read_bytes())
    candidate = {**cases[0], 'decision': 'PREFLIGHT_CANDIDATE'}
    if violation == 'altered':
        candidate['mutant_ast'] = 'a' * 64
    if violation == 'duplicate':
        candidate['decision'] = 'KILLED'
    if violation == 'missing':
        candidate['node'] = ''
    with pytest.raises(ValueError, match='prior'):
        campaign.expected_markers(cases, {candidate['id']: candidate})


def test_separate_passes_and_exceptions(campaign, monkeypatch):
    rows = [{'id': str(i)} for i in range(3)]
    evidence = [{'index': i, 'id': str(i), 'technical': status, 'xml': str(i), 'marker': str(i)}
                for i, status in enumerate(['PASS', 'NO_DISPATCH', 'INCONCLUSIVE'])]
    monkeypatch.setattr(campaign, 'PARTS', (0,))
    monkeypatch.setattr(campaign, 'inputs', lambda _: ([{'baseline': 'clean'}] * 3,))
    monkeypatch.setattr(campaign, 'audit', lambda *_: evidence)
    campaign.apply(rows)
    assert [r['decision'] for r in rows] == ['REVIEW_SINGLE_TEST_PASS', 'NO_DISPATCH', 'INCONCLUSIVE']
    assert all('failure_xml' not in r for r in rows)
    monkeypatch.setattr(campaign, 'PARTS', (0, 1))
    with pytest.raises(ValueError, match='reused attempt'):
        campaign.apply(rows)


def test_interrupted_prefix_cannot_grant_credit(campaign):
    cases = json.loads((campaign.D / 'cases.json').read_bytes())
    previous = [{**r, 'decision': 'PREFLIGHT_CANDIDATE'} for r in cases]
    if sys.version_info < (3, 13):
        with pytest.raises(ValueError, match="Incompatible AST format"):
            campaign.inputs(previous)
        return
    data = campaign.inputs(previous)
    rows = campaign.audit(2, *data)
    assert [r['index'] for r in rows] == list(range(2, 413, 5))
    assert rows[-1]['technical'] == 'INTERRUPTED'
    assert rows[-1]['id'].endswith('x__cancel_abandoned__mutmut_3')
    assert rows[-1]['xml'] == rows[-1]['marker'] == ''
    assert all(r['xml'] for r in rows[:-1])
    markers = data[1]
    markers[412] = '0' * 64
    with pytest.raises(ValueError, match='unverified timeout'):
        campaign.audit(2, *data)


def test_resume_excludes_every_start(campaign, monkeypatch):
    prior = json.loads((campaign.D / 'manifest.json').read_bytes())
    cases = list(range(2409))
    used = [{'index': i} for i in cases if i % 5 < 2 or (i % 5 == 2 and i <= 412)]
    data = cases, cases, prior['artifacts'], '', 'original'
    monkeypatch.setattr(campaign, 'bind', lambda *args: args)
    indexes, bound = campaign.remaining(data, used)
    assert 412 not in indexes and indexes == bound[0] == bound[1]
    assert len(indexes) == 1362
    used[used.index({'index': 412})] = {'index': 413}
    with pytest.raises(ValueError, match='overlap'):
        campaign.remaining(data, used)


def test_deadline_needs_matching_cleanup(campaign):
    key = dict(index=4, id='x', mode='variant')
    start = dict(key, expected='a')
    finish = dict(key, event='TIMEOUT', removed=True)

    def read(event):
        return campaign.timeout_row(start, {'seconds': 90}, iter([json.dumps(event)]), 'a')

    row = read(finish)
    assert row['technical'] == 'TIMEOUT' and row['xml'] == row['marker'] == ''
    for override in ({'index': 5}, {'removed': False}, {'removed': 1}, {'id': 'y'}):
        with pytest.raises(ValueError, match='cleanup'):
            read({**finish, **override})
    start['mode'] = 'clean'
    with pytest.raises(ValueError, match='deadline'):
        read(finish)


def test_continuation_prefix_preserves_worker_error(campaign):
    cases = json.loads((campaign.D / 'cases.json').read_bytes())
    previous = [{**r, 'decision': 'PREFLIGHT_CANDIDATE'} for r in cases]
    if sys.version_info < (3, 13):
        with pytest.raises(ValueError, match="Incompatible AST format"):
            campaign.inputs(previous)
        return
    data = campaign.inputs(previous)
    used = [{'index': i} for i in range(len(cases)) if i % 5 < 2 or (i % 5 == 2 and i <= 412)]
    _, continuation = campaign.remaining(data, used)
    result = campaign.audit(2, *continuation, resume=True)
    assert [r['index'] for r in result] == list(range(2, 1284, 3))
    assert result[-1]['technical'] == 'INTERRUPTED'
    assert result[-1]['id'].endswith('x__remove_modules__mutmut_3')
    assert result[-1]['xml'] == result[-1]['marker'] == ''
    assert [r['index'] for r in result if r['technical'] == 'TIMEOUT'] == [164]


def test_reinforced_preserves_prior_without_credit_for_pass(campaign):
    import reinforced_240 as v
    rows = [dict(id="a", decision="TIMEOUT", run="old", resume_index=8)]
    before = rows[0].copy()
    cases = [dict(id="a", node="new", test_sha256="test", baseline="clean")]
    result = dict(id="a", index=0, technical="PASS", xml="receipt", marker="module")
    with pytest.raises(ValueError, match="repeated"):
        v.combine(rows, cases, [result, result])
    v.combine(rows, cases, [result])
    assert rows[0]["previous"] == before
    assert rows[0]["decision"] == "REVIEW_SINGLE_TEST_PASS"
    assert "resume_index" not in rows[0] and "failure_xml" not in rows[0]
    with pytest.raises(ValueError, match="repeated"):
        v.combine(rows, cases, [result])


def test_reinforced_rejects_resolved_and_altered_links(campaign):
    import reinforced_240 as v
    cases = v.pinned("cases538.json", v.CASES)
    links = v.pinned("associations538.json", v.LINKS)
    first = cases[0]
    old = dict(first, decision="KILLED", node="old", test_sha256="old")
    before = {first["id"]: old}
    with pytest.raises(ValueError, match="reassociation"):
        campaign.expected_markers(cases, before, links=links)
    old["decision"] = "INCONCLUSIVE"
    links[0]["target"] = []
    with pytest.raises(ValueError, match="reassociation"):
        campaign.expected_markers(cases, before, links=links)


def test_final19_retains_both_earlier_observations(campaign):
    import reinforced_240 as v
    rows = [dict(id='x', decision='INCONCLUSIVE', run=campaign.FOCAL_RUN,
                 previous=dict(decision='TIMEOUT'))]
    cases = [dict(id='x', node='new', test_sha256='test', baseline='clean')]
    results = [dict(id='x', index=0, technical='PASS', xml='receipt', marker='mark')]
    v.combine(rows, cases, results, final19=True)
    assert rows[0]['previous']['previous']['decision'] == 'TIMEOUT'
    assert rows[0]['decision'] == 'REVIEW_SINGLE_TEST_PASS'
    with pytest.raises(ValueError, match='repeated'):
        v.combine(rows, cases, results, final19=True)


def test_final19_rejects_wrong_partition(campaign):
    with pytest.raises(ValueError, match='invalid final partition'):
        campaign.audit(1, [], [], [], '', '', final19=True)
