"""Offline, read-only replay of the reviewed 2.4 mutation evidence.

The pins live in the trusted checkout. No code or policy from the evidence
directory is imported. A completed diagnostic never grants release credit.
"""
import argparse
import base64
import hashlib
import io
import json
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PINS = {n: ROOT / f'release/mcp-240-pilot-{n}.json' for n in (13, 15)}
BASE = '9c903e70963460f98ca3b6a76e668cb8c4cc7385'
PRE = 'gh-preflight-04/'
PILOT = 'gh-pilot-04/'
MODULE = 'src/agentic_systems/_mcp.py'
TEST = 'tests/mcp240/test_tool_binding_contracts.py'
NODES = ['test_validate_empty_registry_denies_external_resolution_without_fetching',
         'test_business_model_uses_json_serialization_before_selected_call']
IDS = ['agentic_systems._mcp.x__validate__mutmut_21'] + [
    f'agentic_systems._mcp.xǁ_Clientǁtool__mutmut_{i}' for i in (87, 88, 89)]
READY = 'PREFLIGHT_COMPLETE_NOT_PILOT_APPROVAL'
JSON_MODES = dict(zip(IDS[1:], (None, 'XXjsonXX', 'JSON'), strict=True))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_evidence(directory, *, pilot=13):
    evidence = {}
    for name, digest in json.loads(PINS[pilot].read_bytes()).items():
        with (directory / name).open('rb') as stream:
            data = stream.read(5_000_000)
        require(sha(data) == digest, 'Untrusted evidence: ' + name)
        if name.endswith('.zip'):
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                for member in archive.infolist():
                    key = name + '/' + member.filename
                    require(key not in evidence and member.file_size < 1_000_000, 'Invalid archive member')
                    evidence[key] = archive.read(member)
        else:
            evidence[name] = data
    return evidence


def check_catalogue(catalogue, build, root):
    rows = catalogue['rows']
    index = {row['id']: row for row in rows}
    require(len(index) == len(rows) == catalogue['total'] == 3101, 'Incomplete or duplicate catalogue')
    require(Counter(row['module'] for row in rows) == catalogue['counts'], 'Module totals')
    require(set(catalogue['counts']) == set(catalogue['source_sha256']), 'Module scope')
    for row in rows:
        require(row['status'] is None and sha(row['diff'].encode()) == row['diff_sha256'], 'Unverified delta')
    require(build['commit'] == BASE and build['version'] == '2.4.0', 'Wrong candidate')
    for path, digest in catalogue['source_sha256'].items():
        require(build['source_sha256'][path] == digest == sha((root / path).read_bytes()), 'Source drift: ' + path)
    selected = catalogue['selected4']
    require([s['current_id'] for s in selected] == IDS, 'Unexpected selection')
    for item in selected:
        row = index[item['current_id']]
        require(row['module'] == MODULE and item['diff_sha256'] == row['diff_sha256'], 'Wrong selected delta')


def check_json_observation(identity, failure):
    """Require the direct mode assertion from the instrumented test, before result.ok."""
    require(identity in JSON_MODES, 'Unexpected JSON identity')
    expected = f'Selected MCP model_dump expected exactly one mode="json", observed {[JSON_MODES[identity]]!r}'
    message = failure.get('message', '').splitlines()
    trace = failure.text or ''
    require(message and message[0] == 'AssertionError: ' + expected, 'Missing exact mode observation')
    require('_assert_selected_dump(modes, days)' in trace and expected in trace
            and 'MCP call failed or deadline exceeded' not in trace, 'Ambiguous mode observation')


