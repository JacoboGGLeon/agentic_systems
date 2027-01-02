"""Exercise the 2.4 decision boundary on archived data, never on generated variants."""
import copy
import importlib
import io
import json
from pathlib import Path
import sys
import zipfile

import pytest


@pytest.fixture(scope='module')
def gate():
    with pytest.MonkeyPatch.context() as env:
        env.setattr(sys, 'path', [str(Path(__file__).resolve().parents[2] / 'scripts'), *sys.path])
        yield importlib.import_module('certify_mutations_240')


@pytest.fixture(scope='module')
def files(gate):
    assert gate.sha(gate.bundle.BUNDLE.read_bytes()) == gate.PIN
    with zipfile.ZipFile(gate.bundle.BUNDLE) as z:
        return {k: z.read(k) for k in z.namelist()}


@pytest.fixture(scope='module')
def example(gate, files):
    row = next(r for r in gate.table(files, 'm27-register').values() if r['batch'] == '13')
    witness = gate.table(files, 'm24-witnesses')[row['id']]
    return row, witness, gate.pilots(files, {'13'})['13']


@pytest.mark.parametrize('key', ['marker', 'target', 'hits', 'node', 'reached', 'sha256'])
def test_reject_even_consistent_false_origin(gate, example, key):
    row, witness, pilot = copy.deepcopy(example)
    _, attempts, records, _ = pilot
    for entry in (attempts[row['id']], records[row['id']][0]):
        entry['dispatch_origin'][0][key] = 0 if key == 'hits' else False if key == 'reached' else 'other'
    with pytest.raises(ValueError, match='Wrong dispatch'):
        gate.verify_failure(row, witness, pilot)


@pytest.mark.parametrize('key', ['failure_xml', 'clean_xml', 'forced_xml'])
def test_controls_are_not_interchangeable(gate, example, key):
    row, witness, pilot = example
    changed = dict(witness)
    changed[key] = witness['forced_xml' if key != 'forced_xml' else 'clean_xml']
    with pytest.raises(ValueError, match='Invalid failure|Wrong control'):
        gate.verify_failure(row, changed, pilot)


def test_only_matching_failures_count(gate, files):
    if sys.version_info < (3, 13):
        with pytest.raises(ValueError, match="Incompatible AST format"):
            gate.plan(files)
        return
    rows = gate.plan(files)
    statuses = gate.table(files, 'm23-register')
    assert len(rows) == len({x['id'] for x in rows}) == 3101
    admitted = [x for x in rows if x['decision'] == 'KILLED']
    assert len(admitted) == len({x['failure_xml'] for x in admitted}) == 514
    assert set(gate.ADAPTERS) | {gate.OWNER + '295'} <= {x['id'] for x in admitted}
    assert {x['id'] for x in admitted if statuses[x['id']]['current_result'] != 'TEST_FAILURE'} == (
        gate.INTERNAL | {gate.VALIDATE})
    assert [x['id'] for x in rows if x['decision'] == 'REVIEW_FAILURE'] == [gate.OWNER + '30']
    assert sum(x['decision'] == 'REVIEW_SINGLE_TEST_PASS' for x in rows) == 9
    equivalences = [x for x in rows if x['decision'] == 'EQUIVALENT']
    assert len(equivalences) == 29
    assert {r['id'] for r in equivalences if statuses[r['id']]['current_result'] == 'SINGLE_TEST_PASS'} == {
        gate.OWNER + str(n) for n in (32, 36, 37, 38, 77, 308, 310)}
    assert not {r['id'] for r in equivalences}.intersection(x['id'] for x in admitted)
    selected = [x for x in rows if x['decision'] == 'PREFLIGHT_CANDIDATE']
    assert len(selected) == 2475 and len({x['node'] for x in selected}) == 265
    assert all(statuses[x['id']]['current_result'] == 'NO_CANDIDATE_OBSERVATION' for x in selected)
    assert not any(x['decision'] == 'KILLED' and not x['run'] for x in rows)


