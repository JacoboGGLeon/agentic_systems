"""C4a public snapshot contract, inert original source only."""
import hashlib
import json
from pathlib import Path

import pytest

import agentic_systems as toolkit
from agentic_systems import _context as semantic
from test_guard_semantic_boundaries import deny_physical  # noqa: F401


CONTEXT_SHA = 'c2881b4930d6856dd9fc105816191f2ddc89b90ec0771d92953943d7b891285d'


@pytest.fixture(autouse=True)
def original_context_source_only():
    assert hashlib.sha256(Path(semantic.__file__).read_bytes()).hexdigest() == CONTEXT_SHA


def test_remember_detaches_context_evidence_from_later_public_result_metadata_edits():
    memory = toolkit.Memory(capacity=2)
    result = toolkit.RunResult(data={'total_cents': 26460}, meta={
        'context': {'fingerprint': 'synthetic-before', 'sources': ['synthetic-menu-v1']}})
    memory.remember(result)
    before = memory.read()
    assert len(before) == 1 and before[0]['revision'] == 1
    assert before[0]['context'] == result.meta['context']

    # Edit the caller's public RunResult dictionary, not Memory internals or an
    # exported read() copy. Recorded evidence should remain the remembered value.
    result.meta['context']['fingerprint'] = 'synthetic-caller-edit'
    result.meta['context']['sources'].append('synthetic-later-source')

    assert memory.read() == before


@pytest.mark.parametrize('context', [
    {'nested': {'values': [1, {'label': 'before'}]}},
    [{'nested': [1, {'label': 'before'}]}],
])
def test_nested_result_metadata_and_read_copies_cannot_edit_committed_history(context):
    memory = toolkit.Memory(capacity=2)
    result = toolkit.RunResult(data={}, meta={'context': context})
    memory.remember(result)
    before = memory.read()
    caller = result.meta['context']
    values = caller['nested']['values'] if isinstance(caller, dict) else caller[0]['nested']
    values[1]['label'] = 'caller-edit'
    values.append('caller-append')
    detached = memory.read()
    nested = detached[0]['context']
    values = nested['nested']['values'] if isinstance(nested, dict) else nested[0]['nested']
    values.clear()
    detached[0]['lineage'].clear()
    detached[0]['revision'] = -1
    assert memory.read() == before
    memory.remember(result)  # Repeated identity retains the already-committed entry.
    assert memory.read() == before


@pytest.mark.parametrize('invalid', [object(), float('nan'), {1: 'invalid-key'}, {'nested': [object()]}])
def test_invalid_context_write_is_atomic_for_history_and_next_revision(invalid):
    memory = toolkit.Memory(capacity=2)
    first = toolkit.RunResult(data={}, meta={'context': {'stage': 'before'}})
    memory.remember(first)
    before = memory.read()
    rejected = toolkit.RunResult(data={})
    rejected.meta['context'] = invalid
    with pytest.raises(TypeError):
        memory.remember(rejected)
    assert memory.read() == before
    second = toolkit.RunResult(data={}, meta={'context': {'stage': 'after'}})
    memory.remember(second)
    entries = memory.read()
    assert [entry['execution_id'] for entry in entries] == [first.execution_id, second.execution_id]
    assert [entry['revision'] for entry in entries] == [1, 2]


def test_dedup_is_preserved_before_revalidation_and_capacity_is_not_changed():
    memory = toolkit.Memory(capacity=1)
    first = toolkit.RunResult(data={}, meta={'context': {'stage': 'first'}})
    memory.remember(first)
    before = memory.read()
    first.meta['context'] = object()
    assert memory.remember(first) is None and memory.read() == before
    second = toolkit.RunResult(data={}, meta={'context': {'stage': 'second'}})
    memory.remember(second)
    assert len(memory.read()) == 1
    assert memory.read()[0]['execution_id'] == second.execution_id
    assert memory.read()[0]['revision'] == 2


@pytest.mark.parametrize('context', [None, {}, [], {'typed': [True, 1, 1.0, -0.0, '東京']},
                                     {'authorization': 'synthetic-fixture'}])
def test_existing_finite_json_and_redaction_policy_is_retained(context):
    memory = toolkit.Memory()
    result = toolkit.RunResult(data={}, meta={'context': context})
    memory.remember(result)
    expected = json.loads(semantic._encode(result.meta['context']))
    assert json.dumps(memory.read()[0]['context'], sort_keys=True, ensure_ascii=False) == json.dumps(
        expected, sort_keys=True, ensure_ascii=False)