def check_xml(record, result, phase, nodes, generated, *, require_mode=False):
    expected = int(phase != 'clean')
    require(record['phase'] == phase and record['raw_exit'] == result['raw_exit'] == expected, 'Exit mismatch')
    data = base64.b64decode(record['xml_base64'], validate=True)
    require(sha(data) == result['XML_sha256'], 'XML digest')
    tree = ET.fromstring(data)
    require(tree.tag == 'testsuites' and len(tree) == 1 and tree[0].tag == 'testsuite', 'Suite shape')
    suite = tree[0]
    cases = list(suite)
    require([case.get('name') for case in cases] == nodes == result['names'], 'Wrong test node')
    require(all(case.tag == 'testcase' and case.get('classname') == 'tests.mcp240.test_tool_binding_contracts'
                for case in cases), 'Wrong test class')
    for key, count in dict(tests=len(nodes), errors=0, skipped=0, failures=expected).items():
        require(suite.get(key) == str(count), 'Wrong XML total: ' + key)
    require([child.tag for case in cases for child in case] == ['failure'] * expected
            and result['failures'] == expected, 'Incomplete test or fixture error')
    if phase == 'clean':
        require(not record['marker'] and not record['dispatch_origin'] and not record['forced_origin'], 'Dirty control')
        return
    message = cases[0][0].get('message', '')
    forced = phase == 'forced'
    field = 'forced_origin' if forced else 'dispatch_origin'
    target = IDS[0] if forced else phase
    method = target.rsplit('.', 1)[1]
    origin = dict(node=TEST + '::' + nodes[0], original=method.rsplit('_', 1)[0] + '_orig',
                  source='/opt/project/mutants/' + MODULE, sha256=generated,
                  trampoline_sha256='4cde874fdaff0f765213f3546537e614eda58677b76397963bc1e68de59694e4')
    if forced:
        require(record['marker'] == 'fail' and not record['dispatch_origin']
                and 'MutmutProgrammaticFailException' in message, 'Forced control')
    else:
        require(result['id'] == record['marker'] == result['marker'] == phase
                and result['score'] == 'NONE' and not record['forced_origin'], 'Identity or score')
        origin.update(target=method, marker=phase)
        require(message.startswith('AssertionError:'), 'Unexpected failure')
        if phase == IDS[0]:
            require('Validation attempted to fetch an external schema' in message, 'Wrong schema failure')
        elif require_mode:
            check_json_observation(phase, cases[0][0])
        else:
            require('MCP call failed or deadline exceeded' in message and 'result.ok' in cases[0][0].text,
                    'Unexpected client failure')
    require(record[field] == result[field] == [origin], 'Unattributed dispatch')