@pytest.fixture(scope='module')
def reviewed(gate, files):
    rows = gate.table(files, 'm27-register')
    refs = gate.table(files, 'm24-witnesses')
    pilots = gate.pilots(files, {'05', '13', '23-owner', '23-json'})
    return rows, refs, pilots, json.loads(files['certification/m5-sources.json'])


@pytest.mark.parametrize('batch, text', [
    ('05', b'Selected MCP model_dump expected exactly one'),
    ('23-json', b'At index 2 diff'),
    ('23-owner', b'second admitted waiter unresolved'),
])
def test_reject_alternative_adapter_failure(gate, files, reviewed, batch, text):
    rows, refs, pilots, sources = reviewed
    for identity, expected in gate.ADAPTERS.items():
        if batch != expected:
            continue
        pilot = copy.deepcopy(pilots[batch])
        record, raw = pilot[2][identity]
        needle = b'At index 14 diff' if identity.endswith('_57') else text
        assert needle in raw
        pilot[2][identity] = record, raw.replace(needle, b'unrelated failure')
        with pytest.raises(ValueError):
            gate.verify_adapter(files, sources, rows[identity], refs[identity], pilot)


@pytest.mark.parametrize('batch', ['05', '23-json', '23-owner'])
def test_reject_adapter_drift_even_with_new_digest(gate, files, reviewed, batch):
    rows, refs, pilots, sources = reviewed
    identity = next(i for i, b in gate.ADAPTERS.items() if b == batch)
    row, ref = dict(rows[identity]), dict(refs[identity])
    inputs = dict(files)
    if batch == '05':
        row['runtime_test_sha256'] = ref['reference_test_sha256']
    else:
        key = 'stage22/' + batch[3:] + '_only/' + row['node'].split('::')[0]
        inputs[key] += b'\nassert False\n'
        row['input_test_sha256'] = row['runtime_test_sha256'] = ref['executed_test_sha256'] = gate.sha(inputs[key])
    with pytest.raises(ValueError):
        gate.verify_adapter(inputs, sources, row, ref, pilots[batch])


@pytest.mark.parametrize('part', ['in x__validate__mutmut_orig', 'MCP schema validation failed',
                                  'line 117000', 'receipt = next', 'await client._owner(ready)',
                                  'StopIteration\n\nThe above exception'])
def test_reject_unrelated_stop_iteration(gate, reviewed, part):
    rows, refs, pilots, _ = reviewed
    identity = gate.OWNER + '295'
    row, ref = rows[identity], refs[identity]
    trace = gate.verify_failure(row, ref, pilots['13'])
    assert gate.receipt_exception(row, ref, trace)
    assert not gate.receipt_exception(row, ref, trace.replace(part, 'fixture'))
    assert not gate.receipt_exception(dict(row, id=gate.OWNER + '294'), ref, trace)


@pytest.mark.parametrize('key,value', [('approved_preflight_sha256', '0' * 64),
                                       ('reserved_attempts', 3), ('attempt', '2'), ('expires_epoch', 1)])
def test_reject_broken_validation_claim(gate, files, key, value):
    path = 'gh-pilot-04/claim.zip'
    name = 'mcp-focal-claim.json'
    claim = gate._members(files[path])[name]
    claim[key] = value
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w') as z:
        z.writestr(name, json.dumps(claim))
    with pytest.raises(ValueError, match='Broken preflight selection'):
        gate.review_selection({**files, path: output.getvalue()}, '04', gate.table(files, 'm11-index'))


