"""Regression checks for the 2.4 diagnostic verifier. Never launch a mutant."""
import base64
import importlib.util
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    'verify_mutations_240', Path(__file__).resolve().parents[2] / 'scripts/verify_mutations_240.py')
verifier = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(verifier)


@pytest.mark.parametrize('index,mode', [(1, None), (2, 'XXjsonXX'), (3, 'JSON')])
def test_json_evidence_demands_matching_observation(index, mode):
    message = f'AssertionError: Selected MCP model_dump expected exactly one mode="json", observed {[mode]!r}'
    failure = ET.Element('failure', message=message)
    failure.text = '_assert_selected_dump(modes, days)\n' + message
    verifier.check_json_observation(verifier.IDS[index], failure)
    with pytest.raises(ValueError, match='exact mode'):
        verifier.check_json_observation(verifier.IDS[1 + index % 3], failure)
    failure.text += '\nMCP call failed or deadline exceeded'
    with pytest.raises(ValueError, match='Ambiguous'):
        verifier.check_json_observation(verifier.IDS[index], failure)
    failure.set('message', 'AssertionError: assert (False)')
    with pytest.raises(ValueError, match='exact mode'):
        verifier.check_json_observation(verifier.IDS[index], failure)


def test_untrusted_input_rejected_before_decoding(tmp_path):
    (tmp_path / 'catalogue').mkdir()
    (tmp_path / 'catalogue/catalogue.json').write_bytes(b'{}')
    with pytest.raises(ValueError, match='Untrusted evidence'):
        verifier.read_evidence(tmp_path)


def test_diagnostic_never_authorizes_release(monkeypatch):
    report = dict(candidate=verifier.BASE, changed_tests=[], unresolved=3101, credited=0, release_ready=False)
    monkeypatch.setattr(verifier, 'read_evidence', lambda _: {})
    monkeypatch.setattr(verifier, 'verify_records', lambda _: report)
    with pytest.raises(ValueError, match='3101 unresolved'):
        verifier.verify_delivery(None, verifier.BASE, {'release': '2.4.0'})
    report['changed_tests'] = [verifier.TEST]
    with pytest.raises(ValueError, match='test profile'):
        verifier.verify_delivery(None, verifier.BASE, {'release': '2.4.0'})


@pytest.mark.parametrize('fault', ['none', 'error', 'skipped', 'duplicate', 'wrong_class', 'marker', 'digest'])
def test_clean_control_rejects_spurious_success(fault):
    node = verifier.NODES[0]
    classname = 'tests.mcp240.test_tool_binding_contracts'
    child = f'<{fault}/>' if fault in {'error', 'skipped'} else ''
    if fault == 'wrong_class':
        classname = 'unrelated'
    case = f'<testcase classname="{classname}" name="{node}">{child}</testcase>'
    data = ('<testsuites><testsuite errors="0" skipped="0" failures="0" tests="1">'
            + case * (2 if fault == 'duplicate' else 1) + '</testsuite></testsuites>').encode()
    record = dict(phase='clean', raw_exit=0, marker='wrong' if fault == 'marker' else '',
                  dispatch_origin=[], forced_origin=[], xml_base64=base64.b64encode(data))
    result = dict(names=[node], raw_exit=0, failures=0, XML_sha256='' if fault == 'digest' else verifier.sha(data))
    if fault == 'none':
        verifier.check_xml(record, result, 'clean', [node], '')
    else:
        with pytest.raises(ValueError):
            verifier.check_xml(record, result, 'clean', [node], '')