def verify_records(files, root=ROOT, *, pilot=13):
    require(pilot in PINS, 'Unknown pilot')
    direct = pilot == 15
    pre_dir, pilot_dir = ('gh-preflight-05/', 'gh-pilot-05/') if direct else (PRE, PILOT)
    pre_id, run_id = (53107465627, 53107735615) if direct else (53103726782, 53104018698)
    branch = 'tmp/mcp-json-240' if direct else 'tmp/mcp-preflight-9c903e7'
    ids = IDS[1:] if direct else IDS
    completion = 'THREE_JSON' if direct else 'FOUR_FOCAL'

    def read(key):
        return json.loads(files[key])

    build = read('gh-quality-03/manifest.json')
    catalogue = read('catalogue/catalogue.json')
    check_catalogue(catalogue, build, root)
    for prefix, number, conclusion in ((pre_dir, pre_id, 'success'), (pilot_dir, run_id, 'failure')):
        run = read(prefix + 'run.json')
        require(run['id'] == number and run['run_attempt'] == 1 and run['status'] == 'completed'
                and run['conclusion'] == conclusion and run['event'] == 'push'
                and run['head_branch'] == branch and run['path'] == '.github/workflows/mcp-preflight-only.yml', 'Run provenance')
        receipt = read(prefix + 'evidence.zip/receipt.json')
        require(run['head_sha'] == receipt['commit'] and receipt['selected4'] == catalogue['selected4'], 'Binding')
        require(receipt['expires_epoch'] == receipt['created_epoch'] + 21600, 'Receipt lifetime')
        bindings = receipt['bindings']
        sources = bindings['source107']
        require(len(sources) == 107 and len(bindings['test_files']) == 4, 'Scope')
        for path, digest in sources.items():
            require(build['source_sha256'][path] == digest == sha((root / path).read_bytes()), 'SDK drift: ' + path)
        require({'src/' + k: v for k, v in receipt['source107'].items()}
                == {**sources, MODULE: receipt['generated_sha256']}, 'Generated source')
        attempts = receipt['attempts']
        phases = ['clean', 'forced']
        if direct:
            require(receipt['pilot_ids'] == ids, 'Wrong JSON scope')
        if prefix == pre_dir:
            require(receipt['status'] == READY and attempts == [], 'Invalid preflight')
            pre = receipt
        else:
            require(receipt['status'] == completion + '_RAW_RESULTS_NEED_REVIEW_NOT_RELEASE', 'Incomplete pilot')
            require(pre['created_epoch'] < receipt['created_epoch'] < pre['expires_epoch'], 'Expired preflight')
            require(bindings == dict(pre['bindings'], binding_sha256=bindings['binding_sha256'])
                    and receipt['generated_sha256'] == pre['generated_sha256']
                    and receipt['fixture_preview_delta'] == pre['fixture_preview_delta'], 'Profile drift')
            require(read(pilot_dir + 'evidence.zip/partial-receipt.json') == dict(receipt, status=READY), 'Partial mismatch')
            require(read(pilot_dir + 'evidence.zip/mcp-focal-ledger.json') == {'attempted': ids}
                    and [t['id'] for t in attempts] == ids, 'Attempt ledger')
            phases += ids
        records = read(prefix + 'evidence.zip/junit-records.json')
        require(set(receipt['controls']) == {'clean', 'forced'} and len(records) == len(phases), 'Missing controls')
        results = [receipt['controls']['clean'], receipt['controls']['forced'], *attempts]
        for record, result, phase in zip(records, results, phases, strict=True):
            nodes = NODES if phase == 'clean' else [NODES[int(phase in IDS[1:])]]
            check_xml(record, result, phase, nodes, receipt['generated_sha256'], require_mode=direct)

    claim = read(pilot_dir + 'claim.zip/mcp-focal-claim.json')
    if direct:
        require(claim['reserved_ids'] == ids, 'Unapproved JSON reservation')
    require(claim['reserved_attempts'] == len(ids) and claim['attempt'] == '1' and claim['run_id'] == str(run['id'])
            and claim['commit'] == run['head_sha'] and receipt['created_epoch'] < claim['expires_epoch']
            and claim['approved_preflight_sha256'] == sha(files[pre_dir + 'evidence.zip/receipt.json']), 'Reservation')
    require(read(pilot_dir + 'reviewer-confirmed.json') == [
        dict(environments=['mcp-focal-pilot'], required_reviewer=True, state='approved')], 'Approval')
    job = read(pilot_dir + 'job.json')
    exit_record = read(pilot_dir + 'exit.json')
    require(job['run_id'] == run['id'] and job['id'] == exit_record['job_id']
            and exit_record['log'].endswith('exit code 2.') and any(
                s['name'].endswith(' --cleanup') and s['conclusion'] == 'success' for s in job['steps']), 'Cleanup or exit')
    changed = [name for name, digest in bindings['test_files'].items() if sha((root / name).read_bytes()) != digest]
    observations = []
    for attempt in attempts:
        identity = attempt['id']
        item = dict(id=identity, xml=attempt['XML_sha256'])
        if direct:
            item.update(observation='incorrect_dump_mode', expected_mode='json', observed_mode=JSON_MODES[identity])
        else:
            item.update(observation='schema_fetch_intercepted' if identity == IDS[0] else 'call_failed_cause_unresolved')
        observations.append(item)
    test_revision = 'ea693e3899643f731528be743d03d55265292dcb' if direct else BASE
    return dict(candidate=BASE, test_revision=test_revision, run=run['id'], catalogue_total=len(catalogue['rows']),
                changed_tests=changed, scope='historical_diagnostic', observations=observations,
                credited=0, unresolved=len(catalogue['rows']), release_ready=False)


def verify_delivery(directory, commit, policy):
    report = verify_records(read_evidence(directory))
    if report['candidate'] != commit or policy.get('release') != '2.4.0' or report['changed_tests']:
        raise ValueError('Historical mutation evidence does not match release commit or test profile')
    raise ValueError(f"Independent 2.4.0 mutation verification is pending: {report['unresolved']} unresolved")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence', type=Path)
    parser.add_argument('--pilot', type=int, choices=tuple(PINS), default=13)
    args = parser.parse_args()
    print(json.dumps(verify_records(read_evidence(args.evidence, pilot=args.pilot), pilot=args.pilot), indent=2, ensure_ascii=True))
    raise SystemExit(2)