def test_reject_substituted_archived_assertions(gate, files):
    items = gate.table(files, 'm24-independent')
    sources = json.loads(files['certification/m5-sources.json'])
    pilots = gate.pilots(files, {'04', '13'})
    for identity in gate.INTERNAL | {gate.VALIDATE}:
        item = items[identity]
        batch = item['pilot']
        source = sources[batch + '/' + item['node'].split('::')[0]]['source']
        row = dict(item, failure_xml=item['xml_sha256'], batch=batch)
        trace = gate.verify_failure(row, row, pilots[batch])
        with pytest.raises(ValueError, match='Unrelated archived failure'):
            gate.review_contract(identity, trace.replace(item['witness'], 'different'), source, item)
        with pytest.raises(ValueError, match='Unrelated archived failure'):
            gate.review_contract(identity, trace, source.replace('assert ', 'assert False and '), item)


def test_open_ledger_cannot_seal(gate, tmp_path, monkeypatch):
    path = tmp_path / 'admission-240.json'
    path.write_text(json.dumps({'release_ready': True, 'unresolved': 0}))
    policy = dict(release='2.4.0', mutation_profile=gate.REVIEWED, mode='offline-verified-feature-release', publication_authorized=True,
                  artifact_scope='sdk-only', new_live_inference=False)
    monkeypatch.setattr(gate, 'compute', lambda _, profile: dict(release_ready=False, unresolved=2587))
    with pytest.raises(ValueError, match='Open mutation ledger'):
        gate.verify_certificate(tmp_path, 'a' * 40, policy)
    with pytest.raises(ValueError, match='Candidate policy'):
        gate.verify_certificate(tmp_path, 'a' * 40, dict(policy, publication_authorized=False))


def test_equivalence_policy_is_closed(gate, files, monkeypatch, tmp_path):
    import equivalence_240 as eq

    (tmp_path / 'release').mkdir()
    path = tmp_path / 'release/equivalents-2.4.0.json'
    original = eq.ROOT / 'release/equivalents-2.4.0.json'
    path.write_bytes(original.read_bytes().replace(b'CAST_LITERAL', b'OTHER'))
    monkeypatch.setattr(eq, 'ROOT', tmp_path)
    with pytest.raises(ValueError, match='policy drift'):
        eq.verify(files, [])


@pytest.mark.parametrize('field', ['diff_sha256', 'mutant_ast', 'module'])
def test_equivalence_requires_identity(gate, files, field):
    import equivalence_240 as eq

    first = json.loads((eq.ROOT / 'release/equivalents-2.4.0.json').read_bytes())['equivalents'][0]
    row = dict(first, module=first['source'])
    row[field] = 'modified'
    with pytest.raises(ValueError, match='Equivalence identity'):
        eq.verify(files, [row])


def test_reviewed_gate_is_profile_specific(gate):
    report = dict(release='2.4.0', rule=gate.REVIEWED, release_ready=False,
                  profile_complete=True, unresolved=0,
                  counts=dict(KILLED=2988, EQUIVALENT=29, PROFILE_EQUIVALENT=84),
                  certification_scope={'additional_review_sha256': '08ceba8c9e35cc671d67a1f7acbcf6e9895356269f735cb1e5122f168e7ef726', 'lock': 'a384f03bac8ec3e85cd132d628c1639cf150dacb4f0e1f8bcf0b4de248963f72', 'profile': {'anyio': '4.16.0', 'backend': 'asyncio', 'httpx': '0.29.0', 'mcp': '1.30.0', 'python': 'CPython 3.14.8'}, 'scope': 'Standard providers and public results. Excludes internal tracing, byte-level diagnostics and timing races.', 'sha256': '6dd05fe2d8d3c59961e48c548563682a8b593c4984c325762d5ca1022b48dfc1'})
    assert gate.accepts_reviewed(report)
    for change in (dict(rule='general'), dict(unresolved=1), dict(profile_complete=False),
                   dict(release_ready=True), dict(release='2.4.1'), dict(counts=dict(KILLED=3101))):
        assert not gate.accepts_reviewed(dict(report, **change))
    report['certification_scope']['profile']['python'] = 'CPython 3.10'
    assert not gate.accepts_reviewed(report)
