"""Offline, read-only replay of the reviewed 2.4 mutation evidence.

The pins live in the trusted checkout. No code or policy from the evidence
directory is imported. A completed diagnostic never grants release credit.
"""
import argparse
import ast
import re
import base64
import csv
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


RUNS = ('04', '05', '06', '09', '10', '11', '12', '13', '14')
INDEX = ROOT / 'release/mcp-240-reviewed.json'


def _unique(rows):
    result = {r['id']: r for r in rows}
    require(len(result) == len(rows), 'Duplicate identity')
    return result


def _read_pinned(directory):
    # Pins belong to this checkout, never to a submitted evidence directory.
    files = {}
    pins = json.loads(INDEX.read_bytes())
    for name, digest in pins.items():
        with (directory / name).open('rb') as stream:
            data = stream.read(5_000_001)
        require(len(data) <= 5_000_000 and sha(data) == digest, 'Evidence changed: ' + name)
        files[name] = data
    return files


def _members(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        items = archive.infolist()
        require(len(items) <= 4 and len(set(archive.namelist())) == len(items), 'Archive structure')
        require(sum(item.file_size for item in items) <= 5_000_000, 'Archive size')
        return {item.filename: json.loads(archive.read(item)) for item in items}


def _cases(record):
    raw = base64.b64decode(record['xml_base64'], validate=True)
    root = ET.fromstring(raw)
    cases = list(root.iter('testcase'))
    require(cases and not any(root.find('.//' + kind) is not None for kind in ('error', 'skipped')),
            'Incomplete XML')
    nodes = [c.attrib['classname'].replace('.', '/') + '.py::' + c.attrib['name'] for c in cases]
    failures = list(root.iter('failure'))
    require(len(set(nodes)) == len(nodes) and len(failures) == record['raw_exit'] in (0, 1),
            'Exit or node mismatch')
    return sha(raw), nodes, failures


def _review_run(files, number, catalogue, profile):
    prefix = f'gh-pilot-{number}/'
    pre_bytes = files[f'gh-preflight-{number}/receipt.json']
    pre = json.loads(pre_bytes)
    run = json.loads(files[prefix + 'run.json'])
    claim = _members(files[prefix + 'claim.zip'])['mcp-focal-claim.json']
    bundle = _members(files[prefix + 'evidence.zip'])
    receipt = bundle['receipt.json']
    require(run['status'] == 'completed' and run['run_attempt'] == int(claim['attempt']) == 1,
            'Unreviewed run')
    require(run['head_sha'] == receipt['commit'] == claim['commit']
            and str(run['id']) == claim['run_id'], 'Run binding')
    require(claim['approved_preflight_sha256'] == sha(pre_bytes)
            and pre['created_epoch'] <= receipt['created_epoch'] < min(claim['expires_epoch'], pre['expires_epoch']),
            'Preflight or expiry')
    for key in ('source107', 'test_files', 'helper_files', 'lock_sha256', 'OCI'):
        require(receipt['bindings'][key] == pre['bindings'][key], 'Profile changed')
    sources = receipt['bindings']['source107']
    require(len(sources) == 107 and sources.items() <= profile.items(), 'Wrong source tree')
    attempts = receipt['attempts']
    ids = [a['id'] for a in attempts]
    require(receipt['selected4'] == pre['selected4'], 'Selection drift')
    selection = {s['current_id']: s['diff_sha256'] for s in pre['selected4']}
    require(len(selection) == len(pre['selected4']), 'Duplicate selection')
    require(len(ids) == len(set(ids)) == claim['reserved_attempts']
            and ids == bundle['mcp-focal-ledger.json']['attempted'], 'Attempt ledger')
    if number == '04':
        require('reserved_ids' not in claim and ids == IDS == list(selection), 'Count-only claim')
    else:
        require(ids == claim['reserved_ids'] == pre['pilot_ids'], 'Reservation mismatch')
    records = bundle['junit-records.json']
    require(ids == [t['phase'] for t in records if t['phase'] not in ('clean', 'forced')], 'Test order')
    clean, forced, result = {}, {}, {}
    for record in records:
        identity = record['phase']
        module = record.get('module', '')
        digest, nodes, failures = _cases(record)
        if identity == 'clean':
            require(module not in clean and not failures, 'Clean control')
            clean[module] = (digest, nodes)
            continue
        require(len(nodes) == 1 and nodes[0] in clean[module][1], 'Missing clean counterpart')
        if identity == 'forced':
            origin, = record['forced_origin']
            require(module not in forced and failures and origin['node'] == nodes[0], 'Forced control')
            forced[module] = (digest, origin)
            continue
        evidence = catalogue[identity]
        require(selection[identity] == evidence['diff_sha256'], 'Delta drift')
        attempt = attempts[len(result)]
        origin, = record['dispatch_origin']
        reference = forced[module][1]
        path = evidence['module']
        generated = origin['sha256']
        require(origin['node'] == nodes[0] and nodes[0].split('::')[0] in pre['bindings']['test_files']
                and origin['target'] == identity.rsplit('.', 1)[1]
                and origin['source'].endswith('/' + path), 'Dispatch target')
        require(origin['source'] == reference['source'] and origin['trampoline_sha256'] == reference['trampoline_sha256']
                and generated == reference['sha256'] == pre.get('modules', {}).get(module, pre)['generated_sha256'],
                'Generated control drift')
        require(attempt['dispatch_origin'] == record['dispatch_origin']
                and attempt['marker'] == record['marker'] == origin['marker'] == identity
                and not record.get('observer_invalid') and not attempt.get('observer_invalid')
                and not record.get('forced_origin') and origin.get('reached', True)
                and origin.get('hits', 1) > 0, 'Invalid observation')
        require(attempt['XML_sha256'] == digest and attempt['raw_exit'] == len(failures)
                and attempt['score'] == 'NONE', 'Untrusted outcome')
        if number == '05':
            require(len(failures) == 1, 'Missing mode failure')
            check_json_observation(identity, failures[0])
        result[identity] = dict(run=claim['run_id'], xml_sha256=digest, node=nodes[0],
                                clean_xml=clean[module][0], forced_xml=forced[module][0],
                                generated=generated, failed=bool(failures))
    require(set(clean) == set(forced) and len(result) == len(ids), 'Control coverage')
    return result


def verify_review(directory):
    """Verify all reviewed diagnostics. No aggregate or submitted score can authorize a seal."""
    return _verify_snapshot(_read_pinned(directory))


def _verify_snapshot(files):
    build = json.loads(files['gh-quality-03/manifest.json'])
    catalogue = json.loads(files['catalogue/catalogue.json'])
    check_catalogue(catalogue, build, ROOT)
    profile = build['source_sha256']
    for name, digest in profile.items():
        if name.startswith('src/') and name.endswith('.py'):
            require(sha((ROOT / name).read_bytes()) == digest, 'Candidate source changed')
    cat = _unique(catalogue['rows'])
    pairs = json.loads(files['certification/m3-pairs.json'])
    require(pairs['rule'] == 'CRLF_TO_LF_EXACT_BYTES' and pairs['credit'] == 0, 'Invalid reconstruction')
    proof = {}
    for path, pair in pairs['pairs'].items():
        require(pair['catalogue_sha256'] == catalogue['generated_sha256'][path]
                and pair['source_sha256'] == profile[path], 'Reconstruction source')
        for item in pair['proofs']:
            i = item['id']
            require(i not in proof and cat[i]['module'] == path
                    and item['diff_sha256'] == cat[i]['diff_sha256']
                    and item['function_sha256'] == cat[i]['original_function_AST_sha256'], 'Reconstruction identity')
            proof[i] = pair['pilot_sha256']
    require(len(proof) == 174, 'Reconstruction coverage')
    current = {}
    for number in RUNS:
        batch = _review_run(files, number, cat, profile)
        overlap = current.keys() & batch.keys()
        expected = set(IDS[1:]) if number == '05' else set()
        if number == '14':
            expected = {f'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_{n}' for n in (93, 140, 244)}
            require(all(not current[i]['failed'] and batch[i]['failed'] for i in expected), 'Replacement results')
        require(overlap == expected, 'Unexpected duplicate pilot')
        current.update(batch)

    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf-8-sig')))))
    observations = table('m2-observations.csv')
    register = table('m5-register.csv')
    scope = table('m5-equivalences.csv')
    causal = table('m4-causal.csv')
    require(len(scope) == 101 and set(scope) == {i for i, x in register.items() if x['bucket'] == 'SCOPE_REVIEW'},
            'Incomplete equivalence review')
    require(set(causal) == {i for i, x in current.items() if x['failed']}, 'Missing failure evidence')
    for i, entry in scope.items():
        require(entry['approved'] == entry['execution_authorized'] == 'NO'
                and entry['credit'] == '0' and entry['route'] == register[i]['scope_review']
                and entry['diff_sha256'] == register[i]['diff_sha256']
                and entry['function_sha256'] == register[i]['function_sha256'], 'Unreviewed scope')
    for i, entry in causal.items():
        require(entry['credit'] == '0' and entry['xml_sha256'] == current[i]['xml_sha256']
                and entry['diff_sha256'] == cat[i]['diff_sha256'] and entry['node'] == current[i]['node'],
                'Failure evidence mismatch')
    require(len(current) == 527 and current.keys() == observations.keys() and register.keys() == cat.keys(),
            'Incomplete register')
    for i, row in register.items():
        require(row['diff_sha256'] == cat[i]['diff_sha256']
                and row['function_sha256'] == cat[i]['original_function_AST_sha256'], 'Register identity')
        require(row['credit'] == '0' and row['verdict'] == 'UNRESOLVED'
                and row['execution_authorized'] == 'NO', 'Unsupported credit')
        if i not in current:
            require(not row['xml_sha256'], 'Unsupported observation')
            continue
        actual = current[i]
        require(row['xml_sha256'] == actual['xml_sha256'] and
                all(observations[i][k] == v for k, v in actual.items() if k != 'failed'), 'Observation mismatch')
        require(actual['generated'] == proof.get(i, catalogue['generated_sha256'][cat[i]['module']]),
                'Generated bytes mismatch')
        require(actual['failed'] == (row['cohort'] == 'OBSERVATIONS'), 'Outcome mismatch')
    require(sum(x['failed'] for x in current.values()) == 511, 'Failure count')
    history = json.loads(files['certification/m5-sources.json'])
    seen = set()
    counts = Counter()
    changed = []
    for key, record in history.items():
        number, name = key.split('/', 1)
        expected = json.loads(files[f'gh-preflight-{number}/receipt.json'])['bindings']['test_files'][name]
        source = record['source'].encode()
        require(sha(source) == expected == record['sha256'], 'Historical source mismatch')
        run = json.loads(files[f'gh-pilot-{number}/run.json'])
        require(run['head_sha'] == record['revision'], 'Historical commit mismatch')
        # Preserve the recorded M5 observation, not the current host's newline convention.
        local = ROOT / name
        state = record['state']
        if state == 'ARCHIVED':
            require(not local.exists() and not local.is_symlink(), 'Review test profile drift')
        else:
            reference = history['05/' + TEST]['sha256'] if name == TEST else record['sha256']
            expected = 'CHANGED' if reference != record['sha256'] else 'LINE_ENDINGS'
            require(state == expected and not local.is_symlink() and local.is_file()
                    and _matches_git_test(local.read_bytes(), reference), 'Review test profile drift')
        if state in ('ARCHIVED', 'CHANGED'):
            changed.append(key)
        for identity in record['ids']:
            require(identity not in seen and current[identity]['run'] == str(run['id'])
                    and current[identity]['node'].split('::')[0] == name, 'Historical test linkage')
            seen.add(identity)
            counts[state] += 1
    require(seen == set(current), 'Missing test source')
    return dict(candidate=BASE, test_profiles=dict(counts), changed_tests=changed, pilots=len(RUNS), observed=len(current), failed=511, passed=16,
                count_only_reservations=1, credited=0, unresolved=len(register), release_ready=False)


# M6 distinguishes a test failure on the recorded profile from a release decision.
_MEMORY_ERRORS = {
    1: "AttributeError: 'NoneType' object has no attribute 'remember'",
    4: 'TypeError: Memory remembers public RunResult values',
    5: 'TypeError: Memory remembers public RunResult values',
    10: "KeyError: 'XXexecution_idXX'",
    11: "KeyError: 'EXECUTION_ID'",
    12: 'TypeError: Expected finite JSON data',
    17: "KeyError: 'execution_id'",
    18: "KeyError: 'execution_id'",
    25: 'TypeError: the JSON object must be str, bytes or bytearray, not NoneType',
    29: "TypeError: cannot use 'dict' as a dict key (unhashable type: 'dict')",
    35: 'TypeError: the JSON object must be str, bytes or bytearray, not NoneType',
    39: "TypeError: unsupported operand type(s) for +: 'NoneType' and 'int'",
}


def _native_error(identity, final):
    name, ordinal = identity.rsplit('__mutmut_', 1)
    number = int(ordinal)
    if name == 'agentic_systems._context.xǁMemoryǁremember':
        return final == _MEMORY_ERRORS.get(number)
    if name == 'agentic_systems._context.xǁMemoryǁ__init__' and number in (5, 6):
        return final == 'ValueError: Memory capacity must be a positive integer'
    if name == 'agentic_systems._doctor.x__requirements':
        if number == 8:
            return final == "KeyError: 'optional-dependencies'"
        return number in (52, 54) and final == 'TypeError: Value after * must be an iterable, not NoneType'
    if name == 'agentic_systems._tools.x_load_skill':
        if number == 7:
            return final == 'AssertionError: must not execute'
        return number == 58 and re.fullmatch(
            r'ModuleNotFoundError: import of _loaded_skill_[0-9a-f]{32}\.skill halted; None in sys.modules',
            final) is not None
    return (name == 'agentic_systems._tools.x_tool' and number == 17
            and final.startswith("AttributeError: 'AnonymousQuote' object has no attribute '__name__'"))


def _raise_literal(line):
    stmt, = ast.parse(line).body
    require(isinstance(stmt, ast.Raise) and isinstance(stmt.exc, ast.Call)
            and stmt.cause is None and not stmt.exc.keywords
            and isinstance(stmt.exc.func, ast.Name) and len(stmt.exc.args) == 1
            and isinstance(stmt.exc.args[0], ast.Constant), 'Expected a literal diagnostic')
    return stmt.exc.func.id, stmt.exc.args[0].value


def _causal_result(identity, row, delta, failure):
    text = failure.text or ''
    finding = row['finding']
    group = row['review_group']
    changes = delta.splitlines()[3:]
    old, new = ([s[1:].strip() for s in changes if s.startswith(sign)] for sign in ('-', '+'))
    require(old == json.loads(row['removed']) and new == json.loads(row['added']), 'Different edit')
    target = re.escape(identity.rsplit('.', 1)[1])
    frame = r'(?m)^\s*File "/opt/project/mutants/' + re.escape(row['module']) + r'", line \d+, in ' + target + r'\s*$'
    last = text.split('Traceback (most recent call last):')[-1]
    if finding in ('DIAGNOSTIC_LITERAL', 'DIAGNOSTIC_PREFIX'):
        first, split, tail = text.partition('During handling of the above exception, another exception occurred:')
        require(split and re.search(frame, first) and 'assert caught.value.args == (message,)' in tail,
                'Missing diagnostic chain')
        if finding == 'DIAGNOSTIC_LITERAL':
            kind, expected = _raise_literal(old[0])
            changed_kind, observed = _raise_literal(new[0])
            require(kind == changed_kind and expected != observed, 'Diagnostic did not change')
        else:
            require(identity == 'agentic_systems._context.x__scope_context__mutmut_13', 'Unexpected prefix')
            kind = 'ValueError'
            expected, observed = 'Conflicting Context key: value', 'XXConflicting Context key: XXvalue'
        require(len(old) == len(new) == 1 and new[0] in first
                and first.rstrip().endswith(f'{kind}: {observed}')
                and f'At index 0 diff: {observed!r} != {expected!r}' in tail, 'Diagnostic mismatch')
        return 'DIAGNOSTIC_CONFIRMED'
    if finding == 'SERIALIZATION_MODE':
        check_json_observation(identity, failure)
        return 'MODE_CONFIRMED'
    if finding == 'ATTEMPT_BEFORE_VALIDATION':
        extra = {93: "('call', datetime.timedelta(0))", 140: "('discover_resources', '1')",
                 244: "('discover', '1')"}[int(identity.rsplit('_', 1)[1])]
        require('assert attempts ==' in last and last.count('Left contains') == 1
                and ('Left contains one more item: ' + extra) in [line.strip() for line in last.splitlines()],
                'No extra attempt')
        return 'EXTRA_ATTEMPT_CONFIRMED'
    if finding in ('NATIVE_FRAME', 'NATIVE_CHANGED_LINE'):
        require(re.search(frame, last) and _native_error(identity, last.rstrip().splitlines()[-1]),
                'Native exception mismatch')
        return 'NATIVE_EXCEPTION_CONFIRMED'
    if finding == 'NEXT_NO_DEFAULT':
        require(re.search(frame, text) and 'StopIteration\n\nThe above exception was the direct cause' in text
                and last.rstrip().endswith('RuntimeError: coroutine raised StopIteration'), 'Coroutine chain')
        return 'COROUTINE_EXCEPTION_CONFIRMED'
    if finding == 'LATER_VALIDATION':
        require(re.search(frame, text) and ' or ' in old[0] and ' and ' in new[0]
                and 'annotate the parameter accordingly' in last
                and 'Tool schemas must be Pydantic model classes' in last, 'Validation chain')
        return 'LATER_VALIDATION_CONFIRMED'
    if finding == 'SCHEMA_INTERCEPT':
        require('Validation attempted to fetch an external schema' in last and 'assert not [True]' in last,
                'Missing interceptor')
        return 'COUNT_ONLY_RESERVATION'
    if group == 'SIGNATURE_REVIEW':
        return finding
    require(group in {'EFFECT_REVIEW', 'DOUBLE_REVIEW', 'OBSERVER_ORDER', 'MASKED_CAUSE'}, 'Unknown finding')
    return group


def _historical_cases(files, observations, catalogue):
    sources = json.loads(files['certification/m5-sources.json'])
    result = {}
    for number in RUNS:
        run = str(json.loads(files[f'gh-pilot-{number}/run.json'])['id'])
        data = _members(files[f'gh-pilot-{number}/evidence.zip'])
        receipt = data['receipt.json']
        for record in data['junit-records.json']:
            identity = record['phase']
            if identity not in observations or observations[identity]['run'] != run:
                continue
            digest, nodes, failures = _cases(record)
            path, node = nodes[0].split('::', 1)
            test = sources[number + '/' + path]
            source = test['source']
            if number in ('04', '05'):
                change, = receipt['fixture_preview_delta']
                previous = receipt['bindings']['source107'][MODULE]
                require(change['before'] == test['sha256'] and source.count(previous) == 1,
                        'Unrecognized fixture')
                source = source.replace(previous, receipt['generated_sha256'])
                require(sha(source.encode()) == change['after'], 'Fixture replacement mismatch')
            local = ROOT / path
            state = test['state']
            if state == 'CHANGED':
                def declaration(code):
                    fn, = [n for n in ast.parse(code).body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                           and n.name == node.split('[', 1)[0]]
                    return ast.dump(fn)
                require(declaration(test['source']) == declaration(local.read_bytes()), 'Test function changed')
                state = 'SAME_FUNCTION_CHANGED_FILE'
            require(identity not in result and digest == observations[identity]['xml_sha256']
                    and identity in test['ids'] and observations[identity]['node'] == nodes[0], 'Test binding')
            result[identity] = (state, test['sha256'], source, failures[0] if failures else None)
    require(set(result) == set(observations), 'Missing historical case')
    return result


def _check_argument(identity, row, entry, observed):
    require(row['approval'] == 'NONE' and row['credit'] == '0'
            and row['execution_authorized'] == 'NO' and row['verdict'] == 'UNRESOLVED', 'Scope escalation')
    require(row['source'] == entry['module'] and row['function_sha256'] == entry['original_function_AST_sha256']
            and row['diff_sha256'] == entry['diff_sha256'], 'Different scope identity')
    raw = (ROOT / entry['module']).read_bytes()
    require(row['source_sha256'] == sha(raw) and row['proof'] and row['limit'], 'Missing proof')
    lines = raw.decode().splitlines()
    n = int(row['line']) - 1
    require(0 <= n < len(lines) and lines[n].strip() == row['original'], 'Source location')
    changes = entry['diff'].splitlines()[3:]
    for sign, field in (('-', 'original'), ('+', 'change')):
        require([s[1:].strip() for s in changes if s.startswith(sign)] == [row[field]], 'Unexpected rewrite')
    require(row['node'] == observed.get('node', '') and row['xml_sha256'] == observed.get('xml_sha256', ''),
            'Wrong pass witness')
    if row['argument'].startswith('CAST_'):
        # Compare the whole AST after erasing only the type argument of this one cast.
        def projected(source):
            tree = ast.parse(source)
            call, = [x for x in ast.walk(tree) if isinstance(x, ast.Call) and x.lineno == n + 1
                     and isinstance(x.func, ast.Name) and x.func.id == 'cast']
            require(len(call.args) == 2 and not call.keywords and
                    not any(isinstance(t, ast.Call) for t in ast.walk(call.args[0])), 'Unexpected cast effect')
            call.args[0] = ast.Constant(None)
            return ast.dump(tree)
        indent = lines[n][:len(lines[n]) - len(lines[n].lstrip())]
        lines[n] = indent + row['change']
        require(projected(raw) == projected('\n'.join(lines)), 'Cast value changed')


def _decisions(files):
    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf-8-sig')))))

    registry = table('m5-register.csv')
    observations = table('m2-observations.csv')
    signals = table('m4-causal.csv')
    arguments = table('m6-equivalences.csv')
    catalogue = _unique(json.loads(files['catalogue/catalogue.json'])['rows'])
    history = _historical_cases(files, observations, catalogue)
    require(set(arguments) == {i for i, x in registry.items() if x['scope_review'] == 'DIRECT_ARGUMENT'},
            'Missing equivalence review')
    require(Counter(x['route'] for x in arguments.values()) ==
            Counter(SEMANTIC_ARGUMENT=29, STANDARD_CODEC=7, PINNED_DEFAULT=1, PRIVATE_CACHE=1), 'Scope groups')
    rows = []
    for i, old in sorted(registry.items()):
        key = catalogue[i]
        diagnosis = old['route']
        status = 'NO_CANDIDATE_OBSERVATION'
        profile = test_digest = ''
        case = observations.get(i, {})
        if case:
            profile, test_digest, source, failure = history[i]
            if failure is not None:
                row = signals[i]
                require(row['test_sha256'] == test_digest and row['test_statement'] ==
                        source.splitlines()[int(row['test_line']) - 1].strip(), 'Test assertion changed')
                diagnosis = _causal_result(i, dict(row, module=key['module']), key['diff'], failure)
                status = 'TEST_FAILURE' if diagnosis.endswith('_CONFIRMED') else 'REVIEW_FAILURE'
            else:
                status = 'SINGLE_TEST_PASS'
        scope = arguments[i]['route'] if i in arguments else old['scope_review']
        if i in arguments:
            _check_argument(i, arguments[i], key, case)
        rows.append(dict(id=i, diff_sha256=key['diff_sha256'], function_sha256=key['original_function_AST_sha256'],
                         cohort=old['cohort'], bucket=old['bucket'], profile=profile, technical_result=status,
                         finding=diagnosis, equivalence_review=scope, run=case.get('run', ''),
                         node=case.get('node', ''), test_sha256=test_digest, xml_sha256=case.get('xml_sha256', ''),
                         clean_xml=case.get('clean_xml', ''), forced_xml=case.get('forced_xml', ''),
                         control=old['clean_candidate'] or old['server_control'],
                         verdict='UNRESOLVED', credit='0', execution_authorized='NO'))
    return rows


def _validate_decisions(files):
    expected = _decisions(files)
    supplied = list(csv.DictReader(io.StringIO(files['certification/m6-register.csv'].decode('utf8'))))
    require(len(expected) == 3101 and supplied == expected, 'Adjudication ledger mismatch')
    decisions = Counter(r['technical_result'] for r in expected)
    require(decisions == Counter(TEST_FAILURE=93, REVIEW_FAILURE=418, SINGLE_TEST_PASS=16,
                                 NO_CANDIDATE_OBSERVATION=2574), 'Technical coverage')
    return dict(technical_results=dict(decisions), reviewed_arguments=38, release_credits=0)


def verify_adjudication(directory, *, through_m6=False, through_m7=False, through_m8=False, through_m9=False,
                        through_m10=False, through_m11=False, through_m12=False, through_m13=False,
                        through_m14=False, through_m15=False, through_m16=False, through_m17=False, through_m18=False, through_m19=False, through_m20=False, through_m21=False, through_m22=False, through_m23=False, through_m24=False, through_m25=False, through_m26=False, through_m27=False, through_m28=False):
    # Use one snapshot for both the historical replay and the decision rules.
    files = _read_pinned(directory)
    report = _verify_snapshot(files)
    for key, expected in {
        'certification/m6-equivalences.csv': 'fe058bc0a7165ee0217d5c558d679dd4523c4439d7c4d969cbbd55717bc135b8',
        'certification/m6-register.csv': '13ad3c56ea68d1e325bfb3853b852ad2623f46b687fb2b40e26911df48e4ab4d',
    }.items():
        with (directory / key).open('rb') as stream:
            data = stream.read(5_000_000)
        require(sha(data) == expected, 'Adjudication source changed: ' + key)
        files[key] = data
    summary = dict(report, **_validate_decisions(files))
    if through_m6:
        return summary
    report = _validated_m7(directory, files, summary)
    if through_m7:
        return report
    report = _validated_m8(directory, files, report)
    if through_m8:
        return report
    report = _validated_m9(directory, files, report)
    if through_m9:
        return report
    report = _validated_m10(directory, files, report)
    if through_m10:
        return report
    report = _validated_m11(directory, files, report)
    if through_m11:
        return report
    report = _validated_m12(directory, files, report)
    if through_m12:
        return report
    report = _validated_m13(directory, files, report)
    if through_m13:
        return report
    report = _validated_m14(directory, files, report)
    if through_m14:
        return report
    report = _validated_m15(directory, files, report)
    if through_m15:
        return report
    report = _validated_m16(directory, files, report)
    if through_m16:
        return report
    report = _validated_m17(directory, files, report)
    if through_m17:
        return report
    report = _validated_m18(directory, files, report)
    if through_m18:
        return report
    report = _validated_m19(directory, files, report)
    if through_m19:
        return report
    report = _validated_m20(directory, files, report)
    if through_m20:
        return report
    report = _validated_m21(directory, files, report)
    if through_m21:
        return report
    report = _validated_m22(directory, files, report)
    if through_m22:
        return report
    report = _validated_m23(directory, files, report)
    if through_m23:
        return report
    report = _validated_m24(directory, files, report)
    if through_m24:
        return report
    report = _validated_m25(directory, files, report)
    if through_m25:
        return report
    report = _validated_m26(directory, files, report)
    if through_m26:
        return report
    report = _validated_m27(directory, files, report)
    if through_m27:
        return report
    report = _validated_m28(directory, files, report)
    return report if through_m28 else _validated_m29(directory, files, report)


# The review checkout can expose either the LF Git blob or its uniform CRLF checkout.
# Reject mixed endings, unrelated files, and any other byte change.
def archived_boundary(data):
    """Recover the exact prior file for receipts from unchanged sibling tests."""
    require(sha(data) == 'bae34f6794085266ab3a0eca3942bd41704d6e0c169d9b7c97a5e69357f88536',
            'Boundary source drift')
    start = data.index(b'def test_abandoned_waiter_is_skipped_after_owner_dequeue(')
    end = data.index(b'\ndef ', start + 1)
    waiter = data[start:end].replace(b'timeout_s=2.0', b'timeout_s=0.05', 1)
    first = waiter.index(b'        # Limit the queued operation')
    last = waiter.index(b'ThreadPoolExecutor(max_workers=1)')
    original = data[:start] + waiter[:first] + b'        with ' + waiter[last:] + data[end:]
    require(sha(original) == 'ace968e752a2954d298c871faee2261161373f60db86e912d2a3e104803e2f29',
            'Archived boundary source drift')
    return original


def _matches_git_test(data, digest):
    if data is None or digest is None:
        return data is None and digest is None
    if b'\r' in data:
        if data.count(b'\r\n') != data.count(b'\n') or data.count(b'\r') != data.count(b'\n'):
            return False
        data = data.replace(b'\r\n', b'\n')
    if digest == 'ace968e752a2954d298c871faee2261161373f60db86e912d2a3e104803e2f29' and sha(data) != digest:
        data = archived_boundary(data)
    return sha(data) == digest


def _git_profiles(files):
    data = files['certification/m7-profiles.json']
    require(sha(data) == 'a11e9ea00f464921fee7952e7b411e20c9d1531b7962ac5cf97ae8a9bf210857',
            'Untrusted Git profiles')
    info = json.loads(data)
    require(info['base'] == BASE and info['review'] == 'c996244d246ddd7cf20363ac91f3f922875c410d',
            'Unknown review commit')
    for name, digest in info['review_files'].items():
        path = ROOT / name
        require(not path.is_symlink() and _matches_git_test(path.read_bytes() if path.exists() else None, digest),
                'Review test profile drift: ' + name)
    result = {}
    for n in RUNS:
        tests = json.loads(files[f'gh-preflight-{n}/receipt.json'])['bindings']['test_files']
        require(info['profiles'][n] == tests, 'Preflight test drift')
        result[n] = tuple(all(info[k][f] == h for f, h in tests.items())
                          for k in ('candidate_files', 'review_files'))
    return result


def _native_observation(row, trace, num):
    line = int(row['test_line'])
    name = row['node'].split('::')[0].split('/')[-1]
    suffix = trace.splitlines()[-1]
    if row['finding'] == 'NO_EXPECTED_EXCEPTION':
        expected = 'ValueError' if line == 170 else 'TypeError'
        require(suffix == 'Failed: DID NOT RAISE ' + expected, 'Wrong missing exception')
        return 'MISSING_REJECTION'
    keys = {158: 'revision', 130: 'install_argv', 172: 'description'}
    if suffix.startswith('KeyError:'):
        require(line in keys and suffix == f"KeyError: '{keys[line]}'", 'Unexpected missing key')
        return 'MISSING_FIELD'
    if suffix.startswith('TypeError:'):
        expected = ("object of type 'NoneType' has no len()" if line == 24 and num in (36, 38)
                    else "'NoneType' object is not subscriptable")
        require(line in (24, 125) and suffix == 'TypeError: ' + expected, 'Unexpected null')
        return 'NULL_CONTAINER'
    require('AssertionError: assert ' in trace, 'Not a value assertion')
    detail = trace.rsplit('AssertionError: assert ', 1)[1]
    if line == 31:
        hashes = re.findall(r'(?m)^  [+-] ([a-f0-9]{64})$', detail)
        require(len(set(hashes)) == 2, 'Fingerprint witness')
        return 'FINGERPRINT'
    if line == 159 and 'memory' in name:
        require(detail.startswith('False') and 'all(<generator' in detail, 'Aggregate predicate')
        return 'AGGREGATE_ONLY'
    if line == 201:
        require(detail.startswith('(False)') and 'RunResult' in detail, 'Tool effect')
        return 'COMPOUND_RESULT'
    if line == 259:
        effect = 'None is RunResult' if 'adaptation' in name else '== []'
    elif line == 158:
        effect = {13: '[None, None]', 14: '[-1, -2]', 15: '[2, 4]'}[num]
        if '__init__' in row['id']:
            effect = '[2, 3]'
        require('== [1, 2]' in detail, 'Revision sequence')
    elif line in (67, 118):
        require('Extra items in the left set:' in detail and 'Extra items in the right set:' in detail, 'Changed field set')
        return 'FIELD_SET'
    elif line == 88:
        effect = "'0.1.0' == 'legacy-version'" if num in (6, 12) else "'instructions':"
    elif line == 124:
        effect = 'incompatible' if num == 24 else "== 'ok'"
    elif line == 163:
        effect = 'None == {}' if num in (28, 30) else '{} =='
    else:
        effects = {
            9: '0 == 1', 24: '0 == 1', 25: 'None ==', 42: 'Differing items:',
            75: 'None ==', 81: "'null' ==", 87: "'' == 'Authored pricing", 91: "'{}' ==",
            113: 'Left contains one more item', 130: 'At index 4 diff:', 132: '21 == 20',
            151: "== ''", 159: "== ''", 171: "'context' not in", 172: "'' ==",
            173: '{} ==', 177: 'excluded-dev', 187: '1 == 2',
            202: 'synthetic-second-local', 216: 'excluded-all' if num != 73 else 'excluded-weird',
            221: 'synthetic-outer', 227: 'Tokyo quantity must be positive', 257: '0 == 1',
            260: '== []', 313: "At index 0 diff: '' != '/'",
        }
        effect = effects[line]
    require(effect in detail, f'Native witness {line} {num}')
    return 'NATIVE_VALUE'


def _session_observation(row, trace, num):
    group = row['finding']
    if group == 'FACTORY_BINDING':
        effect = {1: 'DID NOT RAISE ValueError', 31: 'None is MemoryObjectReceiveStream',
                  32: 'None is MemoryObjectSendStream', 33: 'None == datetime.timedelta',
                  36: 'None == datetime.timedelta', 34: "'write_stream'", 35: "'write_stream'"}[num]
    elif group == 'SESSION_DIALECT':
        if num in (14, 16, 17):
            require('jsonschema.exceptions.SchemaError:' in trace and 'RuntimeError: Invalid schema for tool quote' in trace,
                    'Missing schema exception chain')
            return 'DIALECT_REJECTED'
        effect = {22: 'MCP schema validation failed', 23: 'MCP JSON object required',
                  24: 'MCP requires JSON Schema 2020-12', 25: "positional argument: 'schema'",
                  26: 'MCP requires JSON Schema 2020-12', 27: 'MCP schema validation failed',
                  28: 'MCP schema validation failed', 29: "positional argument: 'value'",
                  30: "positional argument: 'value'"}[num]
    elif group == 'SESSION_DELEGATION':
        effect = {15: 'AssertionError: assert <class', 18: 'DID NOT RAISE RuntimeError',
                  19: "has no attribute 'structuredContent'", 20: "positional argument: 'result'",
                  21: "positional argument: 'result'"}[num]
    elif num in (2, 3):
        effect = 'Awaited 0 times' if num == 2 else "KeyError: 'quote'"
    else:
        require(4 <= num <= 13 and ('AssertionError:' in trace or 'format' in trace), 'Logger observation')
        return 'LOGGER_DEPENDENT'
    require(effect in trace.rsplit('Traceback (most recent call last):', 1)[-1], f'Session witness {num}')
    return 'SESSION_CONTRACT'


def _owner_observation(row, trace, num):
    group = row['finding']
    line = int(row['test_line'])
    detail = trace.rsplit('AssertionError: ', 1)[-1]
    if group == 'CANCEL_NOTICE':
        effect = ('[None] == [701]' if num == 315 else '[701] == []' if num in (304, 307, 309, 311, 312)
                  else '[] == [701]')
        require(detail.startswith('assert ' + effect), 'Cancellation mismatch')
        return 'CANCEL_REQUEST' if num != 315 else 'CANCEL_ID'
    if group == 'RECEIPT_COPY':
        effect = "{'id': 700} != {'id': 701}" if num == 90 else 'None =='
        require(effect in detail, 'Receipt mismatch')
        return 'RECEIPT_CORRELATION'
    if group == 'RETURNED_VALUE':
        if num in (109, 192, 281):
            require('_ProtocolError(' in detail, 'Expected masked error')
            return 'MASKED_CAUSE'
        require(' == ' in detail and '_ProtocolError(' not in detail, 'Unexpected wrapped result')
        return 'RESPONSE_VALUE'
    if group == 'WRAPPED_ERROR':
        require('_ProtocolError(' in detail, 'Missing generic error')
        return 'MASKED_CAUSE'
    if group == 'TRANSPORT_DOUBLE':
        return 'SYNTHETIC_CONFIGURATION'
    if group in ('OPTIONAL_EFFECT', 'DEFAULT_DOMAIN', 'REQUIRED_BINDING'):
        require('TypeError: test_owner.' in trace and 'missing 1 required' in trace, 'Missing binding error')
        return group
    require(group == 'OWNER_STATE', 'Unknown client group')
    if line == 178:
        if num in (297, 298, 318, 319):
            expected = {297: 'XXmethodXX', 298: 'METHOD', 318: 'XXidXX', 319: 'ID'}[num]
            require(trace.rstrip().endswith(f"KeyError: '{expected}'"), 'Incorrect dictionary key')
        else:
            symptoms = {
                3: 'cannot unpack non-iterable', 9: 'MCP url must be a string', 17: 'MCP url must be a string',
                34: 'cast() missing', 35: 'cast() missing', 58: 'unsupported type for timedelta',
                62: "has no attribute 'protocolVersion'", 64: 'MCP protocol or capability mismatch',
                65: 'MCP protocol or capability mismatch', 78: 'cannot unpack non-iterable',
                293: 'not an iterator', 294: 'not an iterator', 296: 'not iterable',
                316: "positional argument: 'request_id'", 317: "positional argument: 'request_id'",
            }
            if num in (12, 13, 14, 19, 20):
                require('missing 1 required positional argument' in trace.splitlines()[-1], 'Constructor')
            else:
                require(symptoms[num] in trace.splitlines()[-1], 'Client exception mismatch')
        return 'OWNER_EXCEPTION'
    if line in (175, 179, 183, 184, 201):
        return 'PRIVATE_STATE_OR_MESSAGE'
    if line == 180:
        require('assert (not ' in detail, 'Queue outcome')
        return 'QUEUE_STATE'
    effect = {173: 'DID NOT RAISE _ProtocolError', 181: 'cannot unpack non-iterable NoneType',
              200: "assert <class 'dict'>"}[line]
    require(effect in detail, 'Client outcome')
    return 'CLIENT_RESULT'


def _observation_group(row, trace):
    finding = row['finding']
    number = int(row['id'].rsplit('_', 1)[1])
    if finding in ('NATIVE_ASSERTION', 'NO_EXPECTED_EXCEPTION'):
        return _native_observation(row, trace, number)
    if finding == 'DOCTOR_BOUNDARY':
        return 'SYNTHETIC_PROVIDER'
    if finding == 'SCHEMA_INTERCEPT':
        return 'COUNT_ONLY_RESERVATION'
    if finding.startswith('SESSION_') or finding == 'FACTORY_BINDING':
        return _session_observation(row, trace, number)
    return _owner_observation(row, trace, number)


_SUPPORTED_EFFECTS = {
    'MISSING_REJECTION', 'MISSING_FIELD', 'NULL_CONTAINER', 'FINGERPRINT', 'FIELD_SET', 'NATIVE_VALUE',
    'DIALECT_REJECTED', 'SESSION_CONTRACT', 'CANCEL_REQUEST', 'CANCEL_ID', 'RECEIPT_CORRELATION',
    'RESPONSE_VALUE', 'OWNER_EXCEPTION', 'CLIENT_RESULT',
}


def _admission_route(r, row, number, match, profile, cat, observations):
    require(row['technical_result'] == 'TEST_FAILURE' and row['credit'] == '0' and row['score'] == 'NONE'
            and row['execution_authorized'] == 'NO' and row['verdict'] == 'UNRESOLVED'
            and row['policy'] == 'NOT_ADMITTED', 'Unsupported admission')
    for key in ('id', 'diff_sha256', 'function_sha256', 'run', 'node', 'test_sha256', 'xml_sha256',
                'clean_xml', 'forced_xml', 'finding'):
        require(row[key] == r[key], 'Different admission: ' + key)
    path = r['node'].split('::', 1)[0]
    generated = observations[r['id']]['generated']
    entry = cat[r['id']]
    require(row['pilot'] == number and generated == row['pilot_generated_sha256']
            and profile['profiles'][number][path] == row['test_sha256'], 'Admission linkage')
    if profile['review_files'][path] is None:
        route = 'ARCHIVED_NODE'
    elif not match[1]:
        route = 'ARCHIVED_PEER'
    elif number == '05':
        route = 'FIXTURE_REBOUND'
    elif entry != generated:
        route = 'GENERATED_RECONCILED'
    else:
        route = 'TEST_AND_GENERATED_MATCH'
    require(row['route'] == route and row['catalogue_generated_sha256'] == entry, 'Admission class')
    return route


def _resolve_m7(files):
    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf-8-sig')))))
    matches = _git_profiles(files)
    profiles = json.loads(files['certification/m7-profiles.json'])
    rows = table('m6-register.csv')
    admissions = table('m7-admission.csv')
    signals = table('m4-causal.csv')
    observations = table('m2-observations.csv')
    plan = table('m6-plan.csv')
    catalogue = json.loads(files['catalogue/catalogue.json'])
    cat = _unique(catalogue['rows'])
    generated = {i: catalogue['generated_sha256'][c['module']] for i, c in cat.items()}
    history = _historical_cases(files, observations, cat)
    run_numbers = {str(json.loads(files[f'gh-pilot-{n}/run.json'])['id']): n for n in RUNS}
    require(set(admissions) == {i for i, r in rows.items() if r['technical_result'] == 'TEST_FAILURE'}
            and len(admissions) == 93 and plan.keys() == rows.keys(), 'M7 coverage')
    seen = set()
    output = []
    for i, item in rows.items():
        r = dict(item)
        number = run_numbers.get(item['run'])
        lane = plan[i]['lane']
        route = 'DEFERRED'
        candidate = review = ''
        if number:
            candidate, review = ('MATCH' if flag else 'GAP' for flag in matches[number])
        if i in admissions:
            route = _admission_route(item, admissions[i], number, matches[number], profiles,
                                     generated, observations)
        elif lane == 'CAUSAL_REVIEW':
            require(item['technical_result'] == 'REVIEW_FAILURE' and not item['control'], 'Wrong M7 subset')
            _, digest, source, failure = history[i]
            signal = signals[i]
            require(failure is not None and digest == signal['test_sha256'], 'Wrong witness')
            line = int(signal['test_line'])
            code = source.splitlines()[line - 1].strip()
            path = item['node'].split('::', 1)[0]
            marker = f'/{path}", line {line}, in {signal["test_function"]}'
            require(code == signal['test_statement'] and marker in failure.text and code in failure.text,
                    'Mismatched assertion location: ' + i)
            route = _observation_group(signal, failure.text)
            if route == 'OWNER_EXCEPTION':
                require(signal['trace'] == 'FINAL_FRAME' and
                        'in ' + i.rsplit('.', 1)[1] + '\n' in failure.text, 'Missing owner frame')
            if route == 'SESSION_CONTRACT' and signal['finding'] == 'FACTORY_BINDING' and line in (29, 30):
                route = 'PRIVATE_SESSION_FIELDS'
            if route in _SUPPORTED_EFFECTS:
                r['technical_result'] = 'TEST_FAILURE'
            seen.add(item['node'])
        elif lane == 'OBSERVER_COMPARISON':
            require(item['technical_result'] == 'REVIEW_FAILURE' and item['control'], 'Missing observer')
            route = 'COMPARE_NEW_OBSERVER'
        else:
            require(item['technical_result'] not in ('REVIEW_FAILURE', 'TEST_FAILURE'), 'Unhandled failure')
        r.update(m6_result=item['technical_result'], m7_lane=lane, m7_evidence=route,
                 candidate_test_set=candidate, review_test_set=review)
        output.append(r)
    require(len(seen) == 51 and sum(r['m7_lane'] == 'CAUSAL_REVIEW' for r in output) == 315, 'Wrong M7 nodes')
    return output


def _validated_m7(directory, files, report):
    for name, digest in {
        'm6-plan.csv': '66db4c4779edee63338ee34a2c394a0836b7aa34d9dcf8b5d7ff451e2347b760',
        'm7-profiles.json': 'a11e9ea00f464921fee7952e7b411e20c9d1531b7962ac5cf97ae8a9bf210857',
        'm7-admission.csv': '07cfc581b96e75da1d043273937a689db72bc16debde442e48db35efcd09c4f1',
        'm7-register.csv': 'eebf3f07f9f50ae74581189c6fd990c261a53b3a1836323c209d32597c2bf4e9',
    }.items():
        path = 'certification/' + name
        with (directory / path).open('rb') as stream:
            data = stream.read(5_000_000)
        require(sha(data) == digest, 'M7 evidence changed: ' + path)
        files[path] = data
    rows = _resolve_m7(files)
    supplied = list(csv.DictReader(io.StringIO(files['certification/m7-register.csv'].decode('utf8'))))
    require(supplied == rows, 'M7 verdict drift')
    total = Counter(r['technical_result'] for r in rows)
    require(total == Counter(TEST_FAILURE=275, REVIEW_FAILURE=236, SINGLE_TEST_PASS=16,
                             NO_CANDIDATE_OBSERVATION=2574), 'M7 outcome counts')
    supported = [r for r in rows if r['technical_result'] == 'TEST_FAILURE']
    matches = Counter(r['candidate_test_set'] + '/' + r['review_test_set'] for r in supported)
    require(matches == Counter({'MATCH/MATCH': 159, 'GAP/MATCH': 3, 'GAP/GAP': 113}), 'M7 profile counts')
    return dict(report, technical_results=dict(total), m6_technical_results=report['technical_results'],
                historical_test_sets=dict(matches), reviewed_nodes=51, reviewed_signals=315,
                release_ready=False)


def _missing_parameter(diff, source):
    """Compare the two call shapes with the archived double, without evaluating arguments."""
    fn, = [n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.AsyncFunctionDef)
           and n.name == 'call_tool']
    args = fn.args
    require([a.arg for a in args.args] == ['name', 'values'] and not args.posonlyargs
            and [a.arg for a in args.kwonlyargs] == ['read_timeout_seconds']
            and not args.defaults and args.kw_defaults == [None] and not args.vararg and not args.kwarg,
            'Unexpected double signature')
    shapes = []
    for sign in '-+':
        lines = [s[1:].strip() for s in diff.splitlines()[3:] if s.startswith((' ', sign))]
        start, = [j for j, s in enumerate(lines) if s.startswith('called = await session.call_tool(')]
        stop = lines.index('if called.isError:', start)
        call = ast.parse(' '.join(lines[start:stop])).body[0].value.value
        require(ast.unparse(call.func) == 'session.call_tool', 'Unexpected binding site')
        shapes.append(([ast.unparse(a) for a in call.args],
                       [(k.arg, ast.unparse(k.value)) for k in call.keywords]))
    positional = ['arguments[0]', 'arguments[1]']
    timeout = [('read_timeout_seconds', 'timedelta(seconds=remaining)')]
    require(shapes[0] == (positional, timeout), 'Wrong original binding')
    if shapes[1] == (positional[:1], timeout):
        return 'VALUES_REQUIRED'
    require(shapes[1] == (positional, []), 'No required argument removed')
    return 'TIMEOUT_REQUIRED'


def _entry_effect(signal, detail, scenario, source, diff):
    number = int(signal['id'].rsplit('_', 1)[1])
    line = int(signal['test_line'])
    if line == 194:
        match = re.fullmatch(r'assert (\d) == (\d)\s+\+  where (\d) = len\((.*)\)', detail.strip())
        require(match and match[1] == match[3], 'Page counter')
        got, expected = int(match[1]), int(match[2])
        require(signal['finding'] == f'PAGES_{got}_EXPECTED_{expected}' and
                (got, expected) in ((0, 2), (1, 2), (2, 1), (9, 8)), 'Wrong page delta')
        cursors = {0: '[]', 1: '[None]', 2: "[None, '1']", 9: "[None, '1', '2', '3', '4', '5', ...]"}
        require(match[4] == cursors[got] and source.count('pages.append(params.cursor)') == 1 and
                'assert index < 9 and params.cursor == (str(index) if index else None)' in source,
                'Unverified cursor list')
        if got < expected:
            return 'NO_ACCEPTED_PAGE' if not got else 'ONLY_FIRST_ACCEPTED'
        groups = {
            'resources_ninth': ({105}, 'NINTH_PAGE'), 'tools_ninth': ({188}, 'NINTH_PAGE'),
            'resources_limit': ({118, 119}, 'PAGE_AFTER_LIMIT'), 'tools_limit': ({196, 197}, 'PAGE_AFTER_LIMIT'),
            'resources_mime': ({113}, 'PAGE_AFTER_MIME'),
            'tools_bad_output': (set(range(221, 226)), 'PAGE_AFTER_SCHEMA'),
        }
        ids, effect = groups.get(scenario, ((), ''))
        require(number in ids and got == (9 if effect == 'NINTH_PAGE' else 2), 'Wrong pagination scenario')
        return effect
    if line == 188:
        method = 'tools/call' if scenario == 'call' else 'resources/read'
        require(scenario in ('call', 'read') and detail.splitlines()[0] == f"assert [] == ['{method}']",
                'Wrong accepted action')
        if number in (261, 262):
            require(scenario == 'call' and signal['finding'] == 'DISPATCH_UNPROVEN', 'Wrong binding case')
            return _missing_parameter(diff, source)
        return 'NO_ACCEPTED_ACTION'
    require(line in (196, 198) and "_ProtocolError('MCP call failed or deadline exceeded') ==" in detail,
            'Unexpected masked cause')
    return 'MASKED_INVENTORY' if line == 196 else 'MASKED_RESPONSE'


_M8_EFFECTS = {'NINTH_PAGE', 'PAGE_AFTER_LIMIT', 'PAGE_AFTER_MIME', 'PAGE_AFTER_SCHEMA',
               'VALUES_REQUIRED', 'TIMEOUT_REQUIRED'}


def _entry_reviews(files, rows, table, catalogue):
    signals = table('m4-causal.csv')
    pending = table('m7-pending.csv')
    require(set(pending) == {i for i, r in rows.items() if r['technical_result'] == 'REVIEW_FAILURE'},
            'Pending coverage')
    history = _historical_cases(files, table('m2-observations.csv'), catalogue)
    bundle = _members(files['gh-pilot-13/evidence.zip'])
    records = {t['phase']: t for t in bundle['junit-records.json']}
    effects = {}
    for i, plan in pending.items():
        if plan['lane'] != 'ENTRY':
            continue
        row, signal = rows[i], signals[i]
        _, digest, source, failure = history[i]
        origin, = records[i]['dispatch_origin']
        scenario = origin['scenario']
        line = int(signal['test_line'])
        operation = {'read': 'read_resource', 'call': 'call'}.get(
            scenario, 'discover_resources' if scenario.startswith('resources') else 'discover')
        require(origin['marker'] == i and origin['reached'] is True and origin['hits'] == 1
                and origin['operation'] == operation and row['node'] == origin['node'] == plan['historical_node']
                and row['node'].endswith(f'::test_owner[{scenario}]')
                and plan['clean_reference'].endswith(f'::test_observe_owner[{scenario}]')
                and all(row[k] == signal[k] == plan[k] for k in ('diff_sha256', 'xml_sha256'))
                and digest == row['test_sha256'] and source.splitlines()[line - 1].strip() == signal['test_statement']
                and f'test_owner_async.py", line {line}, in check' in failure.text
                and signal['test_statement'] in failure.text, 'Entry evidence mismatch')
        effects[i] = _entry_effect(signal, failure.text.rsplit('AssertionError: ', 1)[1],
                                   scenario, source, catalogue[i]['diff'])
    require(len(effects) == 132 and len({rows[i]['node'] for i in effects}) == 11, 'Entry coverage')
    return effects


def _native_admissions(files, rows, catalogue, observations, peers, *, extended=False):
    pairs = json.loads(files['certification/m3-pairs.json'])['pairs']
    proofs = {k: _unique(v['proofs']) for k, v in pairs.items()}
    cat = _unique(catalogue['rows'])
    selected = {i for i, r in rows.items() if r['technical_result'] == 'TEST_FAILURE'
                and r['candidate_test_set'] == r['review_test_set'] == 'MATCH'}
    output = {}
    for n in ('06', '09'):
        prefix = f'gh-pilot-{n}/'
        claim = _members(files[prefix + 'claim.zip'])['mcp-focal-claim.json']
        bundle = _members(files[prefix + 'evidence.zip'])
        attempts = _unique(bundle['receipt.json']['attempts'])
        require(list(attempts) == claim['reserved_ids'] == bundle['mcp-focal-ledger.json']['attempted'],
                'Native claim order')
        for index, (i, attempt) in enumerate(attempts.items(), 1):
            if i not in selected:
                continue
            row = rows[i]
            module = cat[i]['module']
            origin, = attempt['dispatch_origin']
            generated = catalogue['generated_sha256'][module]
            require(i not in output and claim['run_id'] == row['run'] and origin['node'] == row['node']
                    and origin['marker'] == i and origin['sha256'] == observations[i]['generated']
                    and attempt['XML_sha256'] == row['xml_sha256'] and attempt['raw_exit'] == 1
                    and attempt['failures'] == 1 and attempt['score'] == 'NONE'
                    and ('observer_invalid' not in attempt if n == '06' else attempt['observer_invalid'] is False)
                    and row['clean_xml'] and row['forced_xml'], 'Native attempt mismatch')
            ast_hash = ''
            if generated != origin['sha256']:
                pair, proof = pairs[module], proofs[module][i]
                require(pair['pilot_sha256'] == origin['sha256'] and pair['catalogue_sha256'] == generated
                        and proof['diff_sha256'] == row['diff_sha256']
                        and proof['function_sha256'] == row['function_sha256'], 'Native reconstruction mismatch')
                ast_hash = proof['mutant_ast_sha256']
            output[i] = dict(id=i, diff_sha256=row['diff_sha256'], run=row['run'], position=str(index),
                             preflight=claim['approved_preflight_sha256'], commit=claim['commit'],
                             node=row['node'], test_sha256=row['test_sha256'], xml_sha256=row['xml_sha256'],
                             clean=row['clean_xml'], forced=row['forced_xml'], generated=origin['sha256'],
                             catalogue=generated, mutant_ast=ast_hash, route='M3_AST' if ast_hash else 'IDENTICAL',
                             review=peers[i]['route'] if i in peers else 'M7_ADMISSION',
                             score='NONE', policy='NOT_ADMITTED', credit='0', execution_authorized='NO')
    require(set(output) == selected and Counter(r['route'] for r in output.values()) ==
            (Counter(M3_AST=149, IDENTICAL=23) if extended else Counter(M3_AST=143, IDENTICAL=16)),
            'Native admission coverage')
    return [output[i] for i in sorted(output)]


def _resolve_m8(files):
    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf-8-sig')))))
    rows = table('m7-register.csv')
    peers = table('m8-independent.csv')
    catalogue = json.loads(files['catalogue/catalogue.json'])
    effects = _entry_reviews(files, rows, table, _unique(catalogue['rows']))
    require(set(peers) == {i for i, r in rows.items() if r['technical_result'] == 'TEST_FAILURE'
                           and r['m6_result'] == 'REVIEW_FAILURE'} and len(peers) == 182, 'Peer coverage')
    for i, peer in peers.items():
        require(peer['credit'] == '0' and peer['route'] in ('CONFIRMED_EFFECT', 'CONFIRMED_SCOPED')
                and all(peer[k] == rows[i][k] for k in (
                    'diff_sha256', 'xml_sha256', 'node', 'test_sha256', 'clean_xml', 'forced_xml',
                    'run', 'verdict', 'execution_authorized', 'm7_evidence')), 'Peer conflict')
    admissions = _native_admissions(files, rows, catalogue, table('m2-observations.csv'), peers)
    for i, row in rows.items():
        effect = effects.get(i, '')
        row.update(m7_result=row['technical_result'], m8_effect=effect, peer=peers.get(i, {}).get('route', ''))
        if effect in _M8_EFFECTS:
            row['technical_result'] = 'TEST_FAILURE'
    return list(rows.values()), admissions


M8_DIGESTS = {
    'm7-pending.csv': 'c34a0ca4afdbd00a691ca83eb56d4391600a4669ab7933c2b0f19e57fb6e9317',
    'm8-independent.csv': '7ae372a564c068aa8e123323ce30de6a01c62e5fa46ee17c2f6f118e6bc8f892',
    'm8-register.csv': 'ed890427374efb508af63f6e911894f46e162a2ea678816d7d1e3e667316bb85',
    'm8-admission.csv': '4b1de3ced1449b05304dd94c03ae833e5c9711b271ab28e9e85b01d16600712d',
}


def _validated_m8(directory, files, report):
    for name, digest in M8_DIGESTS.items():
        path = 'certification/' + name
        with (directory / path).open('rb') as stream:
            data = stream.read(6_000_000)
        require(sha(data) == digest, 'M8 evidence changed: ' + path)
        files[path] = data
    rows, admissions = _resolve_m8(files)
    for name, expected in [('m8-register.csv', rows), ('m8-admission.csv', admissions)]:
        supplied = list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf8'))))
        require(supplied == expected, 'M8 verdict drift')
    total = Counter(r['technical_result'] for r in rows)
    require(total == Counter(TEST_FAILURE=289, REVIEW_FAILURE=222, SINGLE_TEST_PASS=16,
                             NO_CANDIDATE_OBSERVATION=2574), 'M8 outcome counts')
    matches = Counter(r['candidate_test_set'] + '/' + r['review_test_set'] for r in rows
                      if r['technical_result'] == 'TEST_FAILURE')
    require(matches == Counter({'MATCH/MATCH': 159, 'GAP/MATCH': 3, 'GAP/GAP': 127}), 'M8 profiles')
    return dict(report, technical_results=dict(total), m7_technical_results=report['technical_results'],
                historical_test_sets=dict(matches), m8_entries=132, m8_native=len(admissions),
                m8_peers=dict(Counter(r['peer'] for r in rows if r['peer'])), release_ready=False)


def _native_functions(catalogue, admissions):
    import textwrap
    index = {}
    for path in {catalogue[i]['module'] for i in admissions}:
        lines = (ROOT / path).read_text(encoding='utf8').splitlines()
        for node in ast.walk(ast.parse('\n'.join(lines))):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                start = min([node.lineno] + [d.lineno for d in node.decorator_list])
                index[path, sha(ast.dump(node).encode())] = textwrap.dedent(
                    '\n'.join(lines[start - 1:node.end_lineno])).splitlines()
    return index


def _apply_native(entry, index):
    path = entry['module']
    before = index[path, entry['original_function_AST_sha256']]
    diff = entry['diff'].splitlines()
    require(diff[:2] == ['--- ' + path, '+++ ' + path], 'Native diff path')
    match = re.fullmatch(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', diff[2])
    require(match and match[1] == match[3] and all(x.startswith((' ', '+', '-')) for x in diff[3:]),
            'Native hunk')
    start = int(match[1]) - 1
    old = [x[1:] for x in diff[3:] if not x.startswith('+')]
    new = [x[1:] for x in diff[3:] if not x.startswith('-')]
    require(start >= 0 and len(old) == int(match[2] or 1) and len(new) == int(match[4] or 1)
            and old == before[start:start + len(old)] and old != new, 'Native context')
    after = before[:start] + new + before[start + len(old):]
    fn, = ast.parse('\n'.join(after)).body
    return sha(ast.dump(fn).encode())


# Each signature describes a value seen by the archived double, never network traffic.
_TRANSPORT_CHECKS = (
    ((1,), 75, 'PRIVATE_LOOP', 'assert None is <_UnixSelectorEventLoop'),
    ((2,), 76, 'PRIVATE_WAKE', 'isinstance(None,'),
    ((4, 10), 81, 'PHYSICAL_NONE', 'assert (None is <object object'),
    ((5, 6, 7), 79, 'SESSION_BYPASSED', "assert <class 'object'> is <class 'agentic_systems._mcp._SessionTransport'>"),
    ((8, 15, 18), 79, 'SESSION_NONE', "assert <class 'NoneType'> is <class 'agentic_systems._mcp._SessionTransport'>"),
    ((11,), 82, 'SESSION_TIMEOUT_NONE', 'assert None == 2.75'),
    ((16, 22, 33), 77, 'GUARD_NONE', "assert (<class 'NoneType'> is <class 'agentic_systems._mcp._GuardTransport'>"),
    ((21,), 77, 'PRIVATE_GUARD', "None = MCPClient(profile='2025-11-25', state='OPEN')._guard"),
    ((23,), 82, 'HTTP_TIMEOUT_NONE', 'assert 2.75 == None'),
    ((24,), 83, 'TRUST_NONE', 'assert (None is False)'),
    ((25,), 83, 'REDIRECT_NONE', 'assert (False is False and None is False)'),
    ((26,), 84, 'HEADERS_NONE', "AttributeError: 'NoneType' object has no attribute 'items'"),
    ((39,), 83, 'TRUST_TRUE', 'assert (True is False)'),
    ((40,), 83, 'REDIRECT_TRUE', 'assert (False is False and True is False)'),
    ((41,), 84, 'HEADER_KEY', "'xxaccept-encodingxx': 'identity'"),
    ((44,), 84, 'HEADER_VALUE', "'accept-encoding': 'xxidentityxx'"),
    ((46,), 92, 'URL_NONE', "assert (None == 'http://127.0.0.1:4242/mcp')"),
    ((47,), 92, 'HTTP_CLIENT_NONE', 'and None is <object object'),
    ((50,), 162, 'READ_NONE', 'assert (None is <object object'),
    ((51,), 162, 'WRITE_NONE', 'and None is <object object'),
    ((52,), 163, 'READ_TIMEOUT_NONE', 'assert (None == datetime.timedelta(seconds=2, microseconds=750000))'),
    ((53,), 163, 'DRAFT_NONE', 'and None is True)'),
    ((59, 60, 61), 163, 'DRAFT_FALSE', 'and False is True)'),
)


def _transport_effect(n, line, text, signature):
    if line == 178:
        arg = signature['argument']
        required = signature['default'] == 'REQUIRED'
        require(required == (n in (48, 54, 55)), 'Required signature mismatch')
        expected = 'write' if n == 54 else arg
        mode = 'positional' if required else 'keyword-only'
        double = 'network' if n <= 31 else 'channels' if n <= 49 else 'session'
        require(text.rstrip().endswith(f".{double}() missing 1 required {mode} argument: '{expected}'"),
                'Wrong missing argument')
        if required:
            return 'REQUIRED_' + arg.upper()
        if n == 30:
            require(signature['default'] == 'False', 'Redirect default changed')
            return 'SAME_REDIRECT_DEFAULT'
        return 'OPTIONAL_' + arg.upper()
    for ids, location, effect, token in _TRANSPORT_CHECKS:
        if n in ids:
            detail = text.rsplit('AssertionError: ', 1)[-1]
            require(line == location and token in detail, 'Transport witness mismatch')
            return effect
    raise ValueError('Unknown transport effect')


def _resolve_m9(files):
    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf-8-sig')))))
    rows = table('m8-register.csv')
    peers = table('m9-independent.csv')
    native = table('m8-admission.csv')
    pending = table('m8-pending.csv')
    signatures = json.loads(files['certification/m2-signatures.json'])
    previous = table('m3-attribution.csv')
    signals = table('m4-causal.csv')
    cat = _unique(json.loads(files['catalogue/catalogue.json'])['rows'])
    history = _historical_cases(files, table('m2-observations.csv'), cat)
    require(set(peers) == {i for i, r in rows.items() if r['m7_result'] != r['technical_result']}
            and len(peers) == 14, 'M9 peer coverage')
    for i, peer in peers.items():
        route = 'CONFIRMED_SCOPED' if rows[i]['m8_effect'].endswith('_REQUIRED') else 'CONFIRMED_EFFECT'
        require(peer['route'] == route and peer['witness'] in history[i][3].text and
                all(peer[k] == rows[i][k] for k in ('diff_sha256', 'xml_sha256', 'node', 'test_sha256',
                    'clean_xml', 'forced_xml', 'run', 'verdict', 'credit', 'execution_authorized', 'm8_effect')),
                'M9 peer conflict')
    transport = {i for i, plan in pending.items() if plan['lane'] == 'TRANSPORT'}
    index = _native_functions(cat, set(native) | transport)
    for i, item in native.items():
        digest = _apply_native(cat[i], index)
        require(digest != cat[i]['original_function_AST_sha256'] and
                ((item['route'] == 'M3_AST' and digest == item['mutant_ast']) or
                 (item['route'] == 'IDENTICAL' and item['generated'] == item['catalogue']
                  and not item['mutant_ast'])), 'M9 AST conflict')
        item.update(rebuilt_ast=digest, proof='M3_CORROBORATED' if item['mutant_ast'] else 'MODULE_AND_DELTA')
    records = {t['phase']: t for t in _members(files['gh-pilot-13/evidence.zip'])['junit-records.json']}
    effects = {}
    for i, plan in pending.items():
        if plan['lane'] != 'TRANSPORT':
            continue
        r, signal = rows[i], signals[i]
        origin, = records[i]['dispatch_origin']
        _, digest, source, failure = history[i]
        line, num = int(signal['test_line']), int(i.rsplit('_', 1)[1])
        require(origin['scenario'] == 'transport' and origin['hits'] == 1 and origin['reached'] is True
                and origin['marker'] == i and origin['node'] == r['node'] == plan['historical_node']
                and signal['trace'] == 'FINAL_FRAME' and 'in ' + i.rsplit('.', 1)[1] + '\n' in failure.text
                and digest == r['test_sha256'] and source.splitlines()[line-1].strip() == signal['test_statement']
                and f'test_owner_async.py", line {line}, in {signal["test_function"]}' in failure.text
                and signal['test_statement'] in failure.text and r['technical_result'] == 'REVIEW_FAILURE'
                and all(r[k] == signal[k] == plan[k] for k in ('xml_sha256', 'diff_sha256')), 'Transport mismatch')
        sig = signatures.get(str(num))
        if line == 178:
            prior = previous[i]
            require(prior['removed'] == sig['argument'] and prior['real_sha256'] == sig['sha256']
                    and prior['real_default'] == sig['default'] and prior['route'] == plan['reason']
                    and prior['xml_sha256'] == r['xml_sha256'] and prior['diff_sha256'] == r['diff_sha256'],
                    'Signature mismatch')
        effects[i] = _transport_effect(num, line, failure.text, sig)
    require(len(effects) == 43, 'Transport coverage')
    accepted = {e for _, _, e, _ in _TRANSPORT_CHECKS if not e.startswith('PRIVATE_')}
    accepted.update({'REQUIRED_URL', 'REQUIRED_READ', 'REQUIRED_WRITE'})
    for i, row in rows.items():
        effect = effects.get(i, '')
        row.update(m8_result=row['technical_result'], m9_effect=effect,
                   transport_ast=_apply_native(cat[i], index) if i in transport else '',
                   m9_peer=peers.get(i, {}).get('route', ''))
        if effect in accepted:
            row['technical_result'] = 'TEST_FAILURE'
    return list(rows.values()), list(native.values())


M9_DIGESTS = {
    'm8-pending.csv': '8103b1c2092d26fcd59a17aca4953aa2a4aa9b5cc7b572b111871d11e6871784',
    'm2-signatures.json': 'd75705899bb45a858f7578aaeaa4ee54742e0575b6dc512110b836585d38694c',
    'm3-attribution.csv': '0b93437f099a805cddbf3a34d96ce9a6120a7e08fea561f15a4f0215fb431153',
    'm9-independent.csv': '96260d6c87040449d8fd74da99780da6d11af3aafe8b4676756e299fffcfd6e5',
    'm9-register.csv': '03c5032f7a21112057e394f2700e5fb9c46b0ab1cef41ac5efd38df51360f30b',
    'm9-admission.csv': '8aee83e735a2b00b061abe5eaa6e9d43cc808b50764c4822c7b59fa2739d530d',
}


def _validated_m9(directory, files, report):
    for name, digest in M9_DIGESTS.items():
        path = 'certification/' + name
        with (directory / path).open('rb') as stream:
            data = stream.read(6_000_000)
        require(sha(data) == digest, 'M9 evidence changed: ' + path)
        files[path] = data
    rows, admissions = _resolve_m9(files)
    for name, expected in [('m9-register.csv', rows), ('m9-admission.csv', admissions)]:
        supplied = list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf8'))))
        require(supplied == expected, 'M9 verdict drift')
    total = Counter(r['technical_result'] for r in rows)
    require(total == Counter(TEST_FAILURE=321, REVIEW_FAILURE=190, SINGLE_TEST_PASS=16,
                             NO_CANDIDATE_OBSERVATION=2574), 'M9 outcome counts')
    matches = Counter(r['candidate_test_set'] + '/' + r['review_test_set'] for r in rows
                      if r['technical_result'] == 'TEST_FAILURE')
    require(matches == Counter({'MATCH/MATCH': 159, 'GAP/MATCH': 3, 'GAP/GAP': 159}), 'M9 profiles')
    require(len({r['rebuilt_ast'] for r in admissions}) == 159, 'Native AST coverage')
    return dict(report, technical_results=dict(total), m8_technical_results=report['technical_results'],
                historical_test_sets=dict(matches), m9_transport=43, m9_native=len(admissions),
                m9_peers=dict(Counter(r['m9_peer'] for r in rows if r['m9_peer'])), release_ready=False)


def _client_effect(signal, detail, scenario):
    n = int(signal['id'].rsplit('_', 1)[1])
    line = int(signal['test_line'])
    added, = json.loads(signal['added'])
    if line in (175, 201):
        groups = {
            'bad_protocol': (66, 'MCP protocol or capability mismatch', 'MASKED_INITIALIZATION'),
            'closing': (85, 'MCP client is closing', 'CLOSING_MESSAGE'),
            'call_error': (322, 'MCP call failed or deadline exceeded', 'CALL_ERROR_MESSAGE'),
        }
        base, old, route = groups[scenario]
        require(base <= n < base + 4 and (line == 175) == (base == 66), 'Message scenario mismatch')
        value = [None, 'XX' + old + 'XX', old.lower(), old.upper()][n-base]
        require('_ProtocolError(' + json.dumps(value).replace('null', 'None') + ')' in added
                and '  - ' + old in detail.splitlines() and '  + ' + str(value) in detail.splitlines(),
                'Message delta mismatch')
        return route
    if line == 179:
        value = {70: 'None', 71: 'False'}[n]
        require(added == f'ready.set_result({value})' and f'assert (True and {value} is True)' in detail,
                'Readiness witness')
        return 'IGNORED_READY_VALUE'
    if line == 180:
        if n in (72, 73, 74, 75, 79):
            require(detail.startswith("assert (not [('call', ('quote', {'q': 6},")
                    and detail.rstrip().endswith('state=pending>, 100.5), None])'), 'Queue entry witness')
            return 'UNCONSUMED_REQUEST'
        if n in (83, 290, 320):
            require(added == 'if future.done():' and detail.startswith('assert (not [] and False)')
                    and 'state=pending>.done' in detail, 'Pending future witness')
            return 'UNRESOLVED_FUTURE'
        require(n in (76, 89, 134, 238) and detail.strip() == 'assert (not [None])', 'Sentinel witness')
        return 'SENTINEL_ONLY'
    if line == 184:
        require(n == 330 and added == 'guard.resource_allowed = ""' and "assert '' is None" in detail,
                'Resource cleanup witness')
        return 'EMPTY_RESOURCE'
    require(line == 183 and n in (326, 327, 328, 329), 'Unexpected client assertion')
    field = 'resource_list_allowed' if n >= 328 else 'list_allowed'
    value = 'True' if n % 2 else 'None'
    prefix = 'False is False and ' if n >= 328 else ''
    require(added == f'guard.{field} = {value}' and detail.startswith(f'assert ({prefix}{value} is False)')
            and '.' + field in detail, 'List cleanup witness')
    return 'LIST_FLAG_STILL_TRUE' if value == 'True' else 'FALSEY_LIST_FLAG'


def _client_reviews(files, rows, pending, signals, history, cat):
    records = {t['phase']: t for t in _members(files['gh-pilot-13/evidence.zip'])['junit-records.json']}
    clients = {i for i, p in pending.items() if p['lane'] == 'CLIENT'}
    index = _native_functions(cat, clients)
    sdk = (ROOT / MODULE).read_text(encoding='utf8')
    require(all(s in sdk for s in ('result, receipt = future.result(timeout=timeout + 0.5)',
            'if isinstance(result, Exception):\n            raise result',
            'raise _ProtocolError("MCP initialization failed") from None',
            'if method == "tools/list" and not self.list_allowed:',
            'if method == "resources/list" and not self.resource_list_allowed:')), 'Client boundary drift')
    effects = {}
    for i in clients:
        row, signal, plan = rows[i], signals[i], pending[i]
        _, digest, source, failure = history[i]
        origin, = records[i]['dispatch_origin']
        scenario = origin['scenario']
        line = int(signal['test_line'])
        require(origin['marker'] == i and origin['hits'] == 1 and origin['reached'] is True
                and row['node'] == origin['node'] == plan['historical_node']
                and row['node'].endswith(f'::test_owner[{scenario}]')
                and all(row[k] == signal[k] == plan[k] for k in ('diff_sha256', 'xml_sha256'))
                and digest == row['test_sha256'] and source.splitlines()[line-1].strip() == signal['test_statement']
                and f'test_owner_async.py", line {line}, in check' in failure.text
                and signal['test_statement'] in failure.text and 'pending = [entry, None]' in source,
                'Client observation mismatch')
        effect = _client_effect(signal, failure.text.rsplit('AssertionError: ', 1)[1], scenario)
        effects[i] = effect, _apply_native(cat[i], index)
    require(len(effects) == 31, 'Client coverage')
    return effects


def _admission_m10(files, native, signals, *, extended=False):
    attempts = {}
    for n in ('06', '09'):
        prefix = 'gh-pilot-' + n + '/'
        receipt = _members(files[prefix + 'evidence.zip'])['receipt.json']
        bindings = receipt['bindings']
        pre = json.loads(files[f'gh-preflight-{n}/receipt.json'])
        evidence = json.loads(files['certification/m10-bindings.json'])[n]
        changed = sorted(k for k in evidence['pre_parent'] if evidence['pre_parent'][k] != evidence['pilot_parent'][k])
        require(changed == evidence['changed'] == ['scripts/mcp_focal_approval.py', 'scripts/mcp_focal_parent.py']
                and evidence['pre'] == pre['commit'] and evidence['pilot'] == receipt['commit']
                and evidence['pre_sha'] == pre['bindings']['binding_sha256']
                and bindings == dict(pre['bindings'], binding_sha256=evidence['pilot_sha'])
                and receipt['status'].endswith('_RAW_RESULTS_NEED_REVIEW_NOT_RELEASE'), 'Native pilot status')
        for attempt in receipt['attempts']:
            i = attempt['id']
            if i not in native:
                continue
            item = native[i]
            origin, = attempt['dispatch_origin']
            hits = origin.get('hits')
            require(i not in attempts and item['score'] == attempt['score'] == 'NONE'
                    and item['policy'] == 'NOT_ADMITTED' and item['credit'] == '0'
                    and item['xml_sha256'] == attempt['XML_sha256'] and item['commit'] == receipt['commit']
                    and item['node'] == origin['node'] and origin['marker'] == i
                    and item['generated'] == origin['sha256'], 'Unsupported native admission')
            if n == '06':
                require(hits is None and 'attribution' not in attempt, 'Legacy attribution drift')
                scope = 'COUNT_NOT_RECORDED'
            else:
                require(type(hits) is int and hits > 0 and attempt['attribution'] == 'REVIEW',
                        'Invalid native dispatch count')
                scope = 'ONE_DISPATCH' if hits == 1 else 'MULTIPLE_DISPATCHES'
            signal = signals[i]
            attempts[i] = dict(**item, dispatch=scope, hits='' if hits is None else str(hits),
                               frame=signal['trace'], changed_line=signal['exact_changed_line'],
                               raw_status=receipt['status'], attribution=attempt.get('attribution', 'NOT_RECORDED'),
                               worker=bindings['helper_files']['scripts/mcp_focal_worker.py'],
                               lock=bindings['lock_sha256'], image=bindings['OCI'],
                               decision='DIAGNOSTIC_ONLY', verdict='UNRESOLVED')
    require(set(attempts) == set(native) and len(native) == (172 if extended else 159), 'Native review coverage')
    return [attempts[i] for i in sorted(attempts)]


def _reuse_m10(files, rows, table):
    prior = table('m1-register.csv')
    doctor = table('m1-doctor.csv')
    associations = json.loads(files['certification/m1-associations.json'])
    nodes = {r['node']: r for r in csv.DictReader(io.StringIO(files['certification/m1-nodes.csv'].decode()))}
    clean = {node for node, r in nodes.items() if r['passes'] == '10' and r['ci_file'] == r['review_file']
             and r['ci_ast'] == r['review_ast'] and r['ci_file'] and r['ci_ast']}
    output = []
    for i, row in rows.items():
        if row['technical_result'] != 'NO_CANDIDATE_OBSERVATION':
            continue
        original = prior[i]
        require(not row['run'] and all(original[k] == row[k] for k in ('diff_sha256', 'function_sha256')),
                'Historical identity drift')
        pool = original['pool']
        linked = associations['pools'][pool] if pool else []
        stable = sorted(n for n in linked if n in clean and nodes[n]['state'] == 'SAME_FILE_CLEAN_CI')
        hints = sorted(set(associations['ci_hints'].get(i, [])) & clean)
        past = sorted(set(json.loads(doctor[i]['stable_nodes'])) & clean) if i in doctor else []
        require(len(linked) == int(original['d2_count']) and len(stable) == int(original['same_file_clean']),
                'Association counts changed')
        if row['cohort'] == 'DOMAIN':
            route = row['bucket']
        elif row['cohort'] == 'PRIMARY':
            route = 'RECOVER_RECEIPT'
        else:
            require(row['cohort'] == 'SURVIVOR', 'Unexpected historical class')
            route = ('DOCTOR_HISTORY' if past else 'CURATED_HINT' if hints else
                     'FUNCTION_LINK' if stable else 'NEEDS_CONTEXT')
        output.append(dict(id=i, diff_sha256=row['diff_sha256'], function_sha256=row['function_sha256'],
                           cohort=row['cohort'], route=route, historical_id=original['d1_id'],
                           pool=pool, linked=str(len(linked)), stable=str(len(stable)), hints=str(len(hints)),
                           doctor=str(len(past)), reference=next(iter(past or hints or stable), ''),
                           credit='0', execution_authorized='NO', verdict='UNRESOLVED'))
    require(len(output) == 2574, 'Historical coverage')
    return output


def _resolve_m10(files):
    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf-8-sig')))))
    rows = table('m9-register.csv')
    pending = table('m9-pending.csv')
    peers = table('m10-independent.csv')
    signals = table('m4-causal.csv')
    cat = _unique(json.loads(files['catalogue/catalogue.json'])['rows'])
    history = _historical_cases(files, table('m2-observations.csv'), cat)
    require(set(pending) == {i for i, r in rows.items() if r['technical_result'] == 'REVIEW_FAILURE'}
            and set(peers) == {i for i, r in rows.items() if r['technical_result'] != r['m8_result']}
            and len(peers) == 32, 'M10 review coverage')
    for i, peer in peers.items():
        require(peer['route'] in ('CONFIRMED_EFFECT', 'CONFIRMED_SCOPED')
                and peer['witness'] and peer['witness'] in history[i][3].text
                and all(peer[k] == rows[i][k] for k in ('diff_sha256', 'xml_sha256', 'node', 'test_sha256',
                    'clean_xml', 'forced_xml', 'run', 'verdict', 'credit', 'execution_authorized', 'm9_effect')),
                'M10 peer conflict')
    effects = _client_reviews(files, rows, pending, signals, history, cat)
    native = _admission_m10(files, table('m9-admission.csv'), signals)
    reuse = _reuse_m10(files, rows, table)
    for i, row in rows.items():
        effect, digest = effects.get(i, ('', ''))
        row.update(m9_result=row['technical_result'], m10_effect=effect, client_ast=digest,
                   m10_peer=peers.get(i, {}).get('route', ''))
        if effect in ('CALL_ERROR_MESSAGE', 'CLOSING_MESSAGE', 'UNCONSUMED_REQUEST',
                      'UNRESOLVED_FUTURE', 'LIST_FLAG_STILL_TRUE'):
            row['technical_result'] = 'TEST_FAILURE'
    return list(rows.values()), native, reuse


M10_DIGESTS = {
    'm9-pending.csv': 'b034fe8ae71ea6b7ce94b1fd91c4df20c432ac5bb585c848949684084265406f',
    'm1-register.csv': '5559f550cb2669888d439bd8a615a473c5fe7c1fd95acd066e8de7272f367fad',
    'm1-nodes.csv': 'c677e91b1563f8741e617be54c468dfd1ff4fedb2d77755cda25a359b314a992',
    'm1-associations.json': '80367912b919718ed0fe2311c900a1ff0a064f39d87b2b73125a8e771e11489f',
    'm1-doctor.csv': 'c3d575180fb3e41c1dc52a6b7d75f08bf24153c226b87f5fb478864ad9210c5d',
    'm10-bindings.json': '4f50d22fa4aed27e88babc93b3673738d87463af997de8f2557efd8b811fd81c',
    'm10-independent.csv': '69647fe63fbd8d30ad3ff6b58f8d12aa61e5e068440ea15d51d4cd54aebd2a4a',
    'm10-register.csv': 'f574165ab8fc9437fdabcb3c488e88b3e7c3d8b94faeb1dbcc085988c1e14472',
    'm10-admission.csv': '34e564fabd3797cf45e66f20840775409d612329f4d2e60a3ee408568c91e259',
    'm10-reuse.csv': 'e4c69b511deaed15cea65fc60b0eae84f68058115ea6f7694cd46099885125e5',
}


def _validated_m10(directory, files, report):
    for name, digest in M10_DIGESTS.items():
        path = 'certification/' + name
        with (directory / path).open('rb') as stream:
            data = stream.read(6_000_000)
        require(sha(data) == digest, 'M10 evidence changed: ' + path)
        files[path] = data
    rows, admissions, reuse = _resolve_m10(files)
    for name, expected in [('m10-register.csv', rows), ('m10-admission.csv', admissions),
                           ('m10-reuse.csv', reuse)]:
        supplied = list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf8'))))
        require(supplied == expected, 'M10 verdict drift')
    total = Counter(r['technical_result'] for r in rows)
    require(total == Counter(TEST_FAILURE=339, REVIEW_FAILURE=172, SINGLE_TEST_PASS=16,
                             NO_CANDIDATE_OBSERVATION=2574), 'M10 outcome counts')
    matches = Counter(r['candidate_test_set'] + '/' + r['review_test_set'] for r in rows
                      if r['technical_result'] == 'TEST_FAILURE')
    require(matches == Counter({'MATCH/MATCH': 159, 'GAP/MATCH': 3, 'GAP/GAP': 177}), 'M10 profiles')
    require(len({r['rebuilt_ast'] for r in admissions}) == 159, 'Native AST coverage')
    return dict(report, technical_results=dict(total), m9_technical_results=report['technical_results'],
                historical_test_sets=dict(matches), m10_client=31, m10_native=len(admissions),
                m10_peers=dict(Counter(r['m10_peer'] for r in rows if r['m10_peer'])), release_ready=False)


def _native_effect_m11(signal, text, source):
    n = int(signal['id'].rsplit('_', 1)[1])
    line = int(signal['test_line'])
    detail = text.rsplit('AssertionError: ', 1)[-1]
    old, = json.loads(signal['removed'])
    new, = json.loads(signal['added'])
    if line == 159:
        key = {21: 'ok', 22: 'ok', 23: 'context', 24: 'context', 33: 'lineage', 34: 'lineage'}[n]
        changed = 'XX' + key + 'XX' if n % 2 else key.upper()
        require(old.count(f'"{key}":') == 1 and new == old.replace(f'"{key}":', f'"{changed}":')
                and 'set(entry) == {"execution_id", "revision", "ok", "context", "lineage"}' in source
                and 'assert len(entries) == 2' in source and 'for entry in entries' in source
                and detail.startswith('assert False\n +  where False = all(<generator object '),
                'Memory key mismatch')
        return 'MEMORY_KEY_' + key.upper()
    if line == 201:
        require(n in (13, 14) and 'key != "context"' in old and 'key != "context"' not in new
                and 'assert (\n        report.ok\n        and report.data' in source
                and detail.startswith('assert (False)\n +  where False = RunResult(')
                and "got an unexpected keyword argument 'context'" in detail and detail.rstrip().endswith('.ok'),
                'Graph failure not isolated')
        return 'UNEXPECTED_CONTEXT'
    if line == 181:
        require(n in (15, 16, 20, 21), 'Unexpected parser case')
        expected, actual = ('tomli', 'tomllib') if n == 16 else ('tomllib', 'tomli')
        version = 'version0-tomli' if n == 16 else 'version1-tomllib'
        require(signal['node'].endswith('[' + version + ']') and 'sys.version_info' in new
                and f'At index 0 diff: {actual!r} != {expected!r}' in detail
                and '((3, 10, 0, "final", 0), "tomli")' in source
                and '((3, 11, 0, "final", 0), "tomllib")' in source, 'Parser witness mismatch')
        return 'PARSER_SELECTION'
    require(signal['trace'] == 'FINAL_FRAME' and 'in ' + signal['id'].rsplit('.', 1)[1] + '\n' in text,
            'Missing Doctor frame')
    if line == 44:
        name = {22: 'XXtomliXX', 23: 'TOMLI'}[n]
        require('"' + name + '"' in new and detail.startswith(f'assert {name!r} in {{')
                and signal['node'].endswith('[version0-tomli]'), 'Unexpected parser name')
        return 'PARSER_NAME'
    require(line == 378 and n == 26 and 'encoding=None' in new and 'encoding=encoding or "ascii"' in source
            and "UnicodeDecodeError: 'ascii' codec can't decode byte 0xe6 in position 8" in text,
            'Wrong simulated encoding')
    return 'ASCII_FALLBACK'


def _session_effect_m11(signal, text):
    n = int(signal['id'].rsplit('_', 1)[1])
    line = int(signal['test_line'])
    if line == 27:
        error = {4: 'TypeError: not all arguments converted during string formatting',
                 13: "ValueError: unsupported format character 'S' (0x53) at index 6"}[n]
        require('logging.getLogger("client").warning(' in text and 'msg = msg % self.args' in text
                and text.rstrip().endswith(error), 'Logger formatting mismatch')
        return 'LOG_FORMAT_EXCEPTION'
    if line == 31:
        template = 'Tool %s not listed by server, cannot validate any structured content'
        normal = template.replace('%s', 'quote')
        logger = {8: 'root', 9: 'XXclientXX', 10: 'CLIENT'}.get(n, 'client')
        message = {5: template.replace('%s', 'None'), 6: 'quote', 7: template,
                   11: 'XX' + normal + 'XX', 12: normal.lower()}.get(n, normal)
        actual = (logger, 'WARNING', message)
        expected = ('client', 'WARNING', normal)
        require(actual != expected and f'At index 0 diff: {actual!r} != {expected!r}' in text,
                'Wrong warning record')
        return 'LOGGER_NAME' if logger != 'client' else 'WARNING_MESSAGE'
    field = {31: '_read_stream', 32: '_write_stream', 33: '_session_read_timeout_seconds',
             36: '_session_read_timeout_seconds'}[n]
    args = {31: 'None, write, read_timeout_seconds=read_timeout_seconds',
            32: 'read, None, read_timeout_seconds=read_timeout_seconds',
            33: 'read, write, read_timeout_seconds=None', 36: 'read, write, '}
    require(json.loads(signal['added']) == [f'return ProfileSession({args[n]})']
            and line == (29 if n in (31, 32) else 30) and
            any('None = <agentic_systems._mcp.' + signal['id'].rsplit('.', 1)[1] + '.' in s
                and s.endswith('>.' + field) for s in text.splitlines()), 'Wrong session field')
    if line == 30:
        require('assert None == datetime.timedelta(seconds=2, microseconds=750000)' in text, 'Timeout mismatch')
    return 'SESSION' + field.removeprefix('_session').upper()


def _reconstruct_m11(files, rows, cat, table):
    from pathlib import PureWindowsPath
    prior = table('m1-register.csv')
    reuse = table('m10-reuse.csv')
    pairs = json.loads(files['certification/m3-pairs.json'])['pairs']
    proofs = _unique([p for group in pairs.values() for p in group['proofs']])
    require(rows.keys() == cat.keys() == prior.keys() and len(proofs) == 174, 'Reconstruction coverage')
    index = _native_functions(cat, rows)
    output = []
    for i, row in rows.items():
        entry, old = cat[i], prior[i]
        path = entry['module']
        windows = entry['diff'].replace(path, str(PureWindowsPath(path)), 2)
        require(sha(windows.encode()) == entry['windows_diff_sha256']
                and sha(entry['diff'].encode()) == row['diff_sha256'] == old['diff_sha256']
                and row['function_sha256'] == entry['original_function_AST_sha256'] == old['function_sha256'],
                'Diff identity mismatch')
        if old['d1_relation'] == 'EXACT_DELTA_FUNCTION':
            require(old['d1_id'] == i and old['d1_diff_sha256'] == entry['windows_diff_sha256'],
                    'Historical delta mismatch')
        digest = _apply_native(entry, index)
        require(digest != row['function_sha256'] and all(not h or h == digest for h in (
                row['client_ast'], row['transport_ast'], proofs.get(i, {}).get('mutant_ast_sha256'))),
                'Conflicting AST')
        output.append(dict(id=i, module=path, function_sha256=row['function_sha256'],
                           diff_sha256=row['diff_sha256'], windows_diff_sha256=entry['windows_diff_sha256'],
                           mutant_ast=digest, historical_id=old['d1_id'], historical_diff=old['d1_diff_sha256'],
                           relation=old['d1_relation'], m3='MATCH' if i in proofs else '',
                           route=reuse[i]['route'] if i in reuse else 'DIRECT_OBSERVATION',
                           credit='0', execution_authorized='NO'))
    require(len({r['mutant_ast'] for r in output}) == 3101, 'AST identity collision')
    return output


def _resolve_m11(files):
    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf-8-sig')))))
    rows = table('m10-register.csv')
    peers = table('m11-independent.csv')
    pending = table('m10-pending.csv')
    signals = table('m4-causal.csv')
    observations = table('m2-observations.csv')
    catalogue = json.loads(files['catalogue/catalogue.json'])
    cat = _unique(catalogue['rows'])
    history = _historical_cases(files, observations, cat)
    require(set(pending) == {i for i, r in rows.items() if r['technical_result'] == 'REVIEW_FAILURE'}
            and set(peers) == {i for i, r in rows.items() if r['technical_result'] != r['m9_result']}
            and len(peers) == 18, 'M11 review coverage')
    for i, peer in peers.items():
        expected = 'CONFIRMED_SCOPED' if rows[i]['m10_effect'].endswith('_MESSAGE') else 'CONFIRMED_EFFECT'
        require(peer['route'] == expected and peer['witness'] and peer['witness'] in history[i][3].text
                and all(peer[k] == rows[i][k] for k in ('diff_sha256', 'xml_sha256', 'node', 'test_sha256',
                    'clean_xml', 'forced_xml', 'run', 'verdict', 'credit', 'execution_authorized',
                    'm10_effect', 'client_ast')), 'M11 peer conflict')
    lookup = _reconstruct_m11(files, rows, cat, table)
    effects = {}
    for i, plan in pending.items():
        lane = plan['lane']
        if lane not in ('NATIVE', 'SESSION'):
            continue
        row, signal = rows[i], signals[i]
        _, digest, source, failure = history[i]
        line = int(signal['test_line'])
        path = row['node'].split('::')[0]
        require(row['node'] == plan['historical_node'] == signal['node']
                and all(row[k] == signal[k] == plan[k] for k in ('diff_sha256', 'xml_sha256'))
                and digest == row['test_sha256'] and source.splitlines()[line-1].strip() == signal['test_statement']
                and f'/{path}", line {line}, in {signal["test_function"]}' in failure.text
                and signal['test_statement'] in failure.text and plan['reason'] == row['m7_evidence'],
                'M11 observation mismatch')
        effects[i] = (_native_effect_m11(signal, failure.text, source) if lane == 'NATIVE'
                      else _session_effect_m11(signal, failure.text))
    require(Counter(pending[i]['lane'] for i in effects) == Counter(NATIVE=15, SESSION=14), 'M11 lanes')
    for i, row in rows.items():
        row.update(m10_result=row['technical_result'], m11_effect=effects.get(i, ''),
                   m11_peer=peers.get(i, {}).get('route', ''))
        if i in effects:
            row['technical_result'] = 'TEST_FAILURE'
    previous = table('m10-admission.csv')
    candidates = _unique(_native_admissions(files, rows, catalogue, observations, table('m8-independent.csv'),
                                           extended=True))
    hashes = {x['id']: x['mutant_ast'] for x in lookup}
    for i, item in candidates.items():
        require(not item['mutant_ast'] or item['mutant_ast'] == hashes[i], 'M11 native reconstruction')
        item.update(rebuilt_ast=hashes[i], proof='M3_CORROBORATED' if item['mutant_ast'] else 'MODULE_AND_DELTA')
        if i not in previous:
            require(i in effects and pending[i]['lane'] == 'NATIVE', 'Unexpected new native case')
            item['review'] = 'M11_PENDING_PEER'
    native = _admission_m10(files, candidates, signals, extended=True)
    require([x for x in native if x['id'] in previous] == list(previous.values()), 'Prior native decision drift')
    return list(rows.values()), native, lookup


M11_DIGESTS = {
    'm10-pending.csv': '02e9ff641952ab56b8ab878cbd05972c962169f4d4f759290879f59f87bbacdd',
    'm11-independent.csv': '20dd57d8c21db046211975144f096c64ee017c07e9d5c8fb7b2a2348bfa66a90',
    'm11-register.csv': '922daca9e00d2c2984098f8244cb3e6831076ccf6586093305e17fab7421db1b',
    'm11-admission.csv': '05e1506a055c4f126c06084f4f39fc54d52efdf2798933cdb98f8f703fdeb4fb',
    'm11-index.csv': '00d6501dcddac7e8094780530181cb855460b58574cec88c4f06ead758352df2',
}


def _validated_m11(directory, files, report):
    for name, digest in M11_DIGESTS.items():
        path = 'certification/' + name
        with (directory / path).open('rb') as stream:
            data = stream.read(6_000_000)
        require(sha(data) == digest, 'M11 evidence changed: ' + path)
        files[path] = data
    rows, admissions, reuse = _resolve_m11(files)
    for name, expected in [('m11-register.csv', rows), ('m11-admission.csv', admissions),
                           ('m11-index.csv', reuse)]:
        supplied = list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf8'))))
        require(supplied == expected, 'M11 verdict drift')
    total = Counter(r['technical_result'] for r in rows)
    require(total == Counter(TEST_FAILURE=368, REVIEW_FAILURE=143, SINGLE_TEST_PASS=16,
                             NO_CANDIDATE_OBSERVATION=2574), 'M11 outcome counts')
    matches = Counter(r['candidate_test_set'] + '/' + r['review_test_set'] for r in rows
                      if r['technical_result'] == 'TEST_FAILURE')
    require(matches == Counter({'MATCH/MATCH': 172, 'GAP/MATCH': 3, 'GAP/GAP': 193}), 'M11 profiles')
    require(len({r['rebuilt_ast'] for r in admissions}) == 172, 'Native AST coverage')
    return dict(report, technical_results=dict(total), m10_technical_results=report['technical_results'],
                historical_test_sets=dict(matches), m11_cases=29, m11_native=len(admissions),
                m11_peers=dict(Counter(r['m11_peer'] for r in rows if r['m11_peer'])), release_ready=False)


_UNRESOLVED_M12 = {95: 'CHECK_DEADLINE', 102: 'CHECK_CURSOR', 185: 'CHECK_CURSOR',
                   126: 'CHECK_SERIALIZER', 204: 'CHECK_SERIALIZER', 152: 'CHECK_URL', 177: 'CHECK_CODEC'}


def _entry_witness_m12(kind, scenario, detail):
    """Constrain the observable only. No hidden exception is inferred from JUnit."""
    first = detail.splitlines()[0]
    if kind == 'NO_ACCEPTED_ACTION':
        expected = {'read': 'resources/read', 'call': 'tools/call'}
        require(scenario in expected and first == f"assert [] == ['{expected[scenario]}']", 'Action mismatch')
        return first
    if kind in ('NO_ACCEPTED_PAGE', 'ONLY_FIRST_ACCEPTED'):
        size = int(kind == 'ONLY_FIRST_ACCEPTED')
        pages = '[None]' if size else '[]'
        require(scenario in ('tools', 'tools_no_output', 'resources') and first == f'assert {size} == 2'
                and detail.rstrip().endswith(f'where {size} = len({pages})'), 'Page count mismatch')
        return detail.strip()
    generic = "_ProtocolError('MCP call failed or deadline exceeded')"
    if kind == 'MASKED_RESPONSE':
        require(scenario in ('read', 'call') and first == 'assert ' + generic + " == {'price': 12}",
                'Wrong masked response')
    else:
        key = {'tools': 't0', 'resources': 'mcp://demo/r0'}.get(scenario)
        require(kind == 'MASKED_INVENTORY' and key and first.startswith(
            'assert (' + generic + ' == {' + repr(key) + ':'), 'Wrong masked inventory')
    return first


def _static_basis_m12(rule, signal, source, sdk):
    num = int(signal['id'].rsplit('_', 1)[1])
    route = rule['route']
    require(rule['before'] == signal['removed'] and rule['after'] == signal['added']
            and rule['before'] != rule['after'] and rule['static_basis']
            and rule['credit'] == '0' and rule['execution_authorized'] == 'NO', 'Static rule drift')
    if num in _UNRESOLVED_M12:
        require(route == _UNRESOLVED_M12[num], 'Unobserved dependency')
        return 'DEPENDENCY_REVIEW'
    require(not route.startswith('CHECK_'), 'Unexpected dependency')
    changed, = json.loads(rule['after'])
    if route == 'REQUIRED_PARAMETER':
        call = ast.parse(changed).body[0].value
        require(isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
                and call.func.id in ('_schema', '_validate'), 'Expected local call')
        fn, = [n for n in sdk.body if isinstance(n, ast.FunctionDef) and n.name == call.func.id]
        args = fn.args
        require(not args.defaults and not args.vararg and len(call.args) + 1 == len(args.args)
                and not {k.arg for k in call.keywords}.intersection(a.arg for a in args.args),
                'Missing parameter not established')
    if route == 'DOUBLE_REQUIRED_VALUES':
        require(changed == 'called = await session.call_tool(arguments[1],'
                and 'async def call_tool(name, values, *, read_timeout_seconds):' in source, 'Tool signature')
    if route == 'DUPLICATE_KEY':
        require(changed in ('uri = None', 'name = None') and 'n = 0 if scenario.endswith' in source
                and 'else k + index * count' in source, 'Inventory key mismatch')
    if route == 'DRAFT7_DISABLED':
        require("DRAFT = 'https://json-schema.org/draft-07/schema#'" in source
                and "client.transport = 'streamable-http'" in source, 'Wrong dialect scenario')
    if route == 'SCHEMA_INSTANCE':
        require("INPUT = {'type': 'object', 'required': ['q']" in source
                and "OUTPUT = {'type': 'object', 'required': ['price']" in source
                and "ANSWER = {'price': 12}" in source, 'Schema profile mismatch')
    if route.startswith('DOUBLE_'):
        return 'HISTORICAL_DOUBLE'
    return 'STATIC_CONTRAST'


def _resolve_m12(files):
    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf-8-sig')))))
    rows = table('m11-register.csv')
    index = table('m11-index.csv')
    peers = table('m12-independent.csv')
    pending = table('m11-pending.csv')
    rules = table('m12-rules.csv')
    signals = table('m4-causal.csv')
    cat = _unique(json.loads(files['catalogue/catalogue.json'])['rows'])
    history = _historical_cases(files, table('m2-observations.csv'), cat)
    require(set(pending) == {i for i, r in rows.items() if r['technical_result'] == 'REVIEW_FAILURE'}
            and set(rules) == {i for i, r in pending.items() if r['lane'] == 'ENTRY'} and len(rules) == 118
            and set(peers) == {i for i, r in rows.items() if r['technical_result'] != r['m10_result']}
            and len(peers) == 29, 'M12 review coverage')
    for i, peer in peers.items():
        require(peer['route'] in ('CONFIRMED_EFFECT', 'CONFIRMED_SCOPED') and peer['witness']
                and peer['mutant_ast'] == index[i]['mutant_ast']
                and peer['witness'] in history[i][3].text and all(peer[k] == rows[i][k] for k in (
                    'diff_sha256', 'xml_sha256', 'node', 'test_sha256', 'clean_xml', 'forced_xml',
                    'run', 'verdict', 'credit', 'execution_authorized', 'm11_effect')), 'M12 peer conflict')
    sdk = ast.parse((ROOT / MODULE).read_text(encoding='utf8'))
    records = {t['phase']: t for t in _members(files['gh-pilot-13/evidence.zip'])['junit-records.json']}
    forced, = records['forced']['forced_origin']
    require(forced['node'].endswith('::test_owner[transport]'), 'Wrong forced control')
    entries = {}
    for i, rule in rules.items():
        row, signal, plan = rows[i], signals[i], pending[i]
        _, digest, source, failure = history[i]
        record = records[i]
        origin, = record['dispatch_origin']
        scenario = origin['scenario']
        expected = {'read': 'read_resource', 'call': 'call', 'resources': 'discover_resources',
                    'tools': 'discover', 'tools_no_output': 'discover'}
        require(scenario in expected and origin['operation'] == expected[scenario]
                and origin['marker'] == record['marker'] == i and origin['hits'] == 1 and origin['reached'] is True
                and record['observer_invalid'] is False and record['raw_exit'] == 1
                and rule['node'] == origin['node'] == row['node'] == plan['historical_node']
                and rule['diff_sha256'] == index[i]['diff_sha256'] == row['diff_sha256'] == signal['diff_sha256']
                and rule['observed'] == row['m8_effect'] == plan['reason']
                and row['xml_sha256'] == plan['xml_sha256'] == signal['xml_sha256']
                and digest == row['test_sha256'] and failure is not None, 'M12 pilot drift')
        detail = failure.text.rsplit('AssertionError: ', 1)[1]
        witness = _entry_witness_m12(rule['observed'], scenario, detail)
        scope = _static_basis_m12(rule, signal, source, sdk)
        entries[i] = dict(**rule, run=row['run'], mutant_ast=index[i]['mutant_ast'], test_sha256=digest,
                          xml_sha256=row['xml_sha256'], clean_xml=row['clean_xml'], forced_xml=row['forced_xml'],
                          line=signal['test_line'], forced_node=forced['node'],
                          witness=witness, scope=scope, verdict='UNRESOLVED')
    for i, row in rows.items():
        entry = entries.get(i, {})
        row.update(m11_result=row['technical_result'], m12_effect=entry.get('route', ''),
                   m12_scope=entry.get('scope', ''), m12_peer=peers.get(i, {}).get('route', ''))
        if row['m12_scope'] in ('HISTORICAL_DOUBLE', 'STATIC_CONTRAST'):
            row['technical_result'] = 'TEST_FAILURE'
    return list(rows.values()), list(entries.values())


M12_DIGESTS = {
    'm11-pending.csv': 'cb2ab255f0abc0b54ce8b19e117ea868102bad8f81c47d06938c903f073680bd',
    'm12-independent.csv': 'c9e5267533997640a06e8d3f26e9ffeb5b537c7b358a6c0d83802e6c0cfa8b0d',
    'm12-rules.csv': 'e69ab45a967dce928d8bd427d7a9e48354812a7acbc369721847e5f82ce43608',
    'm12-register.csv': '83fe6c55a2260f12ff6f380262703327492ef9f14667da90a3f6a97a6f131f48',
    'm12-entries.csv': '0e0d164ce158cf7a7daac789112e24d54ef832e8047d8635ed2f0b5b934a59e0',
}


def _validated_m12(directory, files, report):
    for name, digest in M12_DIGESTS.items():
        path = 'certification/' + name
        with (directory / path).open('rb') as stream:
            data = stream.read(6_000_000)
        require(sha(data) == digest, 'M12 evidence changed: ' + path)
        files[path] = data
    rows, entries = _resolve_m12(files)
    for name, expected in [('m12-register.csv', rows), ('m12-entries.csv', entries)]:
        supplied = list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf8'))))
        require(supplied == expected, 'M12 verdict drift')
    total = Counter(r['technical_result'] for r in rows)
    require(total == Counter(TEST_FAILURE=479, REVIEW_FAILURE=32, SINGLE_TEST_PASS=16,
                             NO_CANDIDATE_OBSERVATION=2574), 'M12 outcome counts')
    matches = Counter(r['candidate_test_set'] + '/' + r['review_test_set'] for r in rows
                      if r['technical_result'] == 'TEST_FAILURE')
    require(matches == Counter({'MATCH/MATCH': 172, 'GAP/MATCH': 3, 'GAP/GAP': 304}), 'M12 profiles')
    require(Counter(r['scope'] for r in entries) == Counter(STATIC_CONTRAST=94, HISTORICAL_DOUBLE=17,
                                                          DEPENDENCY_REVIEW=7), 'M12 scope counts')
    return dict(report, technical_results=dict(total), m11_technical_results=report['technical_results'],
                historical_test_sets=dict(matches), m12_cases=len(entries),
                m12_peers=dict(Counter(r['m12_peer'] for r in rows if r['m12_peer'])), release_ready=False)


def _plan_m13(files, table):
    """Group evidence lookups only. Never transfer a test result across IDs."""
    rows = table('m10-reuse.csv')
    idx = table('m11-index.csv')
    assoc = json.loads(files['certification/m1-associations.json'])
    doctors = table('m1-doctor.csv')
    nodes = {r['node']: r for r in csv.DictReader(io.StringIO(files['certification/m1-nodes.csv'].decode()))}
    clean = {n for n, r in nodes.items() if r['passes'] == '10' and r['ci_file'] == r['review_file']
             and r['ci_ast'] == r['review_ast'] and r['ci_file'] and r['ci_ast']}
    candidates = {}
    for i, row in rows.items():
        route = row['route']
        if route == 'DOCTOR_HISTORY':
            options = set(json.loads(doctors[i]['stable_nodes'])) & clean
        elif route == 'CURATED_HINT':
            options = set(assoc['ci_hints'][i]) & clean
        elif route in ('RECOVER_RECEIPT', 'FUNCTION_LINK'):
            options = {n for n in assoc['pools'][row['pool']] if n in clean
                       and nodes[n]['state'] == 'SAME_FILE_CLEAN_CI'}
        else:
            options = set()
        require((row['reference'] in options) if options else not row['reference'], 'Lost historical reference')
        candidates[i] = options
    # Deterministic greedy cover of references, not coverage of mutation effects.
    todo = {i for i, options in candidates.items() if options}
    selected = {}
    while todo:
        counts = Counter(n for i in todo for n in candidates[i])
        chosen = min(counts, key=lambda n: (-counts[n], n))
        covered = {i for i in todo if chosen in candidates[i]}
        for i in covered:
            selected[i] = chosen
        todo -= covered
    output = []
    for i, row in rows.items():
        item = idx[i]
        node = selected.get(i, '')
        require(item['route'] == row['route'] and item['diff_sha256'] == row['diff_sha256']
                and item['function_sha256'] == row['function_sha256'], 'Recovery index drift')
        if row['cohort'] == 'PRIMARY':
            require(item['historical_id'] == i and item['historical_diff'] == item['windows_diff_sha256'],
                    'Primary lookup mismatch')
        output.append(dict(id=i, module=item['module'], function_sha256=item['function_sha256'],
                           historical_id=item['historical_id'], historical_diff=item['historical_diff'],
                           diff_sha256=item['diff_sha256'], mutant_ast=item['mutant_ast'], route=row['route'],
                           original_reference=row['reference'], review_reference=node,
                           choices=str(len(candidates[i])), test_file_hash=nodes[node]['ci_file'] if node else '',
                           credit='0', execution_authorized='NO', verdict='UNRESOLVED'))
    return sorted(output, key=lambda r: (r['route'], r['module'], r['function_sha256'], r['id']))


def _contracts_m13(files):
    result = json.loads(files['certification/m13-contracts.json'])
    lock = json.loads(files['certification/m13-lock.json'])
    receipt = _members(files['gh-pilot-13/evidence.zip'])['receipt.json']
    require(lock['commit'] == receipt['commit'] and sha(lock['lock'].encode()) == receipt['bindings']['lock_sha256']
            and result['system'] == 'win32' and result['python'] == '3.14.8'
            and 'python:3.14.8-' in receipt['bindings']['OCI'], 'Contract environment drift')
    pins = dict(re.findall(r'^([\w.-]+)==([^\s]+)', lock['lock'], re.MULTILINE))
    require(set(result['versions']) == {'pydantic', 'pydantic-core', 'mcp', 'anyio', 'httpx'}
            and all(pins.get(k) == val for k, val in result['versions'].items()), 'Dependency pin drift')
    require(result['cursor'] == '' and result['url'] == ['ValidationError', 'url_type']
            and result['dump'] == ['TypeError', "'None' is not an instance of 'bool'"]
            and result['codec'] == ['LookupError', 'unknown encoding: XXutf-8XX']
            and result['deadline'].endswith('if delay is not None else math.inf'), 'Contract mismatch')
    return result


def _audit_m13(rule, row, signal, contracts, sdk, files):
    i = row['id']
    route = rule['route']
    require(all(rule[k] == row[k] == signal[k] for k in ('id', 'diff_sha256', 'node', 'xml_sha256'))
            and rule['before'] == signal['removed'] and rule['after'] == signal['added']
            and row['technical_result'] == 'REVIEW_FAILURE', 'M13 identity mismatch')
    if rule['lane'] == 'RESERVATION':
        claim = _members(files['gh-pilot-04/claim.zip'])['mcp-focal-claim.json']
        require(route == 'COUNT_ONLY' and i == 'agentic_systems._mcp.x__validate__mutmut_21'
                and claim['run_id'] == row['run'] and claim['reserved_attempts'] == 4
                and 'reserved_ids' not in claim, 'Reservation drift')
        return 'NO_NAMED_CLAIM'
    require(i.startswith('agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_'), 'Wrong owner target')
    n = int(i.rsplit('_', 1)[1])
    if rule['lane'] == 'ENTRY':
        require(row['m12_scope'] == 'DEPENDENCY_REVIEW' and row['m12_effect'] == _UNRESOLVED_M12[n],
                'Wrong dependency case')
        if n == 95:
            return 'STATIC_DEADLINE'
        return 'LOCAL_MODEL' if n in (102, 185) else 'LOCAL_LIBRARY'
    if rule['lane'] == 'TRANSPORT':
        if n in (1, 2, 21):
            field = {1: '_loop', 2: '_wake', 21: '_guard'}[n]
            require(json.loads(rule['after']) == [f'self.{field} = None']
                    and ('self.' + field + '.') in sdk, 'Unused client reference')
            return 'CLIENT_REFERENCE'
        signature = json.loads(files['certification/m2-signatures.json'])[str(n)]
        default = signature['default']
        if n <= 31:
            actual = contracts['defaults'][signature['argument']]
            require(actual == ('Timeout(timeout=5.0)' if default == 'DEFAULT_TIMEOUT_CONFIG' else default),
                    'HTTPX default drift')
        if n == 30:
            require(default == 'False' and route == 'DOMAIN_REDIRECT', 'Redirect policy drift')
            return 'DOMAIN_REVIEW'
        require(n in (27, 28, 29, 31, 49, 56, 57) and row['m9_effect'].startswith('OPTIONAL_'),
                'Optional argument drift')
        return 'CONFIGURATION_ONLY'
    require(rule['lane'] == 'CLIENT' and rule['prior'] == row['m10_effect'], 'Wrong client case')
    if n in (76, 134, 238):
        require(rule['prior'] == 'SENTINEL_ONLY' and json.loads(rule['after']) ==
                (['return'] if n != 76 else ['if entry is not None:']), 'Unexpected exit')
        return 'EARLY_EXIT'
    require(route.startswith('DOMAIN_') and n in (66, 67, 68, 69, 70, 71, 89, 326, 328, 330),
            'Unexpected domain')
    return 'DOMAIN_REVIEW'


def _resolve_m13(files):
    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf-8-sig')))))
    rows = table('m12-register.csv')
    entries = table('m12-entries.csv')
    peers = table('m13-independent.csv')
    pending = table('m12-pending.csv')
    rules = table('m13-rules.csv')
    signals = table('m4-causal.csv')
    contracts = _contracts_m13(files)
    cat = _unique(json.loads(files['catalogue/catalogue.json'])['rows'])
    history = _historical_cases(files, table('m2-observations.csv'), cat)
    require(set(pending) == set(rules) == {i for i, r in rows.items() if r['technical_result'] == 'REVIEW_FAILURE'}
            and set(peers) == {i for i, r in rows.items() if r['technical_result'] != r['m11_result']}
            and len(peers) == 111 and len(rules) == 32, 'M13 review coverage')
    for i, peer in peers.items():
        expected = 'CONFIRMED_EFFECT' if rows[i]['m12_scope'] == 'STATIC_CONTRAST' else 'CONFIRMED_SCOPED'
        require(peer['route'] == expected and peer['witness'] and peer['witness'] in history[i][3].text
                and peer['mutant_ast'] == entries[i]['mutant_ast']
                and all(peer[k] == rows[i][k] for k in ('diff_sha256', 'xml_sha256', 'node', 'test_sha256',
                    'clean_xml', 'forced_xml', 'run', 'verdict', 'credit', 'execution_authorized',
                    'm12_effect', 'm12_scope')), 'M13 peer conflict')
    sdk = (ROOT / MODULE).read_text(encoding='utf8')
    decisions = []
    for i, row in rows.items():
        row.update(m12_result=row['technical_result'], m13_peer=peers.get(i, {}).get('route', ''),
                   m13_scope='', m13_effect='')
        if i not in rules:
            continue
        rule = rules[i]
        require(rule['lane'] == pending[i]['lane'] and rule['prior'] == pending[i]['reason'], 'Lane mismatch')
        scope = _audit_m13(rule, row, signals[i], contracts, sdk, files)
        row.update(m13_scope=scope, m13_effect=rule['route'])
        if scope in ('STATIC_DEADLINE', 'LOCAL_MODEL', 'LOCAL_LIBRARY', 'CLIENT_REFERENCE',
                     'EARLY_EXIT', 'CONFIGURATION_ONLY'):
            row['technical_result'] = 'TEST_FAILURE'
        decisions.append(dict(**rule, scope=scope, run=row['run'], test_sha256=row['test_sha256'],
                              witness=history[i][3].text.rsplit('AssertionError: ', 1)[-1].strip(),
                              clean_xml=row['clean_xml'],
                              forced_xml=row['forced_xml'], result=row['technical_result'],
                              verdict='UNRESOLVED', credit='0', execution_authorized='NO'))
    return list(rows.values()), decisions, _plan_m13(files, table)


M13_DIGESTS = {
    'm12-pending.csv': '0fad83bfe5117f609f8360e77ce2fa94cbbb55ab4b38a960097552c2c9878a6f',
    'm13-independent.csv': '0dbd2babc8a6c7e46965da979a457837bfd0f9ea9c861a087437386c39a2eab2',
    'm13-rules.csv': '922fc7b9080230cc740c7e5607cacade33be58d88c4c7e618fcebb2e750ede42',
    'm13-register.csv': '8e4bebc0a11e6d119efba98aaac42c18c93abe87b9e168152e06e0b280fe4f24',
    'm13-decisions.csv': '6ed05dd814eed1218a93f4855be6aa598fbbdeca131346e843e5345976e7b39d',
    'm13-plan.csv': 'daf93a30145eda4b8cdbebebae3ad4ccd7bbbbd62b200a9b7613be5a1d1c8508',
    'm13-lock.json': '601a5ccc1dcd8e44424658cec939fefacb46a368c5e621c63b65caad6366f08b',
    'm13-contracts.json': 'bcdc1c90e373fefb669cfe402911916d18251586477963140f8e262fc4526d2f',
    'm13_contracts.py': '48e92c18db1b2639539d282e2fd6ed3322222b262b50c127f0763f8ee507aae0',
}


def _validated_m13(directory, files, report):
    for name, digest in M13_DIGESTS.items():
        path = 'certification/' + name
        with (directory / path).open('rb') as stream:
            data = stream.read(6_000_000)
        require(sha(data) == digest, 'M13 evidence changed: ' + path)
        files[path] = data
    rows, decisions, plan = _resolve_m13(files)
    for name, expected in [('m13-register.csv', rows), ('m13-decisions.csv', decisions),
                           ('m13-plan.csv', plan)]:
        supplied = list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf8'))))
        require(supplied == expected, 'M13 verdict drift')
    total = Counter(r['technical_result'] for r in rows)
    require(total == Counter(TEST_FAILURE=499, REVIEW_FAILURE=12, SINGLE_TEST_PASS=16,
                             NO_CANDIDATE_OBSERVATION=2574), 'M13 outcome counts')
    matches = Counter(r['candidate_test_set'] + '/' + r['review_test_set'] for r in rows
                      if r['technical_result'] == 'TEST_FAILURE')
    require(matches == Counter({'MATCH/MATCH': 172, 'GAP/MATCH': 3, 'GAP/GAP': 324}), 'M13 profiles')
    require(len(plan) == 2574 and len({r['review_reference'] for r in plan if r['review_reference']}) == 81,
            'M13 reference coverage')
    return dict(report, technical_results=dict(total), m12_technical_results=report['technical_results'],
                historical_test_sets=dict(matches), m13_cases=len(decisions),
                m13_peers=dict(Counter(r['m13_peer'] for r in rows if r['m13_peer'])), release_ready=False)


_OWNER_CLEAN = ('tests/mcp240/test_owner_contracts.py::'
                'test_two_page_resources_read_only_explicit_selection_and_concurrent_results')
_CLOSE_CLEAN = ('tests/mcp240/test_boundary_gaps.py::'
                'test_close_race_after_owner_dequeues_resolves_waiter_without_wire_dispatch')
_SERVER_TEST = 'tests/mcp240/test_server_declaration_contracts.py::'
_START = _SERVER_TEST + 'test_start_configuration_is_captured_and_real_asgi_app_uses_that_port[None]'
_REJECT = _SERVER_TEST + 'test_invalid_start_destination_is_rejected_before_service_entry['


def _server_reference_m14(i):
    require(i.startswith('agentic_systems._mcp.xǁ_Serverǁrun__mutmut_'), 'Unknown start target')
    n = int(i.rsplit('_', 1)[1])
    if n in (14, 15, 16, 17):
        return _REJECT + 'localhost-8765]', 'ERROR_TEXT_UNCHECKED'
    if n in (3, 4, 13):
        boundary = {3: '127.0.0.1-0', 4: 'localhost-8765', 13: '127.0.0.1-65536'}[n]
        return _REJECT + boundary + ']', 'INVALID_DESTINATION'
    require(n in (1, 5, 6, 7, 8, 9, 19, 20, 21, 22, 23, 24, 25, 26, 27, 29, 30, 31),
            'Unreviewed start variant')
    return _START, 'CAPTURE_START'


def _campaign_m14(files, table):
    ci = json.loads(files['certification/m14-ci.json'])
    require(ci['commit'] == BASE and ci['review'] == 'c996244d246ddd7cf20363ac91f3f922875c410d'
            and len(ci['paths']) == 24 and set(ci['profiles']) == {
                f'offline-python-3.{minor}/{mode}' for minor in range(10, 15) for mode in ('source', 'installed')},
            'CI matrix mismatch')
    for path, digest in ci['paths'].items():
        local = ROOT / path
        require(not local.is_symlink() and _matches_git_test(local.read_bytes(), digest), 'CI source drift: ' + path)
    test = (ROOT / _SERVER_TEST.split('::')[0]).read_text(encoding='utf8')
    require("monkeypatch.setattr(uvicorn, 'run', capture)" in test and 'with pytest.raises(ValueError):' in test
            and "assert options == {'host': '127.0.0.1', 'port': expected_port, 'access_log': False, "
            "'log_level': 'warning'}" in test and 'assert calls == []' in test, 'Start contract drift')
    output = []
    needed = {_OWNER_CLEAN, _CLOSE_CLEAN}
    for i, item in table('m13-plan.csv').items():
        node = item['review_reference']
        route = item['route']
        if node:
            basis = 'HISTORICAL_LINK'
            require(ci['paths'][node.split('::')[0]] == item['test_file_hash'], 'Linked profile mismatch')
        elif route in ('RECOVER_RECEIPT', 'NEEDS_CONTEXT'):
            node, basis = _server_reference_m14(i)
        else:
            require(route in ('SCOPE_REVIEW', 'REFUTED_SCOPE', 'NEED_EVIDENCE'), 'Unexpected planning route')
            basis = 'DOMAIN_FIRST'
        if node:
            needed.add(node)
        action = ('RECOVER_FIRST' if route == 'RECOVER_RECEIPT' else
                  'REVIEW_MESSAGE' if basis == 'ERROR_TEXT_UNCHECKED' else
                  'REVIEW_DOMAIN' if basis == 'DOMAIN_FIRST' else 'CHECK_DISCRIMINATION')
        output.append(dict(**item, candidate_node=node, basis=basis, priority=action,
                           candidate_hash=ci['paths'][node.split('::')[0]] if node else '',
                           mutation_authorized='NO', mutation_observed='NO'))
    require(len(needed) == 87, 'Wrong clean references')
    for profile in ci['profiles'].values():
        require(set(profile['nodes']) == needed and all(
            re.fullmatch('[0-9a-f]{64}', item['xml']) for item in profile['nodes'].values()), 'Missing CI witness')
    return output


def _domain_m14(number, reason, sdk, test):
    if reason == 'DOMAIN_URI':
        require(number == 330 and 'assert client._guard.resource_allowed is None' in test
                and 'phases_reset(client)' in test.split('def ' + _OWNER_CLEAN.split('::')[1], 1)[1].split(
                    '\ndef test_', 1)[0], 'Missing exact reset contract')
        return 'EXACT_RESET', _OWNER_CLEAN
    if reason == 'DOMAIN_FALSEY':
        field = {326: 'list_allowed', 328: 'resource_list_allowed'}[number]
        require('assert not client._guard.' + field in test and 'not self.' + field in sdk, 'Boolean contract')
        return 'FALSEY_ONLY', _OWNER_CLEAN
    if reason == 'DOMAIN_SHUTDOWN':
        require(number == 89 and 'self._queue.put(None, timeout=self.timeout_s)' in sdk
                and 'future.set_result((_ProtocolError("MCP client is closing"), None))' in sdk,
                'Closing path drift')
        return 'MULTIPLE_WAITERS_UNOBSERVED', _CLOSE_CLEAN
    if reason == 'DOMAIN_READY':
        tree = ast.parse(sdk)
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and ast.unparse(n.func) == 'ready.result']
        require(number in (70, 71) and len(calls) == 1
                and any(isinstance(n, ast.Expr) and n.value is calls[0] for n in ast.walk(tree)), 'Ready value used')
        return 'RESULT_DISCARDED', ''
    if reason == 'DOMAIN_STARTUP':
        require(number in (66, 67, 68, 69) and 'ready.set_exception(_ProtocolError("MCP initialization failed"))'
                in sdk and 'raise _ProtocolError("MCP initialization failed") from None' in sdk, 'Startup boundary')
        return 'MESSAGE_TRANSLATED', ''
    require(reason == 'DOMAIN_REDIRECT' and number == 30, 'Unreviewed domain')
    return 'IMPLICIT_FALSE', ''


def _resolve_m14(files):
    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf-8-sig')))))
    rows = table('m13-register.csv')
    index = table('m11-index.csv')
    pending = table('m13-pending.csv')
    peers = table('m14-independent.csv')
    history = _historical_cases(files, table('m2-observations.csv'),
                                _unique(json.loads(files['catalogue/catalogue.json'])['rows']))
    require(set(pending) == {i for i, r in rows.items() if r['technical_result'] == 'REVIEW_FAILURE'}
            and set(peers) == {i for i, r in rows.items() if r['technical_result'] != r['m12_result']}
            and len(peers) == 20 and len(pending) == 12, 'M14 coverage')
    for i, peer in peers.items():
        expected = ('CONFIRMED_EFFECT' if rows[i]['m13_scope'] in ('EARLY_EXIT', 'CLIENT_REFERENCE')
                    else 'CONFIRMED_SCOPED')
        require(peer['route'] == expected and peer['witness'] and peer['witness'] in history[i][3].text
                and peer['mutant_ast'] == index[i]['mutant_ast']
                and all(peer[k] == rows[i][k] for k in ('diff_sha256', 'xml_sha256', 'node', 'test_sha256',
                    'clean_xml', 'forced_xml', 'run', 'verdict', 'credit', 'execution_authorized',
                    'm13_effect', 'm13_scope')), 'M14 peer conflict')
    plan = _campaign_m14(files, table)
    sdk = (ROOT / MODULE).read_text(encoding='utf8')
    owner = (ROOT / _OWNER_CLEAN.split('::')[0]).read_text(encoding='utf8')
    decisions = []
    for i, row in rows.items():
        row.update(m13_result=row['technical_result'], m14_peer=peers.get(i, {}).get('route', ''), m14_scope='')
        if i not in pending:
            continue
        item = pending[i]
        require(item['reason'] == row['m13_effect'] and row['xml_sha256'] == item['xml_sha256']
                and item['diff_sha256'] == row['diff_sha256'], 'M14 decision mismatch')
        if item['lane'] == 'RESERVATION':
            require(row['m13_scope'] == 'NO_NAMED_CLAIM' and row['run'] == '53104018698', 'Reservation drift')
            scope, node = 'EXCLUDE_COUNT_ONLY', ''
        else:
            scope, node = _domain_m14(int(i.rsplit('_', 1)[1]), item['reason'], sdk, owner)
        row['m14_scope'] = scope
        if scope == 'EXACT_RESET':
            require("assert '' is None" in history[i][3].text and item['line'] == '184', 'Reset mismatch')
            row['technical_result'] = 'TEST_FAILURE'
        decisions.append(dict(**item, scope=scope, clean_reference_m14=node, result=row['technical_result'],
                              verdict='UNRESOLVED', credit='0'))
    return list(rows.values()), decisions, plan


M14_DIGESTS = {
    'm13-pending.csv': 'c251cceff46faf75199128b0a7c64f773e307e8571e341d1dd97a5a35bf13220',
    'm14-independent.csv': 'b2ed85f60255ecc905d126889b1e58362fa0506ceb0c0df31d84faa157f42d5f',
    'm14-register.csv': '0a13b983514a3ea8d78c341c1600af6f959ae618087e55d90121225d4ba363e8',
    'm14-decisions.csv': '7f47e5575db18da158f81904245d40173fa7b94d56b69c5b25f5cc2b68b1e3cb',
    'm14-plan.csv': 'd577ee80bbe152cf95e1cc619cd7d200408351ff988583967f56d5793891a653',
    'm14-ci.json': 'fa556a6cf5803d5c1264e0281afe854ae82b16f772ad5e981e45b8fcefa5517a',
    'm14_ci.py': 'fd02a475427a97974f05d2d6068ea949469423aae64498ec23da0a178c0b1644',
}


def _validated_m14(directory, files, report):
    for name, digest in M14_DIGESTS.items():
        path = 'certification/' + name
        with (directory / path).open('rb') as stream:
            data = stream.read(6_000_000)
        require(sha(data) == digest, 'M14 evidence changed: ' + path)
        files[path] = data
    rows, decisions, plan = _resolve_m14(files)
    for name, expected in [('m14-register.csv', rows), ('m14-decisions.csv', decisions),
                           ('m14-plan.csv', plan)]:
        supplied = list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf8'))))
        require(supplied == expected, 'M14 verdict drift')
    total = Counter(r['technical_result'] for r in rows)
    require(total == Counter(TEST_FAILURE=500, REVIEW_FAILURE=11, SINGLE_TEST_PASS=16,
                             NO_CANDIDATE_OBSERVATION=2574), 'M14 outcome counts')
    matches = Counter(r['candidate_test_set'] + '/' + r['review_test_set'] for r in rows
                      if r['technical_result'] == 'TEST_FAILURE')
    require(matches == Counter({'MATCH/MATCH': 172, 'GAP/MATCH': 3, 'GAP/GAP': 325}), 'M14 profiles')
    require(len(plan) == 2574 and len({r['candidate_node'] for r in plan if r['candidate_node']}) == 85,
            'M14 reference coverage')
    return dict(report, technical_results=dict(total), m13_technical_results=report['technical_results'],
                historical_test_sets=dict(matches), m14_cases=len(decisions),
                m14_peers=dict(Counter(r['m14_peer'] for r in rows if r['m14_peer'])), release_ready=False)


def _cost_m15(files, plan):
    from datetime import datetime
    from math import ceil
    rates = {}
    for label, pilot in [('native', '09'), ('client', '13')]:
        bundle = _members(files[f'gh-pilot-{pilot}/evidence.zip'])
        ids = bundle['receipt.json']['pilot_ids']
        records = [r for r in bundle['junit-records.json'] if r['phase'] in ids]
        require([r['phase'] for r in records] == ids and len(set(ids)) == len(ids), 'Timing order')
        times = []
        for record in records:
            xml = ET.fromstring(base64.b64decode(record['xml_base64'], validate=True))
            suite, = xml.iter('testsuite')
            times.append(datetime.fromisoformat(suite.attrib['timestamp']))
        gaps = sorted(round((b-a).total_seconds()*1000000) for a, b in zip(times, times[1:]))
        require(gaps and min(gaps) > 0, 'Nonmonotonic pilot')
        rates[label] = dict(pilot=pilot, attempts=len(ids), intervals=len(gaps),
                            p50_us=gaps[ceil(len(gaps)*0.50)-1], p90_us=gaps[ceil(len(gaps)*0.90)-1])
    queue = []
    groups = {}
    for item in plan.values():
        priority = item['priority']
        wave = {'RECOVER_FIRST': 'RECOVER', 'REVIEW_DOMAIN': 'DOMAIN', 'REVIEW_MESSAGE': 'MESSAGE',
                'CHECK_DISCRIMINATION': 'FUNCTION' if item['route'] == 'FUNCTION_LINK' else 'SPECIFIC'}[priority]
        label = 'client' if item['module'] == MODULE else 'native'
        key = (wave, item['module'], item['function_sha256'], item['candidate_node'])
        groups.setdefault(key, []).append(item)
        queue.append(dict(id=item['id'], diff_sha256=item['diff_sha256'], mutant_ast=item['mutant_ast'],
                          wave=wave, module=item['module'], candidate_node=item['candidate_node'],
                          function_sha256=item['function_sha256'], timing_proxy=label,
                          execution_authorized='NO', credit='0', verdict='UNRESOLVED'))
    scenarios = {}
    for name, waves in [('specific', ['SPECIFIC']), ('screened', ['SPECIFIC', 'FUNCTION']),
                        ('unrecovered', ['SPECIFIC', 'FUNCTION', 'RECOVER']),
                        ('all', ['SPECIFIC', 'FUNCTION', 'RECOVER', 'DOMAIN', 'MESSAGE'])]:
        counts = Counter(x['timing_proxy'] for x in queue if x['wave'] in waves)
        estimates = {p: round(sum(rates[k][p]*n for k, n in counts.items())/60000000, 2)
                     for p in ('p50_us', 'p90_us')}
        scenarios[name] = dict(cases=sum(counts.values()), by_proxy=dict(counts),
                               minutes_at_median=estimates['p50_us'], minutes_at_p90=estimates['p90_us'])
    require(len(queue) == len({r['id'] for r in queue}) == 2574, 'Duplicate campaign identity')
    return sorted(queue, key=lambda r: (r['wave'], r['module'], r['function_sha256'], r['candidate_node'], r['id'])), {
        'rates': rates, 'scenarios': scenarios, 'groups': len(groups), 'authorized_attempts': 0,
        'excludes': ['setup', 'preflight', 'approval', 'controls', 'upload', 'billing_rounding']}


def _domain_m15(sdk, contracts):
    tree = ast.parse(sdk)
    parents = {child: n for n in ast.walk(tree) for child in ast.iter_child_nodes(n)}
    client, = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == '_Client']
    methods = {n.name: n for n in client.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    def code(name):
        return ast.unparse(methods[name])
    for field in ('list_allowed', 'resource_list_allowed'):
        reads = [n for n in ast.walk(tree) if isinstance(n, ast.Attribute)
                 and n.attr == field and isinstance(n.ctx, ast.Load)]
        require(len(reads) == 1 and isinstance(parents[reads[0]], ast.UnaryOp)
                and isinstance(parents[reads[0]].op, ast.Not), 'List identity exposed')
    ready = [n for n in ast.walk(client) if isinstance(n, ast.Call) and ast.unparse(n.func) == 'ready.result']
    require(len(ready) == 1 and isinstance(parents[ready[0]], ast.Expr)
            and ready[0] in list(ast.walk(methods['__enter__'])), 'Ready value exposed')
    require("ready.set_exception(_ProtocolError('MCP initialization failed'))" in code('_thread_main')
            and "raise _ProtocolError('MCP initialization failed') from None" in code('__enter__')
            and 'asyncio.run(self._owner(ready))' in code('_thread_main'), 'Startup translation changed')
    require(contracts['versions']['httpx'] == '0.29.0' and contracts['defaults']['follow_redirects'] == 'False'
            and 'follow_redirects=False' in code('_owner'), 'Redirect default mismatch')
    require('self._queue.put_nowait(' in code('_submit') and 'self._queue.get_nowait()' in code('__exit__')
            and "self._state = 'CLOSING'" in code('__exit__'), 'Queue boundary changed')
    branch, = [n for n in ast.walk(methods['_owner']) if isinstance(n, ast.If)
               and ast.unparse(n.test) == "self._state != 'OPEN'"]
    require(isinstance(branch.body[-1], ast.Continue) and isinstance(parents[branch], ast.While)
            and "future.set_result((_ProtocolError('MCP client is closing'), None))" in ast.unparse(branch),
            'Closing transfer changed')


def _clean_m15(data):
    root = ET.fromstring(data)
    suites = list(root.iter('testsuite'))
    cases = list(root.iter('testcase'))
    require(len(suites) == len(cases) == 1 and suites[0].get('tests') == '1'
            and all(suites[0].get(k) == '0' for k in ('errors', 'failures', 'skipped'))
            and cases[0].get('classname') == 'test_owner_two_waiters'
            and cases[0].get('name') == 'test_close_after_dequeue_with_two_admitted_waiters'
            and not any(list(root.iter(k)) for k in ('failure', 'error', 'skipped')), 'Invalid two-waiter control')


def _resolve_m15(files):
    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf-8-sig')))))
    rows = table('m14-register.csv')
    peers = table('m15-independent.csv')
    pending = table('m14-pending.csv')
    index = table('m11-index.csv')
    ci = json.loads(files['certification/m14-ci.json'])
    require(set(pending) == {i for i, r in rows.items() if r['technical_result'] == 'REVIEW_FAILURE'}
            and len(pending) == 11 and set(peers) == {i for i, r in rows.items()
            if r['technical_result'] != r['m13_result']} and len(peers) == 1, 'M15 review coverage')
    i, peer = next(iter(peers.items()))
    clean = json.loads(peer['candidate_clean_xml'])
    record, = [r for r in _members(files['gh-pilot-13/evidence.zip'])['junit-records.json'] if r['phase'] == i]
    xml = base64.b64decode(record['xml_base64'], validate=True)
    require(peer['route'] == 'CONFIRMED_EFFECT' and peer['m14_scope'] == 'EXACT_RESET'
            and peer['mutant_ast'] == index[i]['mutant_ast'] and sha(xml) == peer['xml_sha256']
            and peer['witness'] and peer['witness'] in ET.fromstring(xml).find('.//failure').text
            and peer['candidate_commit'] == BASE and peer['candidate_node'] == _OWNER_CLEAN
            and peer['candidate_test_sha256'] == ci['paths'][_OWNER_CLEAN.split('::')[0]]
            and all(clean[k] == p['nodes'][_OWNER_CLEAN]['xml'] for k, p in ci['profiles'].items())
            and all(peer[k] == rows[i][k] for k in ('diff_sha256', 'xml_sha256', 'node', 'test_sha256',
                'clean_xml', 'forced_xml', 'run', 'verdict', 'credit', 'execution_authorized', 'm14_scope')),
            'M15 peer conflict')
    _domain_m15((ROOT / MODULE).read_text(encoding='utf8'), _contracts_m13(files))
    _clean_m15(files['certification/m15-close.xml'])
    limits = {
        'FALSEY_ONLY': 'Boolean denial of list operations only. Private identity differs.',
        'RESULT_DISCARDED': 'Completion observed by __enter__. Direct Future values differ.',
        'MESSAGE_TRANSLATED': 'Public opening exception only. Direct owner messages differ.',
        'IMPLICIT_FALSE': 'Effective redirect setting under HTTPX 0.29.0. Argument presence differs.',
        'MULTIPLE_WAITERS_UNOBSERVED': 'Two admitted requests before drain. Clean control only.',
        'EXCLUDE_COUNT_ONLY': 'Count-only claim cannot authorize a named variant.',
    }
    decisions = []
    for i, row in rows.items():
        row.update(m15_peer=peers.get(i, {}).get('route', ''), m15_decision='')
        if i not in pending:
            continue
        reason = pending[i]['reason']
        require(reason == row['m14_scope'] and reason in limits, 'Wrong review domain')
        decision = {'MULTIPLE_WAITERS_UNOBSERVED': 'REQUIRES_NAMED_OBSERVATION',
                    'EXCLUDE_COUNT_ONLY': 'EXCLUDED_CLAIM'}.get(reason, 'SCOPED_ARGUMENT')
        row['m15_decision'] = decision
        decisions.append(dict(**pending[i], decision=decision, domain=limits[reason], credit='0',
                              verdict='UNRESOLVED', approved='NO'))
    queue, cost = _cost_m15(files, table('m14-plan.csv'))
    return list(rows.values()), decisions, queue, cost


M15_DIGESTS = {
    'm14-pending.csv': 'c63911edf8209078b7d25f4ef58b30a23a33d4ee2cd11eefc79aa6e79a8788d9',
    'm15-independent.csv': '371f9e520762f5f44cc97bc937e03255bc6de7ca4d9ce49027aaf417b720e3f2',
    'm15-register.csv': 'e4f85a7ea733df0938332b60148e7f22c3fb93056130523751bf7fc666baf45a',
    'm15-decisions.csv': '87198222e507f8237f2c04378c89f9c1ef109671f172eb7308e037ede93746d1',
    'm15-queue.csv': '06ecb71ec92117f45a9cb67489422a87f40742ff4a6659f6b27e27a9c572ea21',
    'm15-cost.json': 'f9c8e977d12b07398318eac4c4a21cba9b8aad672dbebbac336d97c2882a8dc9',
    'm15-close.xml': '70ae40f42fbccad1205d07b1e2400db3f48f9724c6d30aeadb41cb5afb46e000',
}

M15_TESTS = {
    'tests/mcp240/test_client.py': 'b3c259dafff73f5eaf12876de2e66dd3973d24c526e3ab07791467a30c03cdae',
    'tests/mcp240/test_owner_two_waiters.py': '8d378c3a46c9e4baea107687cb2e89f347367eb2eb1c2f8dd378b5cd9ca3b6fd',
}


def _validated_m15(directory, files, report):
    for name, digest in M15_DIGESTS.items():
        path = 'certification/' + name
        with (directory / path).open('rb') as stream:
            data = stream.read(6_000_000)
        if name == 'm15-close.xml':
            data = re.sub(rb'hostname="[^"]*"', b'hostname="local"', data)
        require(sha(data) == digest, 'M15 evidence changed: ' + path)
        files[path] = data
    for name, digest in M15_TESTS.items():
        require(_matches_git_test((ROOT / name).read_bytes(), digest), 'Two-waiter source drift')
    rows, decisions, queue, cost = _resolve_m15(files)
    for name, expected in [('m15-register.csv', rows), ('m15-decisions.csv', decisions),
                           ('m15-queue.csv', queue)]:
        supplied = list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf8'))))
        require(supplied == expected, 'M15 verdict drift')
    require(json.loads(files['certification/m15-cost.json']) == cost, 'M15 cost drift')
    require(Counter(x['decision'] for x in decisions) ==
            Counter(SCOPED_ARGUMENT=9, EXCLUDED_CLAIM=1, REQUIRES_NAMED_OBSERVATION=1), 'M15 domains')
    return dict(report, m15_clean=1, m15_peer=1, m15_authorized=0, release_ready=False)


def _positions_m16(cat, targets):
    lookup = {}
    for module in {cat[i]['module'] for i in targets}:
        src = (ROOT / module).read_text(encoding='utf8')
        for fn in ast.walk(ast.parse(src)):
            if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                first = min([fn.lineno] + [d.lineno for d in fn.decorator_list])
                lookup[module, sha(ast.dump(fn).encode())] = (first, fn.col_offset, src.splitlines())
    positions = {}
    for i in targets:
        entry = cat[i]
        start, indent, lines = lookup[entry['module'], entry['original_function_AST_sha256']]
        diff = entry['diff'].splitlines()
        line = start + int(diff[2].split('-')[1].split(',')[0]) - 1
        removed = []
        for s in diff[3:]:
            if s.startswith('-'):
                require(lines[line-1].strip() == s[1:].strip(), 'Wrong source line')
                removed.append(line)
            if not s.startswith('+'):
                line += 1
        require(removed, 'No original site')
        positions[i] = (entry['module'].split('/')[-1], removed)
    return positions


def _measure_m16(files, cat, queue):
    targets = json.loads(files['certification/m16-targets.json'])
    spans = json.loads(files['certification/m16-spans.json'])
    ci = {r['node']: r for r in csv.DictReader(io.StringIO(files['certification/m1-nodes.csv'].decode()))}
    associations = json.loads(files['certification/m1-associations.json'])
    require(set(targets) == {i for i, r in queue.items() if r['wave'] == 'SPECIFIC'}
            and set(targets.values()) <= set(spans) and len(spans) == 108, 'Trace coverage')
    xml = ET.fromstring(files['certification/m16-clean.xml'])
    suite, = xml.iter('testsuite')
    tests = [x.get('classname').replace('.', '/') + '.py::' + x.get('name') for x in suite.iter('testcase')]
    require(len(tests) == 108 and set(tests) == set(spans) and suite.get('tests') == '108'
            and all(suite.get(k) == '0' for k in ('failures', 'errors', 'skipped'))
            and not any(list(xml.iter(k)) for k in ('failure', 'error', 'skipped')), 'Clean trace drift')
    positions = _positions_m16(cat, targets)
    result = []
    for i, node in targets.items():
        current = queue[i]
        original = current['candidate_node']
        require(node == original or (node in associations['ci_hints'].get(i, [])
                and node.split('[')[0] == original.split('[')[0]), 'Unlinked parameter')
        ref = ci[node]
        test_file = ROOT / node.split('::')[0]
        require(ref['passes'] == '10' and ref['ci_file'] == ref['review_file']
                and _matches_git_test(test_file.read_bytes(), ref['ci_file']), 'Changed probe source')
        module, lines = positions[i]
        reached = sorted({line for mod, _, line, _, _, _ in spans[node] if mod == module and line in lines})
        spanning = sorted({n for mod, _, first, _, last, _ in spans[node]
                           if mod == module and last and 0 < last-first <= 3 for n in lines if first < n <= last})
        declaration = any(s[1:].lstrip().startswith(('def ', 'async def '))
                          for s in cat[i]['diff'].splitlines()[3:] if s.startswith('-'))
        result.append(dict(id=i, module=current['module'], diff_sha256=current['diff_sha256'],
                           mutant_ast=current['mutant_ast'], original_node=original, measured_node=node,
                           test_sha256=ref['ci_file'], target_lines=json.dumps(lines), reached_lines=json.dumps(reached),
                           spanning_lines=json.dumps(spanning),
                           scope=('DECLARATION' if declaration else 'LINE_OBSERVED' if reached else
                                  'MULTILINE_ONLY' if spanning else 'NO_LINE_WITNESS'),
                           credit='0', execution_authorized='NO', verdict='UNRESOLVED'))
    return result


def _review_m16(peers, decisions, rows, index):
    require(len(peers) == 9 and set(peers) == {i for i, d in decisions.items()
            if d['decision'] == 'SCOPED_ARGUMENT'}, 'M16 peer scope')
    for i, p in peers.items():
        require(p['route'] == 'SUPPORTED_LIMITED' and p['credit'] == '0' and p['approved'] == 'NO'
                and p['execution_authorized'] == 'NO' and p['verdict'] == 'UNRESOLVED'
                and all(p[k] for k in ('domain', 'reason', 'counterexample', 'limit', 'witness'))
                and p['mutant_ast'] == index[i]['mutant_ast']
                and all(p[k] == rows[i][k] for k in ('diff_sha256', 'xml_sha256', 'node', 'test_sha256',
                                                       'clean_xml', 'forced_xml')), 'M16 scoped evidence')


def _resolve_m16(files):
    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf-8-sig')))))
    cat = _unique(json.loads(files['catalogue/catalogue.json'])['rows'])
    decisions = table('m15-decisions.csv')
    index = table('m11-index.csv')
    _review_m16(table('m16-independent.csv'), decisions, table('m15-register.csv'), index)
    measures = _measure_m16(files, cat, table('m15-queue.csv'))
    by_id = _unique(measures)
    owner = 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_89'
    require(decisions[owner]['decision'] == 'REQUIRES_NAMED_OBSERVATION', 'M16 owner')
    canonical = 'tests/mcp240/test_json_pure_contracts.py::test_canonical_bytes_sort_keys_without_ascii_escape_or_unicode_normalization'
    probe = ast.parse((ROOT / canonical.split('::')[0]).read_text(encoding='utf8'))
    fn, = [n for n in probe.body if isinstance(n, ast.FunctionDef) and n.name == canonical.split('::')[1]]
    value = ast.literal_eval(fn.body[0].value)
    expected = fn.body[1].value.func.value.value
    require(list(value) != sorted(value) and not expected.isascii() and
            json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(',', ':')) == expected,
            'M16 canonical witness')

    def entry(i, node, control):
        return dict(id=i, mutant_ast=index[i]['mutant_ast'], diff_sha256=index[i]['diff_sha256'],
                    node=node, forced_control=control, credit=0, execution_authorized=False)
    batch = []
    for number, flag in [(50, 'sort_keys=None'), (55, 'omitted'), (57, 'ensure_ascii=True'), (59, 'sort_keys=False')]:
        i = 'agentic_systems._mcp.x__json_bytes__mutmut_' + str(number)
        plus = ''.join(s for s in cat[i]['diff'].splitlines()[3:] if s.startswith('+'))
        require(by_id[i]['scope'] == 'LINE_OBSERVED' and by_id[i]['measured_node'] == canonical
                and ('sort_keys' not in plus if flag == 'omitted' else flag in plus), 'M16 JSON target')
        batch.append(entry(i, canonical, 'exact UTF-8 byte mismatch: ' + flag))
    test = 'tests/mcp240/test_owner_two_waiters.py::test_close_after_dequeue_with_two_admitted_waiters'
    sources = set(M15_TESTS) | {'src/agentic_systems/_mcp.py'} | {
        'tests/mcp240/' + f + '.py' for f in ('test_json_pure_contracts', 'test_endpoint_public_contracts',
                                              'test_guard_semantic_boundaries', 'conftest', 'test_loopback')}
    return measures, dict(status='DRAFT', execution_authorized=False, retries=0, workers=1,
                          requires=['separate fresh isolation preflight', 'clean and forced controls',
                                    'human approval', 'unique reservation', 'individual XML and frame attribution'],
                          reject=['timeouts', 'infrastructure errors', 'unrelated failures'],
                          source_lf_sha256={n: sha((ROOT / n).read_bytes().replace(b'\r\n', b'\n')) for n in sources},
                          clean_xml={n: sha(files['certification/' + n]) for n in ('m15-close.xml', 'm16-clean.xml')},
                          owner_only=[entry(owner, test, 'second waiter admitted before close, both completed with closing error')],
                          json_only=batch)


M16_DIGESTS = {
    'm16-independent.csv': '886a502674f87430102129b7201df7a33676551828ed26d87e037e4d56be11b3',
    'm16-clean.xml': 'd693b239fc5a6a3b41973d9f993271adf2763a9ea11ab60cc1d7457e8d715b02',
    'm16-spans.json': 'b9615bfe369c13b37dfdabe48ee98202fe9e5ab010e5e0bbf19ab1aeb92f9397',
    'm16-targets.json': '17f04e6b97403505e9583de5dad4ac454aaf6a25557e7bd5d9216b8ed57e3a56',
    'm16-measurements.csv': 'ec6cb67b1e56f6ec94ece3564be55c5b5ec445a302e05e75872e6555acdebc66',
    'm16-selection.json': '85c030ae500a8b5c118d140242f6123a903fcb81bef6bb6d1ad057223a81a8fa',
}


def _validated_m16(directory, files, report):
    for name, digest in M16_DIGESTS.items():
        path = 'certification/' + name
        with (directory / path).open('rb') as stream:
            data = stream.read(6_000_001)
        require(len(data) <= 6_000_000, 'Oversize M16 evidence')
        if name == 'm16-clean.xml':
            data = re.sub(rb'hostname="[^"]*"', b'hostname="local"', data)
        require(sha(data) == digest, 'M16 evidence changed: ' + path)
        files[path] = data
    measures, draft = _resolve_m16(files)
    require(list(csv.DictReader(io.StringIO(files['certification/m16-measurements.csv'].decode()))) == measures
            and json.loads(files['certification/m16-selection.json']) == draft, 'M16 derivation drift')
    return dict(report, m16_clean=108, m16_peer=9, m16_authorized=0, release_ready=False)


def _control_m17(data, node, mode):
    xml = ET.fromstring(data)
    suite, = xml.iter('testsuite')
    case, = suite.iter('testcase')
    failure, = case.iter('failure')
    require(case.get('classname').replace('.', '/') + '.py::' + case.get('name') == node
            and all(suite.get(k) == n for k, n in dict(tests='1', failures='1', errors='0', skipped='0').items())
            and len(case) == 1, 'M17 control identity')
    body = failure.text or ''
    expected = {
        'second': ("match='^MCP client is closing$'", 'E   - M17 second waiter control', 'E   + MCP client is closing'),
        'order': ('assert bridge._json_bytes(value) == expected', "At index 2 diff: b'z' != b'a'"),
        'unicode': ('assert bridge._json_bytes(value) == expected', r"At index 50 diff: b'\\' != b'\xc3'"),
    }
    require(all(s in body for s in expected[mode]) and not any(s in body for s in
            ('TimeoutError', 'PermissionError', 'ConnectionError', 'deadline exceeded')), 'M17 control mismatch')


def _select_m17(candidates):
    # A deterministic greedy cover of observed lines, never a claim of detection.
    selected = {}
    while True:
        remaining = Counter(n for i, nodes in candidates.items() if i not in selected for n in nodes)
        if not remaining:
            return selected
        choice = min(remaining, key=lambda n: (-remaining[n], n))
        for i, nodes in candidates.items():
            if choice in nodes:
                selected.setdefault(i, choice)


def _resolve_m17(files):
    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf-8-sig')))))
    plan = json.loads(files['certification/m16-selection.json'])
    for mode in ('order', 'unicode', 'second'):
        node = plan['owner_only' if mode == 'second' else 'json_only'][0]['node']
        _control_m17(files['certification/m17-' + mode + '.xml'], node, mode)
    cat = _unique(json.loads(files['catalogue/catalogue.json'])['rows'])
    queue = {i: r for i, r in table('m15-queue.csv').items() if r['wave'] == 'FUNCTION'}
    spans = json.loads(files['certification/m16-spans.json'])
    fresh = json.loads(files['certification/m17-spans.json'])
    xml = ET.fromstring(files['certification/m17-clean.xml'])
    suite, = xml.iter('testsuite')
    tests = [x.get('classname').replace('.', '/') + '.py::' + x.get('name') for x in suite.iter('testcase')]
    require(len(tests) == len(fresh) == 4 and set(tests) == set(fresh) and not spans.keys() & fresh.keys()
            and suite.get('tests') == '4' and all(suite.get(k) == '0' for k in ('errors', 'skipped', 'failures'))
            and all(len(c) == 0 for c in suite.iter('testcase')), 'M17 new traces')
    spans.update(fresh)
    ci = {r['node']: r for r in csv.DictReader(io.StringIO(files['certification/m1-nodes.csv'].decode()))}
    hits = {}
    for n, trace in spans.items():
        ref = ci[n]
        require(ref['passes'] == '10' and ref['ci_file'] == ref['review_file']
                and _matches_git_test((ROOT / n.split('::')[0]).read_bytes(), ref['ci_file']), 'M17 source drift')
        for mod, qual, line, col, end, stop in trace:
            hits.setdefault((mod, line), set()).add(n)
    positions = _positions_m16(cat, queue)
    candidates = {}
    declarations = set()
    for i, (mod, lines) in positions.items():
        if any(s[1:].lstrip().startswith(('def ', 'async def '))
               for s in cat[i]['diff'].splitlines()[3:] if s.startswith('-')):
            declarations.add(i)
            continue
        candidates[i] = set.intersection(*(hits.get((mod, line), set()) for line in lines))
    selected = _select_m17(candidates)
    results = []
    for i, row in queue.items():
        n = selected.get(i, '')
        status = 'DECLARATION' if i in declarations else 'ALL_START_LINES' if n else 'NEEDS_TRACE'
        results.append(dict(id=i, diff_sha256=row['diff_sha256'], mutant_ast=row['mutant_ast'],
                            function_sha256=row['function_sha256'], target_lines=json.dumps(positions[i][1]),
                            original_node=row['candidate_node'], proposed_node=n, matching_nodes=str(len(candidates.get(i, ()))),
                            scope=status, test_sha256=ci[n]['ci_file'] if n else '',
                            trace=('M17' if n in fresh else 'M16') if n else '',
                            verdict='UNRESOLVED', credit='0', execution_authorized='NO'))
    prior = table('m16-measurements.csv')
    peers = table('m17-independent.csv')
    require(set(peers) == {i for i, r in prior.items() if r['scope'] != 'LINE_OBSERVED'}, 'M17 peer set')
    updated = []
    for i, r in prior.items():
        n = r['measured_node']
        scope = r['scope']
        if i in peers:
            p = peers[i]
            require(all(p[k] == r[k] for k in ('diff_sha256', 'mutant_ast', 'scope', 'measured_node', 'credit',
                                               'execution_authorized', 'verdict')) and p['reason'] and p['limit'],
                    'M17 peer identity')
            if n != p['proposed_node']:
                n = p['proposed_node']
                require(n in fresh and all(n in hits.get((cat[i]['module'].split('/')[-1], line), set())
                                           for line in json.loads(r['target_lines'])), 'M17 missing witness')
                scope = 'LINE_OBSERVED'
        updated.append(dict(id=i, diff_sha256=r['diff_sha256'], mutant_ast=r['mutant_ast'],
                            previous_node=r['measured_node'], proposed_node=n, scope=scope,
                            target_lines=r['target_lines'], test_sha256=ci[n]['ci_file'],
                            trace='M17' if n in fresh else 'M16', credit='0', verdict='UNRESOLVED',
                            execution_authorized='NO'))
    missing = {}
    for r in results:
        if not r['proposed_node']:
            i = r['id']
            key = (cat[i]['module'], r['function_sha256'], r['target_lines'])
            missing.setdefault(key, []).append(i)
    groups = [dict(module=m, function_sha256=f, lines=json.loads(lines), ids=sorted(ids))
              for (m, f, lines), ids in sorted(missing.items())]
    return results, updated, groups


M17_DIGESTS = {
    'm17-independent.csv': '8a4f8c5b10295cd3ef2ba9542f3a57584ad7f42a682421e1ed51855772899777',
    'm17-clean.xml': 'eac255aeb59fb9b11fc03a144194d6c72b594b40a2e530c03382af42ceb45f3b',
    'm17-spans.json': 'd311f0a7c0bb5af995412e193a3e9f3fdd8fee288906456721afddd5761addb1',
    'm17-order.xml': 'df423510019801345b38b549db1eb33fb0e24af2709d58ac67ab48671c3adcbc',
    'm17-unicode.xml': '6eac095e3ad2fa752e9b835c4e5628896b2866bbc9bfb3874f9267e308abb788',
    'm17-second.xml': 'e447eee7e63eba8f45f77d51424fecc4b58f2621babbf8a1c0af09994171732a',
    'm17-functions.csv': '0da3b6df1c3c65686c48d643a97b9af792cd3e60a0a82f3e3717d950e80a9b30',
    'm17-specific.csv': '75ed2c531769876e8367d5c036cdac42869c820382994017f9d2f17d1b8b4ca0',
    'm17-gaps.json': '8431ef5e868263b9f9e3327bfb677a99603b2351cd6454180a83bad96b495b4c',
}


def _validated_m17(directory, files, report):
    for name, digest in M17_DIGESTS.items():
        path = 'certification/' + name
        with (directory / path).open('rb') as stream:
            data = stream.read(6_000_001)
        require(len(data) <= 6_000_000, 'Oversize M17 evidence')
        if name.endswith('.xml'):
            data = re.sub(rb'hostname="[^"]*"', b'hostname="local"', data)
        require(sha(data) == digest, 'M17 evidence changed: ' + path)
        files[path] = data
    results, updated, groups = _resolve_m17(files)
    for name, expected in [('m17-functions.csv', results), ('m17-specific.csv', updated)]:
        supplied = list(csv.DictReader(io.StringIO(files['certification/' + name].decode())))
        require(supplied == expected, 'M17 mapping drift')
    require(json.loads(files['certification/m17-gaps.json']) == groups, 'M17 gap drift')
    return dict(report, m17_clean=4, m17_peer=26, m17_forced=3, m17_authorized=0, release_ready=False)


M18_PROBE = 'tests/mcp240/test_rejection_reasons_240.py'


def _cases_m18(data, count, failures=0):
    root = ET.fromstring(data)
    suite, = root.iter('testsuite')
    cases = list(suite.iter('testcase'))
    mapped = {c.get('classname').replace('.', '/') + '.py::' + c.get('name'): c for c in cases}
    require(len(mapped) == len(cases) == count and suite.get('tests') == str(count)
            and suite.get('failures') == str(failures) and len(list(root.iter('failure'))) == failures
            and all(suite.get(k) == '0' and not list(root.iter(t))
                    for k, t in [('errors', 'error'), ('skipped', 'skipped')]), 'M18 XML mismatch')
    return mapped


def _probes_m18(files):
    first = _cases_m18(files['certification/m18-reasons.xml'], 43, 1)
    fixed = _cases_m18(files['certification/m18-899.xml'], 1)
    last = M18_PROBE + '::test_rejection_reason[899]'
    require(set(fixed) == {last} and 'return_annotation_must_be_dict' in first[last].findtext('failure', ''),
            'M18 unexpected repair')
    first.update(fixed)
    origins = {}
    for node, case in first.items():
        prop, = case.iter('property')
        require(prop.get('name') == 'origin' and case.find('failure') is None, 'M18 rejection not clean')
        source, line = prop.get('value').split(':')
        require(node == M18_PROBE + '::test_rejection_reason[' + line + ']', 'M18 site mismatch')
        origins[source, int(line)] = node
    src = (ROOT / M18_PROBE).read_bytes().replace(b'\r\n', b'\n')
    old = src.replace(b"    if site == 899:\n        operation.__annotations__['return'] = dict\n", b'')
    require(sha(src) == '6864ecc56b5d888d24c818cdf4e37adf5c6e693dd7a2b77025d0fa183f519fe6'
            and sha(old) == '36f88a3e2414067761ca69148befa0c4727df81e74fc814b654cf7e9105a7655',
            'M18 test repair drift')
    return origins, sha(old), sha(src)


def _binding_m18(files):
    plan = json.loads(files['certification/m16-selection.json'])
    cases = _cases_m18(files['certification/m18-binding.xml'], 2)
    for group, name, count in [('owner_only', '_owner', '1'), ('json_only', '_json_bytes', '2')]:
        prop, = cases[plan[group][0]['node']].iter('property')
        require(prop.get('name') == name and prop.get('value') == count, 'M18 interceptor mismatch')


def _assertions_m18(src, name):
    fn, = [n for n in ast.parse(src).body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
           and n.name == name]
    checks = [x for x in ast.walk(fn) if isinstance(x, ast.Assert) or (
        isinstance(x, ast.Call) and isinstance(x.func, ast.Attribute) and x.func.attr == 'raises')]
    return ','.join(map(str, sorted({x.lineno for x in checks})))


def _resolve_m18(files):
    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf-8-sig')))))
    _binding_m18(files)
    origins, old, new = _probes_m18(files)
    cat = _unique(json.loads(files['catalogue/catalogue.json'])['rows'])
    prior = {**table('m17-specific.csv'), **table('m17-functions.csv')}
    peer = table('m18-independent.csv')
    require(set(peer) == {i for i, r in prior.items() if r['scope'] in ('DECLARATION', 'MULTILINE_ONLY')},
            'M18 peer set')
    targets = json.loads(files['certification/m18-targets.json'])
    traces = json.loads(files['certification/m18-spans.json'])
    require(set(targets.values()) == set(traces) == set(_cases_m18(files['certification/m18-clean.xml'], 14))
            and not any(set(traces) & json.loads(files['certification/m' + m + '-spans.json']).keys()
                        for m in ('16', '17')), 'M18 redundant traces')
    ci = {r['node']: r for r in csv.DictReader(io.StringIO(files['certification/m1-nodes.csv'].decode()))}
    snapshot = json.loads(files['certification/m18-ci-source.json'])
    json_ids = {x['id'] for x in json.loads(files['certification/m16-selection.json'])['json_only']}
    tests = {}
    rows = []
    for i, r in prior.items():
        line = json.loads(r['target_lines'])[0]
        mod = cat[i]['module'].split('/')[-1]
        node = r['proposed_node']
        stage = r['trace']
        digest = r['test_sha256']
        if r['scope'] == 'NEEDS_TRACE':
            if i in targets:
                node = targets[i]
                ref = ci[node]
                digest = ref['ci_file']
                stage = 'M18_CI'
                require(ref['passes'] == '10' and ref['ci_ast'] == ref['review_ast'], 'M18 CI identity')
                if line == 186:
                    require(any(s[0] == mod and s[2:5:2] == [185, 187] for s in traces[node]),
                            'M18 missing dialect span')
                    assessment = 'DIALECT_EXPRESSION'
                else:
                    require(any(s[0] == mod and s[2] == line for s in traces[node]), 'M18 missing raise site')
                    assessment = 'EXACT_REASON'
            else:
                node = origins[mod, line]
                digest = new if line == 899 else old
                stage = 'M18_REPAIR' if line == 899 else 'M18_LOCAL'
                assessment = 'EXACT_REASON'
        elif i in peer:
            p = peer[i]
            require(all(p[k] == r[k] for k in ('diff_sha256', 'mutant_ast', 'proposed_node', 'scope',
                                               'credit', 'execution_authorized', 'verdict'))
                    and p['assessment'] == 'STATIC_WITNESS' and p['limit'] and p['assertion'], 'M18 peer drift')
            assessment = 'STATIC_WITNESS'
        else:
            assessment = 'CHECK_REVIEW'
        path, name = node.split('::')
        if path not in tests:
            tests[path] = snapshot[path] if path in snapshot else (ROOT / path).read_text(encoding='utf8')
        src = tests[path]
        if stage == 'M18_LOCAL':
            src = src.replace("    if site == 899:\n        operation.__annotations__['return'] = dict\n", '')
        require(sha(src.encode()) == digest, 'M18 source mismatch ' + path)
        checks = _assertions_m18(src, name.split('[')[0])
        if i in peer:
            require(peer[i]['assertion'] in src, 'M18 peer assertion')
        if assessment == 'EXACT_REASON':
            reason = ast.parse((ROOT / cat[i]['module']).read_text(encoding='utf8').splitlines()[line-1].strip())
            message = reason.body[0].exc.args[0].value
            plus, = [s for s in cat[i]['diff'].splitlines()[3:] if s.startswith('+')]
            require('"' + message + '"' not in plus and (('assert error.value.args == (expected,)' in src
                    and node.endswith('-' + message + ']')) if i in targets else
                    ('assert caught.value.args == (message,)' in src and repr(message) in src)), 'M18 reason drift')
        if assessment == 'DIALECT_EXPRESSION':
            dialect = name.split('[')[1][:-1]
            plus, = [s for s in cat[i]['diff'].splitlines()[3:] if s.startswith('+')]
            require('"' + dialect + '"' not in plus and 'assert bridge._validate(schema, value) is None' in src,
                    'M18 draft witness')
        if assessment == 'CHECK_REVIEW' and not checks:
            assessment = 'INDIRECT_REVIEW'
        if i in json_ids:
            require('assert bridge._json_bytes(value) == expected' in src, 'M18 byte assertion')
            assessment = 'CONTROL_FAMILY'
        rows.append(dict(id=i, diff_sha256=r['diff_sha256'], mutant_ast=r['mutant_ast'],
                         node=node, test_sha256=digest, trace=stage, previous_scope=r['scope'],
                         target_lines=r['target_lines'], assertion_lines=checks, assessment=assessment,
                         credit='0', execution_authorized='NO', verdict='UNRESOLVED'))
    return rows


M18_DIGESTS = {
    'm18-899.xml': '849a6ecd7fb4c19006669c6d1efdc794e68b5e451e13c7646b98650dd368e2f0',
    'm18-binding.xml': 'c73f6d336a6466da888663b6c84d4ee57de3b684b3b5541997c0af5cd0101a55',
    'm18-ci-source.json': '6a18a3f50169830c04895a23b623286dd78f65c1adf567d5e872d4e5951df64b',
    'm18-clean.xml': 'fc5bed9d62246a08f01ba959f209e835d26b59e7529a0ed9bac38a36347fdbee',
    'm18-independent.csv': 'e42aca1a610920db7e62e67a6ff966b986797c552a685cbb3c5fca3cb94c797f',
    'm18-reasons.xml': '366a702fed0bab155482daaae6ba801d8c21407a200344b3716c3e575758647c',
    'm18-references.csv': 'ccc08864a9cfc2f47b0e3ce9155719df04a762ed1141b00e49cc9b91e8aca471',
    'm18-spans.json': 'a0fbd51bb7d73cf3e2321969c551c4bfe8e0339802884d7c5a8db7f3361f1794',
    'm18-targets.json': 'befb46828e796b2b9970a7682e980dc0c5fd2ade4d9a64d25c0ecbd6a154078a',
}


def _validated_m18(directory, files, report):
    for name, digest in M18_DIGESTS.items():
        path = 'certification/' + name
        with (directory / path).open('rb') as stream:
            data = stream.read(6_000_001)
        require(len(data) <= 6_000_000, 'Oversize M18 evidence')
        if name.endswith('.xml'):
            data = re.sub(rb'hostname="[^"]*"', b'hostname="local"', data)
        require(sha(data) == digest, 'M18 evidence changed: ' + path)
        files[path] = data
    rows = _resolve_m18(files)
    supplied = list(csv.DictReader(io.StringIO(files['certification/m18-references.csv'].decode())))
    require(supplied == rows and len(rows) == 626, 'M18 reference drift')
    return dict(report, m18_peer=19, m18_reasons=43, m18_binding=2, m18_authorized=0, release_ready=False)


M19_TESTS = {
    'tests/mcp240/test_internal_contracts_240.py': '77b9d10188bc2785eb1c0b32d18d483b83f9f479728e00ab2aac994cea464595',
    'tests/mcp240/test_session_reasons_240.py': 'c5b0f65d4de41ebb2aa8d2d8361b9dc4d898795174b461619b64618fef12468f',
    'tests/mcp240/test_internal_edges_240.py': '6284ca54cf343cec472f03918d76085120436019605eff99ad6f9b4dd426663f',
}
M19_INITIAL = 'c0a34c95c6b7c6dc7a9f9fb34eb1b85225197f6fe53ede04b97b623bb29bb11f'


def _controls_m19(files):
    first = _cases_m18(files['certification/m19-controls.xml'], 7, 1)
    repaired = _cases_m18(files['certification/m19-call.xml'], 1)
    core, session, edges = M19_TESTS
    last = core + '::test_explicit_call_contract'
    require(set(repaired) == {last} and "has no attribute '_guard'" in first[last].findtext('failure', ''),
            'M19 repair identity')
    first.update(repaired)
    result = {}
    for node, case in first.items():
        require(node.startswith(core + '::') and case.find('failure') is None, 'M19 failed control')
        result[node] = M19_INITIAL if node != last else M19_TESTS[core]
    for node in _cases_m18(files['certification/m19-edges.xml'], 5):
        require(node.startswith(edges + '::'), 'M19 edge source')
        result[node] = M19_TESTS[edges]
    for node, case in _cases_m18(files['certification/m19-session.xml'], 14).items():
        prop, = case.iter('property')
        line = node.split('[')[-1][:-1]
        require(node == session + '::test_internal_session_reason[' + line + ']'
                and prop.get('name') == 'origin' and prop.get('value') == '_mcp.py:' + line, 'M19 wrong origin')
        result[node] = M19_TESTS[session]
    return result


def _reviews_m19(files, prior):
    reviews = {}
    for batch in ('independent', 'session', 'guard', 'core'):
        data = files['certification/m19-' + batch + '.csv']
        for i, r in _unique(list(csv.DictReader(io.StringIO(data.decode('utf-8-sig'))))).items():
            require(i in prior and i not in reviews and r['assessment'] in
                    ('STATIC_WITNESS', 'NEEDS_PROBE', 'NEW_CLEAN_PROBE') and r['reason'] and r['limit']
                    and r['assertion'] and all(r[k] == prior[i][k] for k in
                    ('diff_sha256', 'mutant_ast', 'node', 'credit', 'execution_authorized', 'verdict')),
                    'M19 peer mismatch')
            reviews[i] = r
    require(set(reviews) == set(prior), 'M19 incomplete coverage')
    return reviews


def _resolve_m19(files):
    prior = _unique([r for r in csv.DictReader(io.StringIO(files['certification/m18-references.csv'].decode()))
                     if r['assessment'] == 'CHECK_REVIEW'])
    reviews = _reviews_m19(files, prior)
    controls = _controls_m19(files)
    core, session, edges = M19_TESTS
    sources = {path: (ROOT / path).read_text(encoding='utf8') for path in M19_TESTS}
    require(all(sha(sources[path].encode()) == digest for path, digest in M19_TESTS.items()), 'M19 test drift')
    initial = sources[core].replace("    client._guard = SimpleNamespace(authorized=set())\n", '')
    require(sha(initial.encode()) == M19_INITIAL, 'M19 repair drift')
    sources.update(json.loads(files['certification/m18-ci-source.json']))
    ci = {r['node']: r for r in csv.DictReader(io.StringIO(files['certification/m1-nodes.csv'].decode()))}
    alt = json.loads(files['certification/m19-alt.json'])
    traces = json.loads(files['certification/m19-spans.json'])
    earlier = json.loads(files['certification/m18-spans.json'])
    require(set(traces) == set(_cases_m18(files['certification/m19-clean.xml'], 13))
            and set(traces) == set(alt.values()) - set(earlier) and set(alt) <= set(prior)
            and all(not set(traces).intersection(json.loads(files['certification/m' + n + '-spans.json']))
                    for n in ('16', '17')), 'M19 alternative coverage')
    traces.update(earlier)
    edge_tests = {line: edges + '::test_' + fn for fn, lines in [
        ('initial_grants_and_session', [445, 446, 447, 249]), ('observe_pending_close', [416, 419, 432]),
        ('encoded_response_rejected_before_body', [285]), ('exact_partial_event_budget', [404]),
        ('manager_explicit_limits', [950, 951, 952, 967])] for line in lines}
    rows = []
    for i, r in prior.items():
        review = reviews[i]
        node = review.get('probe', r['node'])
        route = review['assessment']
        line = json.loads(r['target_lines'])[0]
        if i in alt:
            node = alt[i]
            require(route == 'NEEDS_PROBE' and ci[node]['passes'] == '10' and
                    any(s[0] == '_mcp.py' and s[2] == line for s in traces[node]), 'M19 alternative site')
            route = 'ALTERNATIVE_TRACE'
        elif route == 'NEEDS_PROBE' and line in edge_tests:
            node, route = edge_tests[line], 'EDGE_CONTROL'
        elif route == 'NEEDS_PROBE' and 'ǁ_SessionTransportǁ' in i:
            candidate = session + '::test_internal_session_reason[' + str(line) + ']'
            if candidate in controls:
                node, route = candidate, 'SESSION_REASON'
        path, name = node.split('::')
        if path not in sources:
            sources[path] = (ROOT / path).read_text(encoding='utf8')
        digest = ci[node]['ci_file'] if i in alt else controls.get(node, r['test_sha256'])
        src = initial if digest == M19_INITIAL else sources[path]
        require(sha(src.encode()) == digest and (node in controls or i in alt or node == r['node']),
                'M19 proof identity')
        if route in ('STATIC_WITNESS', 'NEW_CLEAN_PROBE', 'NEEDS_PROBE'):
            require(review['assertion'] in src, 'M19 missing observation')
        checks = _assertions_m18(src, name.split('[')[0])
        rows.append(dict(id=i, diff_sha256=r['diff_sha256'], mutant_ast=r['mutant_ast'], old_node=r['node'],
                         node=node, test_sha256=digest, target_lines=r['target_lines'], assertion_lines=checks,
                         initial_review=review['assessment'], route=route, credit='0', verdict='UNRESOLVED',
                         execution_authorized='NO'))
    require(set(controls) <= {r['node'] for r in rows}, 'M19 unused controls')
    return rows


def _pilots_m19(files):
    plan = json.loads(files['certification/m16-selection.json'])
    require(plan['execution_authorized'] is False and plan['workers'] == 1 and plan['retries'] == 0,
            'M19 pilot authority')
    batches = []
    for name, ids in [('owner_only', [89]), ('json_only', [50, 55, 57, 59])]:
        selected = plan[name]
        prefix = 'agentic_systems._mcp.' + ('xǁ_Clientǁ_owner' if name == 'owner_only' else 'x__json_bytes')
        require([r['id'] for r in selected] == [prefix + '__mutmut_' + str(n) for n in ids]
                and all(r['execution_authorized'] is False and r['credit'] == 0 for r in selected),
                'M19 pilot scope')
        assignments = {}
        for row in selected:
            n = row['id'].split('_')[-1]
            kind = {'89': 'second', '57': 'unicode'}.get(n, 'order')
            assignments[row['id']] = dict(control=kind, xml_sha256=sha(files['certification/m17-' + kind + '.xml']),
                                          node=row['node'], diff_sha256=row['diff_sha256'], mutant_ast=row['mutant_ast'])
        batches.append(dict(batch=name, cases=assignments, workers=1, retries=0, preflight=None, reservation=None,
                            human_approval=None, execution_authorized=False))
    return dict(base=BASE, status='DRAFT', execution_authorized=False, batches=batches,
                binding_sha256=sha(files['certification/m18-binding.xml']), clean_xml=plan['clean_xml'],
                source_lf_sha256=plan['source_lf_sha256'], requires=plan['requires'] + [
                    'fresh isolated binding and forced observations', 'one exact active variant per process',
                    'source, test and generated code identity', 'call phase reached and original restored'],
                reject=plan['reject'] + ['setup failure', 'unverified active variant', 'duplicate attempt'])


M19_DIGESTS = {
    'm19-alt.json': 'd1a5edeb3c6d6f0b5909e2c432c2da39879092aa983846d6512bd1e3c63bf6a3',
    'm19-call.xml': 'bd646925817b1bcd15b767473eba2c75b021313df5790ea91c05562cb683d37f',
    'm19-clean.xml': '6d5ce3a942d918f06c6dc657cbccf4c152d6533d5cffd6d74aeff52c3161be18',
    'm19-controls.xml': '9a6ece0a77a564dbccd1f334ba60d7709539d1de7317a84995b1a4ccade165e4',
    'm19-core.csv': 'a07c0f96678b38ac2b8dde6d12e7181ee280c6c40c27dac7169a6b1ad92651fd',
    'm19-edges.xml': 'b27a441bdadc69168e8bd54ed14a377531d8b9e13a55e45d747c362caaace78b',
    'm19-guard.csv': '7a0812739fbc59f359c829013e5905578065aee97bbcdaa10196bf0e17488802',
    'm19-independent.csv': '5fbc87f688050a9ae8ff5dd5c15a4c207d3cb849ff615caa208cf845a4468c49',
    'm19-pilots.json': '82d2412c26a273166d7f4c8d69a0232dd9015207071f688eb7776f081010aa6f',
    'm19-references.csv': 'e5616fb4171fb17c85def01e2127083f04a5b3e9ecc545b7dcba328bd80e0164',
    'm19-session.csv': '23e1c1b7d4ec7b5ed2273d0464954d2630cc00e7812dc2716910cc65d99cf2f4',
    'm19-session.xml': '27dd1207816468079f09f142e5a068e14ff9d58e3465ab55f328c08dbe15b071',
    'm19-spans.json': 'bd62b8a4a156817f58b80cd2d5cd2fbe2eb67540662f3ac4e6bf7d0e64b058fd',
}


def _validated_m19(directory, files, report):
    for name, digest in M19_DIGESTS.items():
        path = 'certification/' + name
        with (directory / path).open('rb') as stream:
            data = stream.read(6_000_001)
        require(len(data) <= 6_000_000, 'Oversize M19 evidence')
        if name.endswith('.xml'):
            data = re.sub(rb'hostname="[^"]*"', b'hostname="local"', data)
        require(sha(data) == digest, 'M19 evidence changed: ' + path)
        files[path] = data
    rows = _resolve_m19(files)
    supplied = list(csv.DictReader(io.StringIO(files['certification/m19-references.csv'].decode())))
    require(supplied == rows and len(rows) == 418, 'M19 reference drift')
    require(json.loads(files['certification/m19-pilots.json']) == _pilots_m19(files), 'M19 pilot drift')
    return dict(report, m19_reviewed=len(rows), m19_authorized=0, release_ready=False)


M20_CONTEXT = 'tests/mcp240/test_context_resource_240.py'
M20_OWNER = 'tests/mcp240/test_owner_completion_240.py'
M20_TESTS = {
    M20_CONTEXT: '60083e7a13ebac0748329fc5479796952915351b076fb4c912dfc6560f74d457',
    M20_OWNER: 'a513f687566ece1f67ff6e369a656dfa8605a95556b40b38ee9a6f9d5cc6a627',
}
M20_NODE = M20_OWNER + '::test_owner_finishes_both_before_return'


def _owner_m20(clean, forced):
    require(set(_cases_m18(clean, 1)) == {M20_NODE}, 'M20 unexpected clean owner')
    cases = _cases_m18(forced, 1, 1)
    require(set(cases) == {M20_NODE}, 'M20 unexpected forced owner')
    failure, = cases[M20_NODE].iter('failure')
    message = 'owner returned with second admitted waiter unresolved'
    body = failure.text or ''
    require(failure.get('message') == 'AssertionError: ' + message and
            'in check_snapshot' in body and 'in force' in body and
            "original(('returned', (True, False), (False, False)))" in body and
            not any(token in body for token in ('TimeoutError', 'queue.Empty', 'PermissionError')),
            'M20 missing forced return signal')


def _http_m20(item):
    before, after = item['baseline'], item['comparison']
    field = item['field']
    if field == 'method':
        require(before == after and before['method'] == 'DELETE', 'M20 method domain')
        return 'SCOPED_ARGUMENT'
    require(field in ('mcp-session-id', 'mcp-protocol-version', 'content-type') and
            before.keys() == after.keys() and {k for k in before if before[k] != after[k]} == {'raw_hex'},
            'M20 normalized fields changed')
    left, right = before['raw_hex'], after['raw_hex']
    changes = [(a, b) for a, b in zip(left, right) if a != b]
    require(len(left) == len(right) and len(changes) == 1, 'M20 raw headers')
    a, b = changes[0]
    require(a[0] == field.encode().hex() and b[0] == field.upper().encode().hex() and a[1] == b[1],
            'M20 raw header mismatch')
    return 'DISTINCT_EFFECT'


def _resolve_m20(files):
    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf-8-sig')))))
    for path, digest in M20_TESTS.items():
        require(_matches_git_test((ROOT / path).read_bytes(), digest), 'M20 source drift')
    clean = files['certification/m20-owner.xml']
    forced = files['certification/m20-forced.xml']
    _owner_m20(clean, forced)
    tests = _cases_m18(files['certification/m20-controls.xml'], 2)
    context = M20_CONTEXT + '::test_context_reaches_transport_function'
    resource = M20_CONTEXT + '::test_missing_resource_params_reach_uri_validation'
    require(set(tests) == {context, resource}, 'M20 control identities')
    m19 = table('m19-references.csv')
    pending = {i: r for i, r in m19.items() if r['route'] == 'NEEDS_PROBE'}
    doctor = table('m20-doctor.csv')
    http = table('m20-http.csv')
    observation = json.loads(files['certification/m20-http.json'])
    require(observation['httpx'] == '0.29.0' and observation['network'] == 'denied' and
            observation['m19_sha256'] == sha(files['certification/m19-references.csv']) and
            set(observation['observations']) == set(http) and len(http) == 6, 'M20 HTTP evidence')
    probes = {'agentic_systems._tools.x_transport_tool__mutmut_2': context}
    for ordinal in (146, 148):
        probes['agentic_systems._mcp.xǁ_GuardTransportǁhandle_async_request__mutmut_' + str(ordinal)] = resource
    domains = {'agentic_systems._doctor.x_report__mutmut_3': 'DISTINCT_EFFECT',
               'agentic_systems._doctor.x_report__mutmut_4': 'SCOPED_ARGUMENT'}
    require(set(domains) == set(doctor) and set(pending) == set(probes) | set(http) | set(doctor)
            and len(pending) == 11, 'M20 missing or duplicate cases')
    for i, item in observation['observations'].items():
        domains[i] = _http_m20(item)
        require(item['assessment'] == domains[i], 'M20 HTTP label')
    for i, item in {**doctor, **http}.items():
        require(item['assessment'] == domains[i] and item['reason'] and item['limit'] and
                all(item[k] == pending[i][k] for k in ('diff_sha256', 'mutant_ast', 'credit',
                                                       'execution_authorized', 'verdict')), 'M20 review drift')
    plan = json.loads(files['certification/m19-pilots.json'])
    batch, other = plan['batches']
    owner, = batch['cases'].values()
    owner.update(previous_node=owner['node'], node=M20_NODE, control='early_return_observation',
                 xml_sha256=sha(forced), clean_sha256=sha(clean), fresh_binding_required=True)
    plan['source_lf_sha256'][M20_OWNER] = M20_TESTS[M20_OWNER]
    plan['historical_binding_sha256'] = plan.pop('binding_sha256')
    plan['source_raw_sha256'] = sha((ROOT / MODULE).read_bytes())
    require(plan['source_raw_sha256'] == '4c9a2beb645be996c4463a5923d7b804c6f3adca232357959ebc67a4856f769a',
            'M20 raw SDK bytes')
    plan['reject'] += ['absence of progress', 'cancelled waiter', 'owner exception', 'synthetic observation in pilot']
    register = table('m15-register.csv')
    queue = table('m15-queue.csv')
    index = table('m11-index.csv')
    m18 = table('m18-references.csv')
    selected = {i: b['batch'] for b in (batch, other) for i in b['cases']}
    require(len(selected) == 5 and len(register) == 3101 and set(index) == set(register)
            and set(m18) == {i for i, r in queue.items() if r['wave'] in ('SPECIFIC', 'FUNCTION')},
            'M20 partition')
    result = []
    for i, row in register.items():
        route = queue[i]['wave'] if i in queue else row['technical_result']
        ref = m19.get(i, m18.get(i))
        node = ref['node'] if ref else row['node']
        digest = ref['test_sha256'] if ref else row['test_sha256']
        evidence = row['technical_result']
        if ref:
            evidence = ref.get('route', ref.get('assessment'))
        if i in domains:
            evidence = domains[i]
        if i in probes:
            node, digest = probes[i], M20_TESTS[M20_CONTEXT]
            evidence = 'CONTEXT_IDENTITY' if node == context else 'INTERNAL_CAUSE'
        if i in selected:
            route = selected[i]
            candidate = (batch if route == 'owner_only' else other)['cases'][i]
            require(candidate['mutant_ast'] == index[i]['mutant_ast'] and candidate['diff_sha256'] == row['diff_sha256'],
                    'M20 pilot identity drift')
            node = candidate['node']
            digest = plan['source_lf_sha256'][node.split('::')[0]]
        result.append(dict(id=i, diff_sha256=row['diff_sha256'], mutant_ast=index[i]['mutant_ast'],
                           route=route, evidence=evidence, technical_result=row['technical_result'],
                           historical_run=row['run'], historical_xml=row['xml_sha256'], node=node, test_sha256=digest,
                           verdict='UNRESOLVED', credit='0', execution_authorized='NO'))
    return result, plan


def _recover_m20(files, rows):
    cat = _unique(json.loads(files['catalogue/catalogue.json'])['rows'])
    recovery = {r['id']: r for r in rows if r['route'] == 'RECOVER'}
    positions = _positions_m16(cat, recovery)
    ci = {r['node']: r for r in csv.DictReader(io.StringIO(files['certification/m1-nodes.csv'].decode()))}
    stage = {}
    hits = {}
    for m in (16, 17, 18, 19):
        for node, spans in json.loads(files[f'certification/m{m}-spans.json']).items():
            require(node not in stage and ci[node]['passes'] == '10', 'M20 repeated trace')
            stage[node] = str(m)
            for module, _, line, col, end, stop in spans:
                hits.setdefault((module, line), set()).add(node)
    require(len(stage) == 139 and len(recovery) == 1851, 'M20 trace universe')
    candidates = {}
    declarations = set()
    for i, (mod, lines) in positions.items():
        if any(s[1:].lstrip().startswith(('def ', 'async def ', '@'))
               for s in cat[i]['diff'].splitlines()[3:] if s.startswith('-')):
            declarations.add(i)
        else:
            candidates[i] = set.intersection(*(hits.get((mod, line), set()) for line in lines))
    picked = _select_m17(candidates)
    out = []
    for i, row in recovery.items():
        node = picked.get(i, '')
        state = 'DECLARATION' if i in declarations else 'TRACE_CANDIDATE' if node else 'NO_FULL_TRACE'
        out.append(dict(id=i, module=cat[i]['module'], function_sha256=cat[i]['original_function_AST_sha256'],
                        diff_sha256=row['diff_sha256'], mutant_ast=row['mutant_ast'],
                        lines=json.dumps(positions[i][1]), status=state, candidates=str(len(candidates.get(i, ()))),
                        node=node, test_sha256=ci[node]['ci_file'] if node else '', stage=stage.get(node, ''),
                        credit='0', execution_authorized='NO', verdict='UNRESOLVED'))
    return out


M20_DIGESTS = {
    'm20-controls.xml': 'e96544f82d23f33ca4689b7ecb39870512e087d9596ac865f22478e364d02d46',
    'm20-doctor.csv': '6f861a5817f1e34c147d716ef6e6cd38fe09bfbfee85d8d79ce5c39da9ff7a14',
    'm20-forced.xml': '7fe45483320bd9b2b691a1197bcb71a0712342d94ae1e6c0fd2db45d81a4f706',
    'm20-http.csv': 'd8e4e663d2d8b5c7fef362e3042b1b4e4bd58fea52475f8289a50a3c46744636',
    'm20-http.json': '6f5a33b0190ced9ebebba0539cff6ab2caba4ea7cd758a7d8cc74536913c301f',
    'm20-http.py': 'e0002b2e01db224e13d4046e0639ac4bbe3cffee01d059c1e95a56462cad00f4',
    'm20-owner.xml': '586b9b28362c0937cd6ee7c01ba2e567aa9c02409ecb1caa0960cc5dc5de501f',
    'm20-pilots.json': '4f32de27237117743ee434201c50173f6446d550933ca408f8d74783718fdfed',
    'm20-recovery.csv': 'a2185a696b955e7b702caf29c576d2e444cb708b5cc9e6864bfde175fd021310',
    'm20-register.csv': '8646d1158f83957cbd1be7a76f46802bc1d4b337e9dcd13d8523f2ef5ec863e9',
}


def _validated_m20(directory, files, report):
    for name, digest in M20_DIGESTS.items():
        path = 'certification/' + name
        with (directory / path).open('rb') as stream:
            data = stream.read(6_000_001)
        require(len(data) <= 6_000_000, 'Oversize M20 evidence')
        if name.endswith('.xml'):
            data = re.sub(rb'hostname="[^"]*"', b'hostname="local"', data)
        require(sha(data) == digest, 'M20 evidence changed: ' + path)
        files[path] = data
    rows, plan = _resolve_m20(files)
    recovery = _recover_m20(files, rows)
    for name, expected in [('m20-register.csv', rows), ('m20-recovery.csv', recovery)]:
        supplied = list(csv.DictReader(io.StringIO(files['certification/' + name].decode())))
        require(supplied == expected, 'M20 ledger drift')
    require(json.loads(files['certification/m20-pilots.json']) == plan, 'M20 pilot drift')
    return dict(report, m20_reviewed=11, m20_authorized=0, release_ready=False)


M21_PROBE = 'tests/mcp240/test_trace_gaps_240.py'
M21_FIRST = '513d00a4b03ad09728add9e357f908514649dd21c1003eb5efbd2a376b3e3279'
M21_FIXED = '2ebb964dbcfbf5b08c351c904bc0a6e7a9d884f6f9219b0f48b48e25eaa62d14'


def _probes_m21(files):
    first = _cases_m18(files['certification/m21-controls.xml'], 8, 1)
    repaired = _cases_m18(files['certification/m21-repair.xml'], 1)
    target = M21_PROBE + '::test_invalid_single_input_contract'
    require(set(repaired) == {target} and 'in decorate' in first[target].findtext('failure', '')
            and 'single-parameter Tool' in first[target].findtext('failure', ''), 'M21 invalid setup repair')
    first.update(repaired)
    current = (ROOT / M21_PROBE).read_text(encoding='utf8')
    old = current.replace('    def invalid(payload: str)', '    @toolkit.tool(input_schema=Payload)\n    def invalid(payload: str)')
    old = old.replace('toolkit.tool(invalid, input_schema=Payload)', 'invalid._to_engine()')
    require(sha(current.encode()) == M21_FIXED and sha(old.encode()) == M21_FIRST, 'M21 fixture drift')
    return {n: M21_FIXED if n == target else M21_FIRST for n in first}


def _resolve_m21(files):
    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name].decode('utf-8-sig')))))
    rec = table('m20-recovery.csv')
    reviewed = table('m21-independent.csv')
    gaps = table('m21-gaps.csv')
    require(set(reviewed) == {i for i, r in rec.items() if r['status'] == 'TRACE_CANDIDATE'}
            and set(gaps) == set(rec) - set(reviewed), 'M21 cohort drift')
    controls = _probes_m21(files)
    origin, old, fixed = _probes_m18(files)
    ci = {r['node']: r for r in csv.DictReader(io.StringIO(files['certification/m1-nodes.csv'].decode()))}
    trace = json.loads(files['certification/m21-spans.json'])
    targets = json.loads(files['certification/m21-targets.json'])
    require(len(targets) == 23 and set(targets) == set(trace) ==
            set(_cases_m18(files['certification/m21-clean.xml'], 23)) ==
            {x['node'] for x in gaps.values() if x['node']}, 'M21 missing trace')
    prior = {n for m in (16, 17, 18, 19) for n in json.loads(files[f'certification/m{m}-spans.json'])}
    require(not prior.intersection(trace) and len(prior) == 139, 'M21 repeated probes')
    for n in targets:
        require(ci[n]['passes'] == '10' and ci[n]['ci_file'] == ci[n]['review_file'] and
                _matches_git_test((ROOT / n.split('::')[0]).read_bytes(), ci[n]['ci_file']), 'M21 changed source')
    fixtures = {
        (138, 19): 'nested_resource_rejection[api_key]', (138, 20): 'nested_resource_rejection[api_key]',
        (138, 21): 'nested_resource_rejection[password]', (138, 22): 'nested_resource_rejection[password]',
        (469, 38): 'guard_forbidden_header[last-event-id]', (469, 40): 'guard_forbidden_header[mcp-session-id]',
    }
    extra = {962: 'server_explicit_rejection', 964: 'server_explicit_rejection',
             191: 'skill_and_direct_tool', 145: 'skill_and_direct_tool', 124: 'skill_and_direct_tool',
             89: 'invalid_single_input_contract', 149: 'default_dialect_rejects_legacy'}
    rows = []
    for i, ref in rec.items():
        r = reviewed[i] if i in reviewed else gaps[i]
        require(all(ref[k] == r[k] for k in ('diff_sha256', 'mutant_ast', 'credit', 'execution_authorized', 'verdict'))
                and r['reason'] and r['limit'], 'M21 review identity')
        n = r['node']
        lines = json.loads(ref['lines'])
        mod, line = ref['module'].split('/')[-1], lines[0]
        if i in reviewed:
            require(all(r[k] == ref[k] for k in ('node', 'module', 'function_sha256', 'lines', 'stage', 'test_sha256'))
                    and r['has_check'] == 'YES' and r['ci_clean_xml'] == ('11' if n.startswith('tests/mcp240/') else '10'), 'M21 peer evidence')
            route, digest = r['assessment'], ref['test_sha256']
        elif r['assessment'] == 'REUSE_ORIGIN':
            n = origin[mod, line]
            route, digest = 'M18_ORIGIN', fixed if line == 899 else old
        elif not n or line == 149:
            probe = fixtures.get((line, int(i.rsplit('_', 1)[1])), extra.get(line))
            n = M21_PROBE + '::test_' + probe
            route, digest = 'NEW_CONTROL', controls[n]
        else:
            hits = {s[2] for s in trace[n] if s[0] == mod}
            if set(lines) <= hits:
                route = 'LINE_TRACE'
            elif line == 975:
                n, = [name for name in prior if 'test_public_default_and_private_constructor_default' in name]
                route = 'DEFAULT_REFERENCE'
            else:
                require(any(s[0] == mod and s[2] <= line <= s[4] and s[4]-s[2] <= 7 for s in trace[n]),
                        'M21 no statement')
                route = 'STATEMENT_ONLY'
            digest = ci[n]['ci_file']
        rows.append(dict(id=i, diff_sha256=ref['diff_sha256'], mutant_ast=ref['mutant_ast'], node=n,
                         test_sha256=digest, lines=ref['lines'], module=ref['module'], route=route,
                         credit='0', execution_authorized='NO', verdict='UNRESOLVED'))
    require(set(controls) <= {x['node'] for x in rows}, 'M21 unused controls')
    return rows


M21_DIGESTS = {
    'certification/m21-clean.xml': '32fc7b23d46a1fc600e7f3a11be72c2dabb9b558f418c19a3cca48b359ae63a3',
    'certification/m21-controls.xml': '3d59699425eb466b73ae699e1cfbb3e8aae3687512c50a81f5a5ec84b9d691be',
    'certification/m21-gaps.csv': 'c103b519f0d9f6ffba661f7bce858a1bb82cc59c251f9310f003664e3045a123',
    'certification/m21-independent.csv': '7ddb64306db66addefb022a55151e36790cf3529b067255be40f324d4d3a422d',
    'certification/m21-references.csv': '3984bcd8eef3e38fe25e92acc6ae2bb8faa206d2f5719c6463a9dfc6be5b96ec',
    'certification/m21-repair.xml': 'f4ec037d0236a5b5a9891e730b3ef58715cc28c8808e764adaf0ba9dec69ffd1',
    'certification/m21-spans.json': 'b533bacdf1a96f17be5acc27383124de759affad06ea723332cab041873a90e3',
    'certification/m21-stage.json': 'a74967b47950f9c8ff843721c326b58f24a820a91d1e288647bc68a6411797ba',
    'certification/m21-targets.json': '5598650dd4313196fc9564e96e27ca59523931412caa6be41d3eab8681b78380',
    'gh-preflight-21-json/artifacts.json': 'f6df2ce6a641c91e759ad0db131256ead1827f45d17c2665f8195ec0713d5f22',
    'gh-preflight-21-json/evidence.zip': '3e82bba5500a9514e5fc7aa172f2e88773f4e07d92ae3d497d7c067945cdd4cb',
    'gh-preflight-21-json/run.json': '2d602f5e7c53bdc02f68a34cd589c620c6c72c10988c579d339f451088e27e17',
    'gh-preflight-21-json/steps.json': 'fe928bc64cf8da828e398655fa5a518e8c1b191e73eeda9ec8ab6cd73037dfe0',
    'gh-preflight-21-owner/artifacts.json': 'f79d2a9fd3c6210c4b5edf4252b2d13bdd7f0f04fe650331e6aba1b91c80c522',
    'gh-preflight-21-owner/evidence.zip': '3cbb64fa87287d66d7ff9b054f320b54cf500ae579b0f6c081e806f780d41921',
    'gh-preflight-21-owner/run.json': '53d16107b59c03bcf90d9ed026c2571dd085a550058f526a9c54a5dac888bfb2',
    'gh-preflight-21-owner/steps.json': '3806afbfb3b2eb0292c52b3713f931d541a202c2dc29d28c9160e59c4eb09735',
    'repair21/.github/workflows/mcp-preflight-only.yml': 'ab22c23a0713c80054a848c54a9b5d82c2876082948f641b94d5197abe3c19cb',
    'repair21/quality/mcp-isolation-binding.json': '73f602d0348f945a539366e1100eeacc0028b916af5f61777af3878b32690280',
    'repair21/scripts/mcp_focal_worker.py': '3c21631cd48cbfbf81a3c3f2f8416c5e47d8df208a5a9c39e001a25f0f0779c3',
    'repair21/tests/mcp240/test_owner_completion_240.py': '89d9e9b374c765e6fa62c21da6148fba00a18409be8d3a694d5a600bfb4ad02b',
    'stage21/json_only/.github/workflows/mcp-preflight-only.yml': '889be4dffa9d7f02bec742fd95ae15f11de2eef16a535d33422e882932c41d3b',
    'stage21/json_only/quality/mcp-focal4-reference.json': 'fe3bbb75ec5d05cded9277358985e96e4c1a98f9906f8555a3046afc341ec076',
    'stage21/json_only/quality/mcp-isolation-binding.json': '7e16b2bab16f0292f400c22096e6b04d7a4910f1723362204e0c70921255b389',
    'stage21/json_only/scripts/mcp_focal_approval.py': 'c89269548b4815a371c40c8876154334b3268e4d2112f7222dda7af5f68f7e50',
    'stage21/json_only/scripts/mcp_focal_catalogue.py': 'a5b35567ba0b4b8175e07a5583d63bbae4601b3177c02e2d8c03cddaa1d61982',
    'stage21/json_only/scripts/mcp_focal_parent.py': 'ad5d6b11041a29e6a763de198fe04e696aa68bcffc39fd282632e1426c3b724b',
    'stage21/json_only/scripts/mcp_focal_worker.py': 'e49db0b3882f8c528b8274743e101d386371e4afa833dab9d7b4c1b6c812094c',
    'stage21/json_only/scripts/mcp_isolation_prepare.py': 'e2dfe5371026d4adb4c08f1c6f9f7e5eccb21e2cd08b2f1e37df745ecfbda56d',
    'stage21/json_only/tests/mcp240/test_endpoint_public_contracts.py': 'fcb6f3bccd46fdf18f8476725d9987b8e0a78a60aeb7df86dba78d445d151ea7',
    'stage21/json_only/tests/mcp240/test_json_pure_contracts.py': 'cdeb1906199db20a6cad46455f9984b52b77e8fabbf4a24decd86ccc2fc855d3',
    'stage21/owner_only/.github/workflows/mcp-preflight-only.yml': '7f8394df993389d20eb1f40a1008a9f41082b9d9e3d630a0b3ca4c17d8fd0003',
    'stage21/owner_only/quality/mcp-focal4-reference.json': 'fdfae8736cf474838f1847ad616750d30d2eb78fdb677c548256190e2afc7739',
    'stage21/owner_only/quality/mcp-isolation-binding.json': '86bf502b5e2872d722c76e197ffa84f30c45cb93e4281fc572de0e9e228ebe0e',
    'stage21/owner_only/scripts/mcp_focal_approval.py': 'c5eec0f8704133439a57212a7ff5310adf0c821c2991976267e97627259a0dfb',
    'stage21/owner_only/scripts/mcp_focal_catalogue.py': '746bb1c8482121ffc6c882ac793a28bd2e5cc8ee81e0bcba3a5a9021323c3098',
    'stage21/owner_only/scripts/mcp_focal_parent.py': '7630d6917a07514e01d212cb6785de8a3f7f7a26396b951dfbc9b68585f60328',
    'stage21/owner_only/scripts/mcp_focal_worker.py': '465fd86f6f28777e1e81d18cf335124942677554b45562ff4535c28415e9b14c',
    'stage21/owner_only/scripts/mcp_isolation_prepare.py': '10e8f71d467f98febb418c23a54a7ee5c4a1f56469870d2bd0e4884f9a23b9ad',
    'stage21/owner_only/tests/mcp240/test_owner_completion_240.py': '344468b0a5bbb48b43381e2a365b191a94eb83501b9f2ac5a060e347ad3f691d',
}


def _preflight_m21(files, kind, *, stage_number=21):
    require(stage_number in (21, 22), 'Unknown preflight stage')
    stage = json.loads(files[f'certification/m{stage_number}-stage.json'])
    key = kind + '_only'
    batch = stage['batches'][key]
    prefix = f'gh-preflight-{stage_number}-' + kind + '/'
    run = json.loads(files[prefix + 'run.json'])
    require(stage['plan_sha256'] == sha(files['certification/m20-pilots.json']) and
            stage['pilot_enabled'] is False and stage['execution_authorized'] is False and
            run['run_attempt'] == 1 and run['event'] == 'push' and run['status'] == 'completed' and
            run['head_branch'] == batch['branch'] and run['path'] == '.github/workflows/mcp-preflight-only.yml',
            f'M{stage_number} branch identity')
    steps = json.loads(files[prefix + 'steps.json'])
    require(any(s['name'].startswith('Remove and verify absence') and s['conclusion'] == 'success'
                for s in steps), f'M{stage_number} cleanup')
    artifact, = json.loads(files[prefix + 'artifacts.json'])
    data = files[prefix + 'evidence.zip']
    require(artifact['digest'] == 'sha256:' + sha(data) and len(data) == artifact['size_in_bytes'], f'M{stage_number} artifact')
    members = _members(data)
    records = members['junit-records.json']
    node, = set(batch['tests'].values())
    ok = run['conclusion'] == 'success'
    require([x['phase'] for x in records] == (['clean', 'forced'] if ok else ['clean']), f'M{stage_number} preflight phases')
    for item in records:
        forced = item['phase'] == 'forced'
        xml = base64.b64decode(item['xml_base64'], validate=True)
        require(len(xml) <= 4194304 and b'<!DOCTYPE' not in xml and b'<!ENTITY' not in xml and
                item['module'] == '_mcp' and item['raw_exit'] == int(forced) and
                item['offline_profile'] == 'urllib3-2.8.1-offline-no-ipv6-probe' and
                item['observer_invalid'] is False and item['dispatch_origin'] == [] and
                item['marker'] == ('fail' if forced else '') and set(_cases_m18(xml, 1, int(forced))) == {node},
                f'M{stage_number} unexpected isolated observation')
        if not forced:
            require(item['forced_origin'] == [], f'M{stage_number} baseline contamination')
        if ok:
            receipt = members['receipt.json']
            part = receipt['modules']['_mcp']
            control = part['controls'][item['phase']]
            require(control['XML_sha256'] == sha(xml) and control['raw_exit'] == control['failures'] == int(forced)
                    and part['generated_sha256'] == stage['generated'], f'M{stage_number} control binding')
            if forced:
                origin, = item['forced_origin']
                require(control['forced_origin'] == [origin] and origin['node'] == node
                        and origin['source'] == '/opt/project/mutants/src/agentic_systems/_mcp.py'
                        and origin['sha256'] == stage['generated']
                        and origin['original'] == next(iter(batch['tests'])).split('.')[-1].rsplit('_', 1)[0] + '_orig'
                        and origin['trampoline_sha256'] == '4cde874fdaff0f765213f3546537e614eda58677b76397963bc1e68de59694e4'
                        and b'MutmutProgrammaticFailException' in xml, f'M{stage_number} unexpected forced dispatch')
    if ok:
        cfg_path = 'quality/mcp-isolation-binding.json'
        cfg = json.loads(files[f'stage{stage_number}/' + key + '/' + cfg_path])
        require(receipt['attempts'] == [] and receipt['commit'] == run['head_sha']
                and receipt['status'] == 'PREFLIGHT_COMPLETE_NOT_PILOT_APPROVAL'
                and receipt['expires_epoch'] - receipt['created_epoch'] == 21600
                and receipt['pilot_ids'] == list(batch['tests']) and cfg['pilot_enabled'] is (stage_number == 22)
                and receipt['bindings'] == dict(binding_sha256=batch['hashes'][cfg_path],
                    lock_sha256=cfg['requirements_lock_sha256'], OCI=cfg['base_image'], source107=cfg['source107'],
                    helper_files=cfg['focal_helper_files'], test_files=cfg['focal_test_files']), f'M{stage_number} receipt')
    else:
        require(run['conclusion'] == 'failure' and 'receipt.json' not in members, f'M{stage_number} failure evidence')
    return ok


M22_DIGESTS = {
    'certification/m22-sources/test_client_initialization_contracts.py': '83cb9d5e2d0c7f9ea3a6a98eb11a210d66edceb1b2188707c5f62f69d9131d28',
    'certification/m22-sources/test_guard_review_contracts.py': '297b409fd42f3178218c06a5e39d89c55ac34610ee14a0d1e8d2fc18b8f5de24',
    'certification/m22-sources/test_metadata_authorization_contracts.py': 'a9b889986c7ca1bbbb50d104272be08fdef40a8e4fb041db7c1bb9e28edbf788',
    'certification/m22-sources/test_session_handle_contracts.py': '1c05305bad33c4c9888d1ef7167e5b3f12d91c1007863535c91daf6ed42575a2',
    'certification/m22-sources/test_sse_parser_contracts.py': 'ed4efd896fc7c927c27f90d9ae281251fbe96ed2cbe2c9e59423ec9d70483f60',
    'certification/m22-sources/test_streamable.py': '62b7c3cd4fb04c11a643e35923699267f46712cc6a4b2d82f7156c342462fb22',
    'certification/JACA-M22.md': 'b096c9d629307497420bd84e1a5d7723aeb00c1e15e2bf578da510f1c8d73734',
    'certification/m22-ci-source.json': '9d5429bce3a1e4e084caf67554babb364c81f902317149e038ba0b962bd2bc2d',
    'certification/m22-independent.csv': 'ef5fa12ca24f059c065efe0dce7975da78d01d01fc7a194f9626097e73c73f94',
    'certification/m22-stage.json': '478b43d9eecc3f1866379069d7591021d7fe661e7c0dbb7a9a70987a1821310f',
    'stage22/json_only/.github/workflows/mcp-preflight-only.yml': 'd437e28d2cffe646d67d7084dd9243005b14987b8d9bb0e29f6df66a4f978c3c',
    'stage22/json_only/quality/mcp-focal4-reference.json': 'fe3bbb75ec5d05cded9277358985e96e4c1a98f9906f8555a3046afc341ec076',
    'stage22/json_only/quality/mcp-isolation-binding.json': '5c5da8a7b2674ee14689b394f5d4ff8018a06cae6997130cacadca2286638eb9',
    'stage22/json_only/scripts/mcp_focal_approval.py': 'c89269548b4815a371c40c8876154334b3268e4d2112f7222dda7af5f68f7e50',
    'stage22/json_only/scripts/mcp_focal_catalogue.py': 'a5b35567ba0b4b8175e07a5583d63bbae4601b3177c02e2d8c03cddaa1d61982',
    'stage22/json_only/scripts/mcp_focal_parent.py': '48c2b139d5cb4d1d37bc3b8cd2e259450f4f9faebe30b4c4447d0f4ef8c39dcd',
    'stage22/json_only/scripts/mcp_focal_worker.py': '3ec51669877795317e50a364a9737f1cef448dae985960744570d83162217cb4',
    'stage22/json_only/scripts/mcp_isolation_prepare.py': 'e2dfe5371026d4adb4c08f1c6f9f7e5eccb21e2cd08b2f1e37df745ecfbda56d',
    'stage22/json_only/tests/mcp240/test_endpoint_public_contracts.py': 'fcb6f3bccd46fdf18f8476725d9987b8e0a78a60aeb7df86dba78d445d151ea7',
    'stage22/json_only/tests/mcp240/test_json_pure_contracts.py': 'cdeb1906199db20a6cad46455f9984b52b77e8fabbf4a24decd86ccc2fc855d3',
    'stage22/owner_only/.github/workflows/mcp-preflight-only.yml': '596d1e1cc864e75388915225945dd6c06819e91e52d30fbdac5884e3c31b65ba',
    'stage22/owner_only/quality/mcp-focal4-reference.json': 'fdfae8736cf474838f1847ad616750d30d2eb78fdb677c548256190e2afc7739',
    'stage22/owner_only/quality/mcp-isolation-binding.json': 'a6d895a68d5879424732d894bcda1ac423bf8e137716a977f33b76a0e704dfc7',
    'stage22/owner_only/scripts/mcp_focal_approval.py': 'c5eec0f8704133439a57212a7ff5310adf0c821c2991976267e97627259a0dfb',
    'stage22/owner_only/scripts/mcp_focal_catalogue.py': '746bb1c8482121ffc6c882ac793a28bd2e5cc8ee81e0bcba3a5a9021323c3098',
    'stage22/owner_only/scripts/mcp_focal_parent.py': 'e4c9a56de2197221c563e8cc1d7ee7f2e3bfaf276a3db464a38a70a952758d68',
    'stage22/owner_only/scripts/mcp_focal_worker.py': 'e8dad51748df2510fed1e4f58be3d5b93ec55193758e003ee783073d30cc475d',
    'stage22/owner_only/scripts/mcp_isolation_prepare.py': '10e8f71d467f98febb418c23a54a7ee5c4a1f56469870d2bd0e4884f9a23b9ad',
    'stage22/owner_only/tests/mcp240/test_owner_completion_240.py': '89d9e9b374c765e6fa62c21da6148fba00a18409be8d3a694d5a600bfb4ad02b',
    'stage_m22.py': 'f127d24b8510fc97753046a3aeefc7dc87e8ff902e605e148bc28db1ff76bafa',
}


def _review_m22(files):
    def read(name):
        return csv.DictReader(io.StringIO(files['certification/' + name].decode('utf-8-sig')))

    catalog = _unique(json.loads(files['catalogue/catalogue.json'])['rows'])
    index = _unique(list(read('m11-index.csv')))
    prior = _unique(list(read('m21-references.csv')))
    audit = _unique(list(read('m21-independent.csv')))
    selected = {i for i, ref in prior.items() if ref['route'] in ('INDIRECT_ASSERTION', 'FIELD_NOT_ASSERTED')}
    reader = read('m22-independent.csv')
    fields = ('id diff_sha256 mutant_ast node group assessment reason limit credit execution_authorized verdict '
              'function module target_lines m21 preferred_node reference_stage reference_sha256 check_lines '
              'clean_xml_count traced_nodes').split()
    require(reader.fieldnames == fields, 'M22 review columns')
    rows = _unique(list(reader))
    require(len(selected) == 1428 and set(rows) == selected and selected <= audit.keys()
            and selected <= catalog.keys() and selected <= index.keys(), 'M22 review cohort')
    ci = {r['node']: r for r in read('m1-nodes.csv')}
    frozen = json.loads(files['certification/m18-ci-source.json']) | json.loads(files['certification/m22-ci-source.json'])
    stages, hits, checks = {}, {}, {}
    for stage in ('16', '17', '18', '19'):
        traces = json.loads(files[f'certification/m{stage}-spans.json'])
        for node, spans in traces.items():
            require(node not in stages, 'M22 duplicate trace')
            stages[node] = stage
            for mod, qual, line, _, _, _ in spans:
                hits.setdefault((mod, qual.split('.<locals>')[0], line), set()).add(node)
    require(len(stages) == 139, 'M22 trace count')
    for i, r in rows.items():
        ref, peer, cat, identity = prior[i], audit[i], catalog[i], index[i]
        require(None not in r and all(isinstance(v, str) for v in r.values())
                and r['reason'].strip() and r['limit'].strip() and re.fullmatch('[A-Z][A-Z0-9_]*', r['group'])
                and r['credit'] == '0' and r['execution_authorized'] == 'NO' and r['verdict'] == 'UNRESOLVED',
                'M22 review fields')
        require(all(r[k] == ref[k] == peer[k] for k in ('diff_sha256', 'mutant_ast', 'module', 'node', 'credit',
                                                         'execution_authorized', 'verdict'))
                and r['diff_sha256'] == cat['diff_sha256'] == identity['diff_sha256'] == sha(cat['diff'].encode())
                and r['module'] == cat['module'] == identity['module']
                and r['mutant_ast'] == identity['mutant_ast']
                and peer['function_sha256'] == cat['original_function_AST_sha256'] == identity['function_sha256']
                and r['function'] == peer['function'] and r['target_lines'] == peer['lines'] == ref['lines']
                and r['m21'] == ref['route'] == peer['assessment'], 'M22 review identity')
        module = cat['module'].split('/')[-1]
        candidates = set.intersection(*(hits.get((module, r['function'], line), set())
                                        for line in json.loads(ref['lines'])))
        require(ref['node'] in candidates and r['traced_nodes'] == str(len(candidates)), 'M22 trace membership')
        node = r['preferred_node']
        field = ref['route'] == 'FIELD_NOT_ASSERTED'
        if not node:
            require(not field and r['assessment'] == 'COVERAGE_GAP' and r['clean_xml_count'] == '0'
                    and not any(r[k] for k in ('reference_stage', 'reference_sha256', 'check_lines')),
                    'M22 gap evidence')
            continue
        if node in candidates:
            label = 'FIELD_REFERENCE' if field else 'CURRENT_FOCUS' if node == ref['node'] else 'TRACED_FOCUS'
            expected_stage = stages[node]
        else:
            require(field and node not in stages, 'M22 untraced recommendation')
            label, expected_stage = 'CI_ONLY', 'CI'
        require(node in ci and r['assessment'] == label and r['reference_stage'] == expected_stage
                and ci[node]['passes'] == '10' and r['reference_sha256'] == ci[node]['ci_file']
                and r['clean_xml_count'] == ('11' if node.startswith('tests/mcp240/') else '10'),
                'M22 reference provenance')
        path, test = node.split('::')
        key = (path, test.split('[')[0])
        if key not in checks:
            src = frozen[path]
            require(sha(src.encode()) == ci[node]['ci_file'], 'M22 reference source')
            checks[key] = set(_assertions_m18(src, key[1]).split(','))
        lines = r['check_lines'].split(',')
        require(all(x.isdecimal() and x in checks[key] for x in lines)
                and lines == sorted(set(lines), key=int), 'M22 assertion lines')
    counts = Counter(r['assessment'] for r in rows.values())
    require(counts == Counter(TRACED_FOCUS=813, CURRENT_FOCUS=389, COVERAGE_GAP=199, FIELD_REFERENCE=25, CI_ONLY=2)
            and len({r['group'] for r in rows.values()}) == 57
            and len({r['preferred_node'] for r in rows.values() if r['preferred_node']}) == 76, 'M22 distribution')
    return counts


def _stage_m22(files):
    stage = json.loads(files['certification/m22-stage.json'])
    historical = json.loads(files['certification/m21-stage.json'])
    require(stage['worker_bound_for_child'] is True and stage['pilot_enabled'] is False
            and stage['execution_authorized'] is False and stage['template'] == historical['template']
            and stage['plan_sha256'] == historical['plan_sha256'] == sha(files['certification/m20-pilots.json'])
            and set(stage['batches']) == {'json_only', 'owner_only'}, 'M22 stage scope')
    for batch, item in stage['batches'].items():
        kind = batch.split('_')[0]
        prefix = 'stage22/' + batch + '/'
        branch = 'tmp/mcp-240-m22-' + kind
        require(item['tests'] == historical['batches'][batch]['tests'] and item['branch'] == branch
                and item['count'] == len(item['tests']) == (4 if kind == 'json' else 1), 'M22 batch scope')
        for name, digest in item['hashes'].items():
            require(sha(files[prefix + name]) == digest, 'M22 overlay drift')
        cfg = json.loads(files[prefix + 'quality/mcp-isolation-binding.json'])
        workflow = files[prefix + '.github/workflows/mcp-preflight-only.yml']
        require(cfg['pilot_enabled'] is True and cfg['approved_reviewer_ids']
                and cfg['focal_helper_files']['scripts/mcp_focal_worker.py'] == item['hashes']['scripts/mcp_focal_worker.py']
                and b'if pilot: raise RuntimeError("preflight only")' in files[prefix + 'scripts/mcp_focal_parent.py']
                and b'--pilot' not in workflow and b'environment:' not in workflow and branch.encode() in workflow
                and b'timeout-minutes: 20' in workflow and b"github.run_attempt == '1'" in workflow, 'M22 preflight guard')


def _validated_m22(directory, files, report):
    for path, digest in M22_DIGESTS.items():
        with (directory / path).open('rb') as stream:
            data = stream.read(6_000_001)
        require(len(data) <= 6_000_000 and sha(data) == digest, 'M22 evidence changed: ' + path)
        files[path] = data
    _stage_m22(files)
    counts = _review_m22(files)
    return dict(report, m22_review=dict(counts), m22_authorized=0, release_ready=False)


M23_DIGESTS = {
    'certification/m23-ci-source.json': '80f5114f999837843ebee809e977ae534eaa0916edf58151b4d44b5f59183eff',
    'certification/m23-independent.csv': 'de17b5f6eb9d5e1cd40b3c56151af4f8396284cbdd03d929228508b9c87257e3',
    'certification/m23-register.csv': 'b0e6d9e40d88cfccef56fd81c7959c43dcfb561a42d279f948eb8daff84b6f9b',
    'child23/json_only/.github/workflows/mcp-preflight-only.yml': '06181ba69de8a60f3c83393993a5804695a3229a49f477d7077968c23fd46542',
    'child23/json_only/quality/mcp-isolation-binding.json': '67b878c664b6b91d8a2424b5ca7bba3ef26f9996a1938559dd56daa491a81fcb',
    'child23/json_only/scripts/mcp_focal_approval.py': 'ace7fb5c9367bb9367ff871be8a470b02caf3502db5abe6c4dde80803b90ce1f',
    'child23/json_only/scripts/mcp_focal_parent.py': '4235b6a804ac17782ef59045d9c52be93550a8b27357d61b4b938100ac6b036f',
    'child23/owner_only/.github/workflows/mcp-preflight-only.yml': 'f6ebdf26b987694e181ce0a5e5b1f09fd6ad355fc68ae0379768595b45be3217',
    'child23/owner_only/quality/mcp-isolation-binding.json': '7cbac6d9e0d9335597ce05599eb563aed6afe6ac9011095e5aa4ae9bc56d7fc4',
    'child23/owner_only/scripts/mcp_focal_approval.py': 'b707a4074e9a26701bab67bcba82f8c47e018dbef00c188a1790ad79020040df',
    'child23/owner_only/scripts/mcp_focal_parent.py': '116d432bde549253618fcf81108d4809700d0fc811ee6739009ed49613928016',
    'child_m23.py': '2644ab4c7ff324b61c70797661cb21f4afe2a2ac4853a8f6feb43bb5ce7b9f3d',
    'fetch_m22.py': '9e125af11360b8960d9303fee514cf1aeeffe510e0b666f7c7f4c9b4a3d66a21',
    'fetch_m23.py': '8a04a0c79f2fd669739e3cb1a3a3fdde513fc885277f3e2ff21cb6efc9334656',
    'gh-pilot-23-json/approvals.json': 'c8cd5be93b145f261e6d9d2cf1a7c52ea2c3bef18099fe64f73fe8c4ec602fff',
    'gh-pilot-23-json/artifacts.json': '536b61ecc870ed6de5efa7da0eb4e259c0dfc717cd3002c7760f64e83ffd5a1f',
    'gh-pilot-23-json/claim.zip': 'f2558cefc83f9237ffb7e47dcad8b18167db5ca9d39f24d9f9faeaf3f8455cd8',
    'gh-pilot-23-json/evidence.zip': 'e569c62c3179e08555075f4add1322de95ba03502e1ab31035cbd017743e6664',
    'gh-pilot-23-json/run.json': 'd5f68f22d4f1b0825bf48c3f69f70a10757a6add6c32d02081f41c2aa1d20b72',
    'gh-pilot-23-json/steps.json': 'dca7de708e816ce1a69cfcb9e80a8ba0a44664c272f088e9988e4d4558df3779',
    'gh-pilot-23-owner/approvals.json': 'c8cd5be93b145f261e6d9d2cf1a7c52ea2c3bef18099fe64f73fe8c4ec602fff',
    'gh-pilot-23-owner/artifacts.json': '178607485a22f960969acd5b2c0f32b73d665765e6dd07243538ba72faa2a85d',
    'gh-pilot-23-owner/claim.zip': '62540574ab478ede68d4e0c7cc5542187309166910de6a048bd9c9f2237ba53a',
    'gh-pilot-23-owner/evidence.zip': '594d92aff4539a1ef30a367e88a06eef70025fbe0c2fe2af69499699ec1955f2',
    'gh-pilot-23-owner/run.json': 'c1e3e85e88013b295499afd9e76ccb56c1f6ccfbd33c76823ce4dd68d8f9ceb6',
    'gh-pilot-23-owner/steps.json': 'c7ca7f0c316f013f877eb3f0016efa79172dc15b64e3a9f04270dd9cb1ee565f',
    'gh-preflight-22-json/artifacts.json': 'f2f7a648739054b1c0bf9b3b60e009a4a1ddc4f4be17a1a16be7488a34b0238d',
    'gh-preflight-22-json/evidence.zip': 'a41023ab6c75e685f2cd439c917d5ddece510a30d85a161758236c6ce0aab372',
    'gh-preflight-22-json/run.json': '73d5a1b67e6944b49e5a4d3843b507c398cb621ef95c4951586a503002bd583c',
    'gh-preflight-22-json/steps.json': '9f5e8db47caf528f6c00359d0ca59474ef67e324d0af76558397535d08c233cc',
    'gh-preflight-22-owner/artifacts.json': 'd110a3874ba9261cc40d2f0654fd000063564c8269d72aee032f62287fe450fd',
    'gh-preflight-22-owner/evidence.zip': 'afbcc44c357ecfe6610b02ab7467f7e907efed91e61d9f5e2c7c51829f4bb854',
    'gh-preflight-22-owner/run.json': '4508410c8ae66a1fae10d3e52ce17e9c973ed422ed028cacd2a1082f459173d3',
    'gh-preflight-22-owner/steps.json': '749c95bdc1d541cbc40d24d06cac1c99861eaef6341fc1221f7ab8dc31d8d03f',
}


def _review_m23(files):
    def read(name):
        return csv.DictReader(io.StringIO(files['certification/' + name].decode('utf-8-sig')))

    prior = _unique(list(read('m22-independent.csv')))
    audit = _unique(list(read('m21-independent.csv')))
    expected = {i for i, ref in prior.items() if ref['assessment'] == 'COVERAGE_GAP'}
    reader = read('m23-independent.csv')
    fields = ('id diff_sha256 mutant_ast node group assessment reason limit credit execution_authorized verdict '
              'function module target_lines preferred_node reference_stage reference_sha256 check_lines '
              'clean_xml_count').split()
    require(reader.fieldnames == fields, 'M23 review columns')
    rows = _unique(list(reader))
    require(len(expected) == 199 and set(rows) == expected and expected <= audit.keys(), 'M23 review cohort')
    catalog = _unique(json.loads(files['catalogue/catalogue.json'])['rows'])
    index = _unique(list(read('m11-index.csv')))
    require(expected <= catalog.keys() and expected <= index.keys(), 'M23 catalog cohort')
    ci = {r['node']: r for r in read('m1-nodes.csv')}
    frozen = {}
    for stage in ('18', '22', '23'):
        snapshot = json.loads(files.get('certification/m' + stage + '-ci-source.json', b'{}'))
        for path, src in snapshot.items():
            require(frozen.get(path, src) == src, 'M23 conflicting snapshot')
            frozen[path] = src
    checks, hits, stages = {}, {}, {}
    for stage in ('16', '17', '18', '19'):
        for node, spans in json.loads(files[f'certification/m{stage}-spans.json']).items():
            require(node not in stages, 'M23 duplicate trace')
            stages[node] = stage
            for module, qual, line, _, _, _ in spans:
                hits.setdefault((module, qual.split('.<locals>')[0], line), set()).add(node)
    require(len(stages) == 139, 'M23 trace count')

    def assertions(node, digest):
        if node in ci:
            profiles = [v for k, v in ci[node].items() if k.startswith('offline-python-')]
            require(len(profiles) == 10 and all(v in ('pass', 'pass,pass') for v in profiles)
                    and ci[node]['ci_file'] == digest, 'M23 reference provenance')
        path, test = node.split('::')
        key = (path, test.split('[')[0], digest)
        if key not in checks:
            require(path in frozen and sha(frozen[path].encode()) == digest, 'M23 reference source')
            checks[key] = _assertions_m18(frozen[path], key[1])
        return checks[key]

    for i, r in rows.items():
        ref, peer, cat, identity = prior[i], audit[i], catalog[i], index[i]
        require(None not in r and all(isinstance(v, str) for v in r.values())
                and r['reason'].strip() and r['limit'].strip() and r['credit'] == '0'
                and r['execution_authorized'] == 'NO' and r['verdict'] == 'UNRESOLVED', 'M23 review fields')
        require(all(r[k] == ref[k] == peer[k] for k in ('diff_sha256', 'mutant_ast', 'node', 'credit',
                                                         'execution_authorized', 'verdict'))
                and r['diff_sha256'] == cat['diff_sha256'] == identity['diff_sha256'] == sha(cat['diff'].encode())
                and r['mutant_ast'] == identity['mutant_ast']
                and ref['module'] == cat['module'] == identity['module'] == peer['module']
                and peer['function_sha256'] == cat['original_function_AST_sha256'] == identity['function_sha256']
                and ref['function'] == peer['function'] and ref['target_lines'] == peer['lines']
                and ref['m21'] == peer['assessment'] == 'INDIRECT_ASSERTION' and not ref['preferred_node'],
                'M23 review identity')
        require(r['function'] == ref['function'] and r['module'] == ref['module']
                and r['target_lines'] == ref['target_lines'] and re.fullmatch('[A-Z][A-Z0-9_]*', r['group']),
                'M23 grouping')
        candidates = set.intersection(*(hits.get((cat['module'].split('/')[-1], ref['function'], line), set())
                                        for line in json.loads(ref['target_lines'])))
        require(r['node'] in candidates and ref['traced_nodes'] == str(len(candidates))
                and assertions(r['node'], peer['test_sha256']) == peer['assertion_lines'], 'M23 original witness')
        node = r['preferred_node']
        if not node:
            require(r['assessment'] == 'NEEDS_PROBE' and r['clean_xml_count'] == '0'
                    and not any(r[k] for k in ('reference_stage', 'reference_sha256', 'check_lines')),
                    'M23 missing witness')
            continue
        if r['assessment'] == 'TRACED_FOCUS':
            require(node in candidates and stages[node] == r['reference_stage'], 'M23 trace provenance')
        else:
            require(r['assessment'] == 'CI_ONLY' and r['reference_stage'] == 'CI' and node not in candidates,
                    'M23 CI-only provenance')
        require(r['clean_xml_count'] in ('10', '11', '21'), 'M23 CI count')
        actual = set(assertions(node, r['reference_sha256']).split(','))
        declared = r['check_lines'].split(',')
        require(all(x.isdecimal() and x in actual for x in declared)
                and declared == sorted(set(declared), key=int), 'M23 assertion lines')
    counts = Counter(r['assessment'] for r in rows.values())
    # Distinct clean JUnit entries per node across the frozen gh-quality-03 profile archives.
    # One test appears in both suites per offline profile. Count XMLs, not distinct environments.
    tally = sorted({(r['preferred_node'], int(r['clean_xml_count'])) for r in rows.values() if r['preferred_node']})
    require(sha(json.dumps(tally, separators=(',', ':')).encode()) ==
            'eb7f2307275507acb5fdbb7520ef34d991c3d250552e090565085c4b08618bd9', 'M23 CI inventory')
    require(counts == Counter(CI_ONLY=168, TRACED_FOCUS=23, NEEDS_PROBE=8)
            and len({r['group'] for r in rows.values()}) == 34, 'M23 distribution')
    return counts


def _observation_m23(record, att, node, phase, origin, operation):
    """Validate one isolated JUnit case. A controller failure alone never earns a verdict."""
    control = phase in ('clean', 'forced')
    marker = {'clean': '', 'forced': 'fail'}.get(phase, phase)
    raw = base64.b64decode(record['xml_base64'], validate=True)
    code = record['raw_exit']
    require(len(raw) <= 4194304 and not re.search(rb'<!DOCTYPE|<!ENTITY|\x00', raw, re.I)
            and type(code) is int and code in (0, 1) and record['marker'] == marker
            and record['phase'] == phase and record['module'] == '_mcp'
            and record['offline_profile'] == 'urllib3-2.8.1-offline-no-ipv6-probe', 'M23 observation')
    file, name = node.split('::')
    case = _cases_m18(raw, 1, code)[node]
    failures = case.findall('failure')
    require(len(failures) == code and type(record['observer_invalid']) is bool, 'M23 case failure')
    trace = (failures[0].text or '') if code else ''
    base = dict(raw_exit=code, failures=code, names=[name], XML_sha256=sha(raw))
    forced = phase == 'forced'
    require(record['forced_origin'] == ([origin] if forced else []), 'M23 forced origin')
    if control:
        if forced:
            base['forced_origin'] = [origin]
            require('mutmut.core.MutmutProgrammaticFailException:' in trace
                    and f'File "/opt/project/mutants/{file}", line ' in trace
                    and trace.count('/mutmut/mutation/trampoline.py", line ') == 2
                    and 'in _trampoline_wrapper' in trace and 'in trampoline' in trace, 'M23 forced proof')
        require(code == int(forced) and att == base and record['observer_invalid'] is False
                and record['dispatch_origin'] == [], 'M23 clean/forced drift')
        return None
    origins = record['dispatch_origin']
    invalid = record['observer_invalid']
    require('MutmutProgrammaticFailException' not in trace and type(origins) is list
            and not (invalid and origins) and att == dict(base, id=phase, marker=phase, score='NONE',
            observer_invalid=invalid, dispatch_origin=origins, attribution='REVIEW' if origins else 'INCONCLUSIVE'),
            'M23 attempt mismatch')
    if not origins:
        return 'INCONCLUSIVE'
    proof, = origins
    hits = proof['hits']
    require(type(hits) is int and hits in ((1, 2) if operation == '_json_bytes' else (1,))
            and proof['reached'] is True and proof == dict(origin, target=phase.rsplit('.', 1)[1],
            marker=phase, operation=operation, scenario=operation, reached=True, hits=hits), 'M23 dispatch')
    if not code:
        return 'SINGLE_TEST_PASS' if hits == (2 if operation == '_json_bytes' else 1) else 'INCONCLUSIVE'
    if any(s in trace for s in ('TimeoutError', 'queue.Empty', 'PermissionError', 'ConnectionError',
                                'deadline exceeded', 'During handling of the above exception')):
        return 'INCONCLUSIVE'
    if hits != 1 or f'File "/opt/project/mutants/{file}", line ' not in trace or 'in ' + name not in trace:
        return 'REVIEW_FAILURE'
    if operation == '_owner':
        specific = ('in check_snapshot' in trace and
                    'AssertionError: owner returned with second admitted waiter unresolved' in trace)
    else:
        diff = (r"At index 14 diff: b'\\' != b'\xe5'" if phase.endswith('_57')
                else "At index 2 diff: b'z' != b'a'")
        specific = ('assert bridge._json_bytes(value) == expected' in trace
                    and 'AssertionError:' in trace and diff in trace)
    return 'TEST_FAILURE' if specific else 'REVIEW_FAILURE'


def _pilot_m23(files, kind):
    """Replay only sealed, complete parent/child pairs, without executing evidence."""
    require(kind in ('json', 'owner'), 'M23 cohort')
    key = kind + '_only'
    root = f'gh-pilot-23-{kind}/'
    previous = f'gh-preflight-22-{kind}/'
    stage = json.loads(files['certification/m22-stage.json'])
    batch = stage['batches'][key]
    s = 'stage22/' + key + '/'
    child = 'child23/' + key + '/'
    workflow = '.github/workflows/mcp-preflight-only.yml'
    binding = 'quality/mcp-isolation-binding.json'
    tests = batch['tests']
    ids = list(tests)
    node, = set(tests.values())
    operation = '_json_bytes' if kind == 'json' else '_owner'
    expected_pre = {'json': '9a549ec388792da7c34b9e7e9d870ac2874a35be',
                    'owner': '134ec1493d593dc50f9d3a9b0039b35331db9510'}[kind]
    parent = json.loads(files[previous + 'run.json'])
    run = json.loads(files[root + 'run.json'])
    for info in (parent, run):
        require(info['run_attempt'] == 1 and info['event'] == 'push' and info['status'] == 'completed'
                and info['path'] == workflow and info['head_branch'] == batch['branch']
                and re.fullmatch('[a-f0-9]{40}', info['head_sha']) and type(info['id']) is int
                and info['id'] > 0, 'M23 run identity')
    require(run['parent_sha'] == parent['head_sha'] == expected_pre and run['head_sha'] != expected_pre
            and run['id'] != parent['id'] and parent['conclusion'] == 'success'
            and run['conclusion'] == 'failure', 'M23 ancestry or diagnostic exit')
    steps = json.loads(files[root + 'steps.json'])
    failed = [x['name'] for x in steps if x['conclusion'] == 'failure']
    require(failed == ['Run python3 scripts/mcp_isolation_prepare.py --pilot']
            and any('--cleanup' in x['name'] and x['conclusion'] == 'success' for x in steps)
            and any('Verify actual human review' in x['name'] and x['conclusion'] == 'success' for x in steps)
            and sum('actions/upload-artifact@' in x['name'] and x['conclusion'] == 'success'
                    for x in steps) == 2, 'M23 pilot steps')
    cfg = json.loads(files[s + binding])
    approvals = json.loads(files[root + 'approvals.json'])
    require(any(r['state'] == 'approved' and r['user']['id'] in cfg['approved_reviewer_ids']
                and any(e['name'] == 'mcp-focal-pilot' for e in r['environments']) for r in approvals),
            'M23 missing authorized approval')
    predata = files[previous + 'evidence.zip']
    pre = _members(predata)
    require(set(pre) == {'receipt.json', 'junit-records.json'}, 'M23 preflight files')
    with zipfile.ZipFile(io.BytesIO(predata)) as archive:
        seal = sha(archive.read('receipt.json'))
    meta = json.loads(files[root + 'artifacts.json'])
    claim_name = 'mcp-focal-claim-' + seal
    results_name = 'mcp-focal-pilot-results'
    require(len(meta) == len({x['id'] for x in meta}) == 2
            and {x['name'] for x in meta} == {claim_name, results_name}, 'M23 artifact set')
    for desc in meta:
        data = files[root + ('claim.zip' if desc['name'] == claim_name else 'evidence.zip')]
        require(type(desc['id']) is int and desc['id'] > 0 and desc['size_in_bytes'] == len(data)
                and desc['digest'] == 'sha256:' + sha(data), 'M23 artifact hash')
    claim_zip = _members(files[root + 'claim.zip'])
    require(set(claim_zip) == {'mcp-focal-claim.json'}, 'M23 claim archive')
    claim = claim_zip['mcp-focal-claim.json']
    bundle = _members(files[root + 'evidence.zip'])
    require(set(bundle) == {'receipt.json', 'partial-receipt.json', 'mcp-focal-ledger.json', 'junit-records.json'}
            and bundle['mcp-focal-ledger.json'] == {'attempted': ids}, 'M23 incomplete ledger')
    before, final = pre['receipt.json'], bundle['receipt.json']
    require(before['status'] == READY and before['attempts'] == [] and final['status'] ==
            'M22_RAW_RESULTS_NEED_REVIEW_NOT_RELEASE' and bundle['partial-receipt.json'] ==
            dict(final, status='INCOMPLETE_NOT_RELEASE') and [a['id'] for a in final['attempts']] == ids,
            'M23 incomplete receipt')
    require(claim == dict(approved_preflight_sha256=seal, commit=run['head_sha'], run_id=str(run['id']),
            attempt='1', reserved_attempts=len(ids), reserved_ids=ids, expires_epoch=claim['expires_epoch'])
            and before['created_epoch'] <= claim['expires_epoch'] - 21600 <= final['created_epoch']
            < before['expires_epoch'] <= claim['expires_epoch'], 'M23 reservation')
    expected_binding = files[s + binding]
    for name in ('scripts/mcp_focal_approval.py', 'scripts/mcp_focal_parent.py'):
        old_hash = sha(files[s + name]).encode()
        new_hash = sha(files[child + name]).encode()
        require(old_hash != new_hash and expected_binding.count(old_hash) == 1, 'M23 parent delta')
        expected_binding = expected_binding.replace(old_hash, new_hash)
    flow = files[child + workflow].decode()
    approval = files[child + 'scripts/mcp_focal_approval.py'].decode()
    require(expected_binding == files[child + binding] and cfg['pilot_enabled'] is True
            and all(sentinel in flow and sentinel in approval for sentinel in
                    (expected_pre, str(parent['id']), batch['branch'], seal))
            and 'sha256:' + sha(predata) in approval and 'environment: mcp-focal-pilot' in flow
            and "github.run_attempt == '1'" in flow and flow.count('--pilot') == 1, 'M23 child binding')
    ref = json.loads(files[s + 'quality/mcp-focal4-reference.json'])['_mcp']
    selected = [dict(current_id=x['id'], historical_reference_only=x['id'], diff_sha256=sha(x['diff'].encode()))
                for x in ref['rows']]
    require(ref['nodes'] == [node] and [x['current_id'] for x in selected] == ids
            and ref['source'] == cfg['source107']['src/agentic_systems/_mcp.py']
            and len(ids) == batch['count'] == (4 if kind == 'json' else 1), 'M23 cohort drift')
    bindings = dict(lock_sha256=cfg['requirements_lock_sha256'], OCI=cfg['base_image'],
                    source107=cfg['source107'], helper_files=cfg['focal_helper_files'],
                    test_files=cfg['focal_test_files'])
    origin = dict(node=node, original=ref['forced'], source='/opt/project/mutants/src/agentic_systems/_mcp.py',
                  sha256=stage['generated'],
                  trampoline_sha256='4cde874fdaff0f765213f3546537e614eda58677b76397963bc1e68de59694e4')
    statuses = {}
    for archive, info, path in ((pre, parent, s), (bundle, run, child)):
        receipt = archive['receipt.json']
        records = archive['junit-records.json']
        module = receipt['modules']['_mcp']
        require(receipt['bindings'] == dict(bindings, binding_sha256=sha(files[path + binding]))
                and receipt['offline_profile'] == 'urllib3-2.8.1-offline-no-ipv6-probe'
                and receipt['commit'] == info['head_sha'] and receipt['pilot_ids'] == ids
                and receipt['selected4'] == selected and receipt['expires_epoch'] == receipt['created_epoch'] + 21600
                and set(receipt['modules']) == {'_mcp'} and module['generated_sha256'] == stage['generated']
                and set(module['controls']) == {'clean', 'forced'}
                and len(records) == 2 + len(receipt['attempts']), 'M23 bound inputs')
        for index, phase in enumerate(('clean', 'forced')):
            _observation_m23(records[index], module['controls'][phase], node, phase, origin, operation)
        for record, att in zip(records[2:], receipt['attempts'], strict=True):
            identity = att['id']
            statuses[identity] = _observation_m23(record, att, node, identity, origin, operation)
    require(list(statuses) == ids, 'M23 incomplete observation set')
    return statuses


def _register_m23(files, observations):
    prior = _unique(list(csv.DictReader(io.StringIO(files['certification/m20-register.csv'].decode()))))
    require(len(prior) == 3101 and observations.keys() <= prior.keys(), 'M23 identity mismatch')
    metadata = {}
    for kind in ('json', 'owner'):
        prefix = 'gh-pilot-23-' + kind + '/'
        if prefix + 'evidence.zip' not in files:
            continue
        receipt = _members(files[prefix + 'evidence.zip'])['receipt.json']
        run = json.loads(files[prefix + 'run.json'])
        node, = set(json.loads(files['certification/m22-stage.json'])['batches'][kind + '_only']['tests'].values())
        for row, att in zip(receipt['selected4'], receipt['attempts'], strict=True):
            identity = att['id']
            old = prior[identity]
            require(row['current_id'] == identity and row['diff_sha256'] == old['diff_sha256']
                    and old['technical_result'] == ('REVIEW_FAILURE' if kind == 'owner' else 'NO_CANDIDATE_OBSERVATION')
                    and identity not in metadata, 'M23 prior evidence mismatch')
            metadata[identity] = (str(run['id']), att['XML_sha256'], node)
    require(metadata.keys() == observations.keys(), 'M23 observation drift')
    rows = []
    for identity, old in prior.items():
        status = observations.get(identity, '')
        run, xml, node = metadata.get(identity, ('', '', ''))
        previous = old['technical_result']
        current = status if status in ('TEST_FAILURE', 'SINGLE_TEST_PASS', 'REVIEW_FAILURE') else previous
        rows.append(dict(old, m23_result=status, m23_run=run, m23_xml=xml, m23_node=node, current_result=current))
    return rows


def _validated_m23(directory, files, report):
    for path, digest in M23_DIGESTS.items():
        with (directory / path).open('rb') as stream:
            data = stream.read(6_000_001)
        require(len(data) <= 6_000_000 and sha(data) == digest, 'M23 evidence changed: ' + path)
        files[path] = data
    counts = _review_m23(files)
    preflights = {}
    observations = {}
    for kind in ('json', 'owner'):
        if f'gh-preflight-22-{kind}/run.json' in files:
            preflights[kind] = _preflight_m21(files, kind, stage_number=22)
        if f'gh-pilot-23-{kind}/run.json' in files:
            require(preflights.get(kind) is True, 'M23 pilot without preflight')
            outcomes = _pilot_m23(files, kind)
            require(not observations.keys() & outcomes.keys(), 'M23 duplicate observation')
            observations.update(outcomes)
    rows = _register_m23(files, observations)
    supplied = list(csv.DictReader(io.StringIO(files['certification/m23-register.csv'].decode())))
    require(supplied == rows, 'M23 consolidated ledger drift')
    totals = Counter(row['current_result'] for row in rows)
    return dict(report, m23_technical=dict(totals), m23_review=dict(counts), m23_preflight=preflights,
                m23_observations=observations, m23_credits=0, release_ready=False)


M24_DIGESTS = {
    'certification/m24-independent.csv': 'ef4420aca20782a25b4f95587cea575b8deea29ce472cc8ac7581573e4435cab',
    'certification/m24-witnesses.csv': '0c6cd6c313eab6df352c8eaeb28ad6c4dc2f674c5c176ebe7a4c8c439117757a',
    'certification/m24-probes.csv': 'b5046c51379961b06bac6d1d21b6ba937231d180ce567e4a6bbb1d1bc4d10d76',
    'certification/m24-clean.xml': '4eaf3015c6d5a5cb6e9659c0e1e363fc9cac2759f3f712cf88350c1742e3dad9',
    'probes24/test_gaps.py': 'd49d5ce257599bd63f9cbba82c49b9e0c3df0465c8a05cc69421b54e99815a9b',
    'probes_m24.py': 'cc4368fd3c536bf65df178f7feda6a2c6f0a7fa524a46d350a265f165be3626f',
}


def _witnesses_m24(files):
    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name].decode()))))

    ledger = table('m23-register.csv')
    earlier = table('m15-register.csv')
    source = json.loads(files['certification/m5-sources.json'])
    wanted = {i for i, r in ledger.items() if r['current_result'] == 'TEST_FAILURE'}
    result = {}
    for batch in ('05', '06', '09', '10', '11', '12', '13', '14', '23-json', '23-owner'):
        prefix = 'gh-pilot-' + batch + '/'
        run = json.loads(files[prefix + 'run.json'])
        claim = _members(files[prefix + 'claim.zip'])['mcp-focal-claim.json']
        archive = _members(files[prefix + 'evidence.zip'])
        receipt = archive['receipt.json']
        attempts = receipt['attempts']
        ids = [a['id'] for a in attempts]
        require(claim['reserved_ids'] == receipt['pilot_ids'] == ids and len(set(ids)) == len(ids)
                and claim['reserved_attempts'] == len(ids) and claim['commit'] == receipt['commit'] == run['head_sha']
                and claim['run_id'] == str(run['id']) and claim['attempt'] == '1', 'M24 nominal reservation')
        selected = {r['current_id']: r for r in receipt['selected4']}
        records = {r['phase']: r for r in archive['junit-records.json'] if r['phase'] not in ('clean', 'forced')}
        extra = {'agentic_systems._mcp.x__validate__mutmut_21'} if batch == '05' else set()
        require(set(records) == set(ids) and set(selected) == set(ids) | extra and not extra.intersection(ids), 'M24 selection mismatch')
        for attempt in attempts:
            identity = attempt['id']
            if identity not in wanted:
                continue
            row = ledger[identity]
            if str(run['id']) != (row['m23_run'] or row['historical_run']):
                continue
            node = row['m23_node'] or row['node']
            name = node.split('::')[0]
            digest = receipt['bindings']['test_files'][name]
            if batch.startswith('23-'):
                raw = files['stage22/' + batch[3:] + '_only/' + name]
                profile = 'ISOLATED_ADAPTER'
            else:
                archived = source[batch + '/' + name]
                raw = archived['source'].encode()
                profile = earlier[identity]['profile']
                require(identity in archived['ids'] and archived['revision'] == run['head_sha']
                        and digest == row['test_sha256'] == archived['sha256'], 'M24 test source')
            require(identity not in result and sha(raw) == digest and row['credit'] == '0'
                    and row['verdict'] == 'UNRESOLVED' and row['execution_authorized'] == 'NO'
                    and selected[identity]['diff_sha256'] == row['diff_sha256'], 'M24 ledger mismatch')
            rec = records[identity]
            module = identity.split('.')[1]
            part = receipt['modules'][module] if 'modules' in receipt else receipt
            controls = part['controls']
            xml = base64.b64decode(rec['xml_base64'], validate=True)
            require(rec['raw_exit'] == attempt['raw_exit'] == attempt['failures'] == 1
                    and attempt['score'] == 'NONE' and attempt.get('observer_invalid', False) is False
                    and rec['marker'] == attempt['marker'] == identity
                    and rec['dispatch_origin'] == attempt['dispatch_origin'] and len(attempt['dispatch_origin']) == 1
                    and sha(xml) == attempt['XML_sha256'] == (row['m23_xml'] or row['historical_xml'])
                    and set(_cases_m18(xml, 1, 1)) == {node}, 'M24 failure evidence')
            origin, = attempt['dispatch_origin']
            require(origin['node'] == node and origin['marker'] == identity
                    and origin['target'] == identity.rsplit('.', 1)[1] and origin['sha256'] == part['generated_sha256']
                    and controls['clean']['raw_exit'] == 0 and controls['forced']['raw_exit'] == 1
                    and ('reached' not in origin or origin['reached'] is True), 'M24 dispatch evidence')
            result[identity] = dict(id=identity, diff_sha256=row['diff_sha256'], mutant_ast=row['mutant_ast'],
                run=str(run['id']), commit=run['head_sha'], preflight=claim['approved_preflight_sha256'],
                claim=sha(files[prefix + 'claim.zip']), archive=sha(files[prefix + 'evidence.zip']),
                node=node, executed_test_sha256=digest, reference_test_sha256=row['test_sha256'], profile=profile,
                candidate_test_set='ADAPTER' if batch.startswith('23-') else earlier[identity]['candidate_test_set'],
                review_test_set='ADAPTER' if batch.startswith('23-') else earlier[identity]['review_test_set'],
                generated_sha256=origin['sha256'],
                clean_xml=controls['clean']['XML_sha256'], forced_xml=controls['forced']['XML_sha256'],
                failure_xml=sha(xml), dispatch='REACHED_FLAG' if 'reached' in origin else 'DISPATCH_ONLY',
                score='NONE', credit='0', verdict='UNRESOLVED', execution_authorized='NO')
    require(set(result) == wanted and len(result) == 505 and Counter(r['profile'] for r in result.values())
            == dict(ARCHIVED=306, LINE_ENDINGS=194, ISOLATED_ADAPTER=5), 'M24 witness coverage')
    for field in ('diff_sha256', 'mutant_ast', 'failure_xml'):
        require(len({r[field] for r in result.values()}) == len(result), 'M24 duplicate witness')
    return [result[i] for i in sorted(result)]


def _review_m24(files):
    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name].decode()))))

    register = table('m23-register.csv')
    decisions = table('m15-register.csv')
    review = table('m24-independent.csv')
    require(len(review) == 10 and set(review) == {i for i, r in register.items()
            if r['current_result'] == 'REVIEW_FAILURE'}, 'M24 review identities')
    for identity, row in review.items():
        old = register[identity]
        folder = 'gh-pilot-' + row['pilot'] + '/'
        claim = _members(files[folder + 'claim.zip'])['mcp-focal-claim.json']
        limited = row['pilot'] == '13'
        require((limited and identity in claim['reserved_ids'] and row['claim_mode'] == 'NOMINAL'
                 and row['assessment'] == 'SUPPORTED_LIMITED' and row['m15_decision'] == 'SCOPED_ARGUMENT')
                or (row['pilot'] == '04' and 'reserved_ids' not in claim and row['claim_mode'] == 'COUNT_ONLY'
                    and row['assessment'] == row['m15_decision'] == 'EXCLUDED_CLAIM'), 'M24 review scope')
        require(row['m15_decision'] == decisions[identity]['m15_decision']
                and row['claim_zip_sha256'] == sha(files[folder + 'claim.zip'])
                and row['preflight_sha256'] == claim['approved_preflight_sha256']
                and row['evidence_zip_sha256'] == sha(files[folder + 'evidence.zip'])
                and row['run'] == old['historical_run'] == claim['run_id'] and row['commit'] == claim['commit']
                and row['xml_sha256'] == old['historical_xml'] and row['reason'] and row['limit']
                and all(row[k] == old[k] for k in ('diff_sha256', 'mutant_ast', 'credit', 'execution_authorized',
                                                  'verdict', 'current_result', 'node', 'test_sha256')),
                'M24 review linkage')
    return Counter(r['assessment'] for r in review.values())


def _probes_m24(files):
    cases = _cases_m18(files['certification/m24-clean.xml'], 4)
    tests = {
        'DISTRIBUTION': ('test_distribution_spelling', '_mcp.py', '45'),
        'WAIT_ARGUMENT': ('test_wait_argument', '_mcp.py', '804'),
        'SESSION_STATE': ('test_session_rejects_before_initialize', '_mcp.py', '248,272'),
        'SCHEMA_VALUE': ('test_schema_values_survive_declaration_and_inspection', '_tools.py', '74,75,163'),
    }
    refs = json.loads(files['stage22/json_only/quality/mcp-isolation-binding.json'])['source107']
    previous = _unique(list(csv.DictReader(io.StringIO(files['certification/m23-independent.csv'].decode()))))
    rows = []
    for identity, ref in previous.items():
        if ref['assessment'] != 'NEEDS_PROBE':
            continue
        name, source, lines = tests[ref['group']]
        node = 'probes24/test_gaps.py::' + name
        require(node in cases and ref['module'] == 'src/agentic_systems/' + source, 'M24 probe identity')
        props = cases[node].findall('properties/property')
        expected = dict(source=source, sha256=refs[ref['module']], lines=lines,
                        probe_sha256=sha(files['probes24/test_gaps.py']))
        require(len(props) == 4 and {p.get('name'): p.get('value') for p in props} == expected
                and set(json.loads(ref['target_lines'])) <= {int(n) for n in lines.split(',')}, 'M24 probe trace')
        rows.append(dict(id=identity, diff_sha256=ref['diff_sha256'], mutant_ast=ref['mutant_ast'],
                         node=node, target_lines=ref['target_lines'], **expected, scope=ref['group'],
                         result='CLEAN_ONLY', credit='0', execution_authorized='NO', verdict='UNRESOLVED'))
    require(len(rows) == 8 and {r['node'] for r in rows} == set(cases), 'M24 probe coverage')
    return rows


def _validated_m24(directory, files, report):
    for path, digest in M24_DIGESTS.items():
        with (directory / path).open('rb') as stream:
            data = stream.read(6_000_001)
        require(len(data) <= 6_000_000 and sha(data) == digest, 'M24 evidence changed: ' + path)
        files[path] = data
    review = _review_m24(files)
    witnesses = _witnesses_m24(files)
    probes = _probes_m24(files)
    for name, expected in [('m24-witnesses.csv', witnesses), ('m24-probes.csv', probes)]:
        actual = list(csv.DictReader(io.StringIO(files['certification/' + name].decode())))
        require(actual == expected, 'M24 table drift: ' + name)
    profiles = Counter((x['candidate_test_set'] + '/' + x['review_test_set']) for x in witnesses)
    return dict(report, m24_review=dict(review), m24_witnesses=len(witnesses), m24_profiles=dict(profiles),
                m24_probes=len(probes), m24_credits=0, release_ready=False)


M25_DIGESTS = {
    'certification/m25-independent.csv': '386cd7083b7cb2fad55bc3e9fa39b816e7d98a9dbb237739de23b2dcc4d0a88f',
    'certification/m25-profiles.csv': 'bd77c86007d793909901a3bf9a01684113c9a358cde186d32af7f077a1dbd4c2',
}


def _admission_m25(files):
    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name].decode()))))

    witnesses = table('m24-witnesses.csv')
    native = table('m25-independent.csv')
    profiles = table('m25-profiles.csv')
    previous = table('m11-admission.csv')
    peer = table('m12-register.csv')
    require(set(native) == set(previous) and not native.keys() & profiles.keys()
            and native.keys() | profiles.keys() == witnesses.keys(), 'M25 incomplete partition')
    for identity, item in {**native, **profiles}.items():
        ref = witnesses[identity]
        require(item['reason'] and item['limit'] and item['credit'] == '0' and item['verdict'] == 'UNRESOLVED'
                and item['execution_authorized'] == 'NO' and all(item[k] == ref[k] for k in
                ('node', 'diff_sha256', 'mutant_ast', 'failure_xml')), 'M25 evidence linkage')
    for identity, row in native.items():
        old = previous[identity]
        ref = witnesses[identity]
        latest = peer[identity]['m12_peer'] if old['review'] == 'M11_PENDING_PEER' else old['review']
        require(row['assessment'] == 'DIAGNOSTIC_ONLY' and row['policy'] == 'NOT_ADMITTED'
                and row['score'] == 'NONE' and row['latest_review'] == latest and row['m11_review'] == old['review']
                and row['test_sha256'] == ref['executed_test_sha256']
                and all(row[k] == old[k] for k in ('run', 'position', 'commit', 'preflight', 'dispatch', 'hits',
                        'frame', 'changed_line', 'proof', 'raw_status', 'test_sha256'))
                and all(row[k] == ref[k] for k in ('run', 'commit', 'claim', 'archive', 'preflight',
                        'clean_xml', 'forced_xml', 'generated_sha256'))
                and ref['candidate_test_set'] == ref['review_test_set'] == 'MATCH', 'M25 diagnostic admission')
    require(len({(x['run'], x['position']) for x in native.values()}) == len(native) == 172
            and Counter(x['dispatch'] for x in native.values()) == dict(ONE_DISPATCH=125,
                MULTIPLE_DISPATCHES=41, COUNT_NOT_RECORDED=6), 'M25 native dispatch')
    _profiles_m25(files, profiles, witnesses)
    counts = Counter(x['assessment'] for x in [*native.values(), *profiles.values()])
    require(counts == dict(DIAGNOSTIC_ONLY=172, DIRECT_CLOSURE=19, ARCHIVED_SOURCE=306,
            REVIEW_ONLY=3, JSON_ADAPTER=4, OWNER_ADAPTER=1), 'M25 profile coverage')
    return dict(counts)


def _profiles_m25(files, profiles, witnesses):
    def digest(mapping):
        return sha(json.dumps(mapping, sort_keys=True, separators=(',', ':')).encode())

    git = json.loads(files['certification/m7-profiles.json'])
    original = json.loads(files['certification/m5-sources.json'])
    batches = {}
    for identity, row in profiles.items():
        ref = witnesses[identity]
        batch = row['batch']
        prefix = 'gh-pilot-' + batch + '/'
        if batch not in batches:
            batches[batch] = _members(files[prefix + 'evidence.zip'])['receipt.json']
        receipt = batches[batch]
        tests = receipt['bindings']['test_files']
        name = row['node'].split('::')[0]
        closure = json.loads(row['closure_files'])
        require(name in closure and closure == sorted(set(closure)) and set(closure) <= tests.keys()
                and receipt['commit'] == ref['commit'] and identity in receipt['pilot_ids']
                and row['profile_sha256'] == digest(tests)
                and row['closure_sha256'] == digest({n: tests[n] for n in closure})
                and row['executed_test_sha256'] == ref['executed_test_sha256'] == tests[name], 'M25 test profile')
        candidate = git['candidate_files'].get(name) or ''
        review = git['review_files'].get(name) or ''
        runtime = tests[name]
        if batch == '23-json':
            candidate = review = sha(json.loads(files['certification/m22-ci-source.json'])[name].encode())
            expected = 'JSON_ADAPTER'
        elif batch == '23-owner':
            expected = 'OWNER_ADAPTER'
        elif batch == '05':
            change, = receipt['fixture_preview_delta']
            source = original[batch + '/' + name]['source']
            before = receipt['bindings']['source107'][MODULE]
            runtime = sha(source.replace(before, receipt['generated_sha256']).encode())
            require(change['file'] == name and source.count(before) == 1 and change['before'] == tests[name]
                    and change['after'] == runtime and candidate != review == tests[name], 'M25 fixture delta')
            expected = 'REVIEW_ONLY'
        elif not candidate and not review:
            expected = 'ARCHIVED_SOURCE'
        else:
            require(all(git['candidate_files'].get(n) == tests[n] == git['review_files'].get(n) for n in closure)
                    and batch == '10', 'M25 direct dependencies')
            expected = 'DIRECT_CLOSURE'
        require(row['assessment'] == expected and row['candidate_sha256'] == candidate
                and row['review_sha256'] == review and row['runtime_test_sha256'] == runtime,
                'M25 test binding: ' + batch)


def _validated_m25(directory, files, report):
    for path, digest in M25_DIGESTS.items():
        with (directory / path).open('rb') as stream:
            data = stream.read(2_000_001)
        require(len(data) <= 2_000_000 and sha(data) == digest, 'M25 evidence changed: ' + path)
        files[path] = data
    return dict(report, m25_admission=_admission_m25(files), m25_credits=0, release_ready=False)


M26_DIGESTS = {
    'certification/m26-independent.csv': 'a4c1cbe3b7954c80dce244b8d54c4468b265907b5b62c6834cfa3df2d398fd2f',
    'certification/m26-profiles.csv': '62cf3d60ebc75a1c79031887cb602473c9e460d0aa1e904be0ab2b0b6b92f3bb',
    'certification/m26-ledger.csv': 'b077deee1a760541388e59f2b5711e72aabe21a6dfdbed2984b1e70c7dc0fdeb',
    'certification/m26-runner.json': '517ef4fbe42755d0b470567a4ca3f813ce89c13361939f5a92bb113b7a8d9691',
    'gh-preflight-09/artifacts.json': '981f962ce587b9db43cba920b2d478415749a3a0ecd20bc6b614e24d0b00b564',
    'gh-preflight-09/evidence.zip': 'fb79c0796c6540d7d4219cec495ede352b4bf93fd54bc61625fbc72eda3ad710',
    'gh-preflight-10/artifacts.json': '23ac300accb0399f85477324ffcd43a6721e901184c2d5dda4a4ba7b15721b4d',
    'gh-preflight-10/evidence.zip': 'a26f1d82133af21b24388c09b568ea5aaf0007ffce2f981ce13d13c1edc5829b',
}


def _runner_m26(files, batch, *, source=None):
    path = 'gh-preflight-' + batch + '/'
    data = files[path + 'evidence.zip']
    artifact, = json.loads(files[path + 'artifacts.json'])
    require(artifact['digest'] == 'sha256:' + sha(data) and artifact['size_in_bytes'] == len(data)
            and artifact['name'] == 'mcp-focal-preflight', 'M26 preflight artifact')
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        pre = _members(data)
        require(archive.read('receipt.json') == files[path + 'receipt.json'], 'M26 preflight seal')
    pilot = _members(files['gh-pilot-' + batch + '/evidence.zip'])
    binding = pilot['receipt.json']['bindings']
    src = json.loads(files['certification/m26-runner.json'])[batch] if source is None else source
    raw = src['quality/mcp-isolation-binding.json'].encode()
    require(sha(raw) == binding['binding_sha256'], 'M26 runner binding')
    cfg = json.loads(raw)
    checks = {**cfg['parent_files'], **cfg['focal_helper_files']}
    for name, content in src.items():
        if name != 'quality/mcp-isolation-binding.json':
            require(sha(content.encode()) == checks[name], 'M26 runner source')
    worker = src['scripts/mcp_focal_worker.py']
    parent = src['scripts/mcp_focal_parent.py']
    require(cfg['focal_helper_files'] == binding['helper_files'] and cfg['focal_test_files'] == binding['test_files']
            and 'nodes = [NODE_BY_ID[identity]]' in worker and 'runner.run_tests(mutant_name=identity, tests=nodes)' in worker
            and 'os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"' in worker
            and all(x in parent for x in ('--network=none', '--read-only', '--noconftest', 'cleanup(name)')),
            'M26 isolated invocation')
    mapping, = [ast.literal_eval(t.value) for t in ast.parse(src['scripts/mcp_focal_catalogue.py']).body
                if isinstance(t, ast.Assign) and any(isinstance(k, ast.Name) and k.id == 'NODE_BY_ID' for k in t.targets)]
    ref = json.loads(src['quality/mcp-focal4-reference.json'])
    return pre, pilot, mapping, ref, checks


def _controls_m26(archive, module, config, *, legacy=False):
    part = archive['receipt.json']['modules'][module]
    records = [r for r in archive['junit-records.json'] if r['module'] == module and r['phase'] in ('clean', 'forced')]
    require([r['phase'] for r in records] == ['clean', 'forced'], 'M26 control phases')
    for record in records:
        forced = record['phase'] == 'forced'
        expected = config['nodes'][:1] if forced else config['nodes']
        control = part['controls'][record['phase']]
        xml = base64.b64decode(record['xml_base64'], validate=True)
        require(sha(xml) == control['XML_sha256'] and record['marker'] == ('fail' if forced else '')
                and record['raw_exit'] == control['raw_exit'] == control['failures'] == int(forced)
                and record['dispatch_origin'] == []
                and ('observer_invalid' not in record if legacy else record['observer_invalid'] is False)
                and list(_cases_m18(xml, len(expected), int(forced))) == expected, 'M26 control XML')
        if forced:
            origin, = record['forced_origin']
            require(control['forced_origin'] == [origin] and origin['original'] == config['forced']
                    and origin['node'] == expected[0] and origin['sha256'] == part['generated_sha256']
                    and b'MutmutProgrammaticFailException' in xml, 'M26 forced target')
        else:
            require(record['forced_origin'] == [], 'M26 contaminated baseline')
    return part['controls']['clean']['XML_sha256']


def _cohort_m26(files):
    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name].decode()))))

    doctors = {i: r for i, r in table('m25-independent.csv').items() if r['module'].endswith('/_doctor.py')}
    memory = {i: r for i, r in table('m25-profiles.csv').items() if r['assessment'] == 'DIRECT_CLOSURE'}
    drows, mrows = table('m26-independent.csv'), table('m26-profiles.csv')
    require(len(doctors) == 23 and set(doctors) == set(drows) and len(memory) == 19 and set(memory) == set(mrows)
            and not doctors.keys() & memory.keys(), 'M26 cohort drift')
    w = table('m24-witnesses.csv')
    index = table('m11-index.csv')
    pair = json.loads(files['certification/m3-pairs.json'])['pairs']['src/agentic_systems/_context.py']
    proofs = _unique(pair['proofs'])
    peers = {n: table(f'm{n}-' + ('admission.csv' if n == 7 else 'independent.csv')) for n in (7, 8, 12)}
    anchors = {}
    rows = []
    for batch, module, selected in [('09', '_context', {}), ('09', '_doctor', drows), ('10', '_context', mrows)]:
        if batch not in anchors:
            anchors[batch] = _runner_m26(files, batch)
        pre, pilot, mapping, refs, checks = anchors[batch]
        config = refs[module]
        require(pre['receipt.json']['modules'][module]['generated_sha256'] ==
                pilot['receipt.json']['modules'][module]['generated_sha256'], 'M26 generated drift')
        clean = _controls_m26(pre, module, config)
        baseline = _controls_m26(pilot, module, config)
        receipt = pilot['receipt.json']
        bindings = receipt['bindings']
        generated = receipt['modules'][module]['generated_sha256']
        if not selected:
            shared = (set(config['nodes']), generated, bindings, clean, baseline)
            continue
        records = {r['phase']: r for r in pilot['junit-records.json'] if r['module'] == module}
        for identity, item in selected.items():
            ref = w[identity]
            record = records[identity]
            origin, = record['dispatch_origin']
            node = mapping[identity]
            name, test = node.split('::')
            position = receipt['pilot_ids'].index(identity) + 1
            require(origin['original'] == identity.rsplit('.', 1)[1].rsplit('_', 1)[0] + '_orig'
                    and type(origin['hits']) is int and origin['hits'] > 0
                    and ref['preflight'] == sha(files['gh-preflight-' + batch + '/receipt.json']),
                    'M26 dispatch family')
            require(item['credit'] == '0' and item['verdict'] == 'UNRESOLVED' and item['execution_authorized'] == 'NO'
                    and item['reason'] and item['limit'] and item['node'] == node == ref['node'] == origin['node']
                    and item['failure_xml'] == ref['failure_xml'] and item['mutant_ast'] == ref['mutant_ast']
                    and item['diff_sha256'] == ref['diff_sha256'] and int(item['hits']) == origin['hits']
                    and ref['generated_sha256'] == generated and baseline == ref['clean_xml']
                    and origin['marker'] == identity and origin['target'] == identity.rsplit('.', 1)[1],
                    'M26 identity or provenance')
            xml = base64.b64decode(record['xml_base64'], validate=True)
            require(sha(xml) == item['failure_xml'], 'M26 failure hash')
            trace = _cases_m18(xml, 1, 1)[node].find('failure').text
            frames = re.findall(r'File "([^"]+)", line (\d+), in ([^\n]+)', trace)
            target = [line for path, line, fn in frames if path == origin['source'] and fn == origin['target']]
            test_lines = [line for path, line, fn in frames if path == '/opt/project/mutants/' + name
                          and fn == test.split('[')[0]]
            require(test_lines and len(target) <= origin["hits"], 'M26 test frame')
            overlap = ''
            if module == '_doctor':
                old = doctors[identity]
                effect = identity.rsplit('.', 1)[1] in {f'x__requirements__mutmut_{n}' for n in (8, 26, 52, 54)}
                require(item['assessment'] == ('CONFIRMED_EFFECT' if effect else 'CONFIRMED_SCOPED')
                        and item['witness'] and item['contract'] and item['m25_review'] == old['latest_review'],
                        'M26 Doctor scope')
                require(item['admission'] == 'DIAGNOSTIC_ONLY' and item['score'] == 'NONE'
                        and item['policy'] == 'NOT_ADMITTED' and item['position'] == str(position)
                        and item['source_sha256'] == bindings['source107'][old['module']]
                        and old['catalogue_generated'] == generated and origin['hits'] == 1
                        and item['witness'] in trace and item['test_line'] in test_lines
                        and item['generated_frame_line'] == (target[0] if target else '')
                        and item['terminal_line'] == frames[-1][1] and item['terminal_file'] == frames[-1][0].split('/')[-1]
                        and all(item[k] == old[k] for k in ('frame', 'terminal_frame', 'changed_line', 'clean_xml',
                                 'forced_xml', 'forced_node', 'commit', 'claim', 'archive', 'preflight', 'test_sha256')),
                        'M26 Doctor evidence')
                review = 'M25'
            else:
                proof = proofs[identity]
                require(item['assessment'] == 'ISOLATED_NODE' and item['clean_position'] == str(config['nodes'].index(node) + 1)
                        and item['attempt_position'] == str(position) and item['pre_clean_xml'] == clean
                        and item['pilot_clean_xml'] == baseline and item['worker_sha256'] == checks['scripts/mcp_focal_worker.py']
                        and item['parent_sha256'] == checks['scripts/mcp_focal_parent.py']
                        and proof['function_sha256'] == index[identity]['function_sha256']
                        and proof['diff_sha256'] == ref['diff_sha256'] and proof['mutant_ast_sha256'] == ref['mutant_ast']
                        and generated == pair['pilot_sha256'] == shared[1], 'M26 Memory evidence')
                stage, = [n for n, group in peers.items() if identity in group]
                earlier = peers[stage][identity]
                require(earlier['xml_sha256'] == ref['failure_xml'] and earlier['node'] == node
                        and earlier['diff_sha256'] == ref['diff_sha256'], 'M26 prior review')
                review = 'M' + str(stage)
                if node in shared[0]:
                    require(shared[2]['test_files'][name] == bindings['test_files'][name]
                            and all(shared[2][k] == bindings[k] for k in ('source107', 'OCI', 'lock_sha256')),
                            'M26 cross-run context')
                    overlap = shared[3] + '/' + shared[4]
            rows.append(dict(id=identity, diff_sha256=item['diff_sha256'], mutant_ast=item['mutant_ast'],
                node=node, run=ref['run'], position=str(position), hits=item['hits'], review=review,
                preflight_clean=clean, pilot_clean=baseline, additional_clean_pair=overlap,
                forced_family=config['forced'], same_family=str(config['forced'] == origin['original']),
                dispatch_family=origin['original'], target_lines=','.join(target),
                failure_xml=item['failure_xml'], assessment=item['assessment'], credit='0', verdict='UNRESOLVED',
                execution_authorized='NO'))
    return sorted(rows, key=lambda row: row['id'])


def _validated_m26(directory, files, report):
    for path, digest in M26_DIGESTS.items():
        with (directory / path).open('rb') as stream:
            data = stream.read(1_000_001)
        require(len(data) <= 1_000_000 and sha(data) == digest, 'M26 evidence changed: ' + path)
        files[path] = data
    rows = _cohort_m26(files)
    supplied = list(csv.DictReader(io.StringIO(files['certification/m26-ledger.csv'].decode())))
    require(supplied == rows, 'M26 ledger drift')
    counts = Counter(row['assessment'] for row in rows)
    memory = [row for row in rows if row['assessment'] == 'ISOLATED_NODE']
    require(counts == dict(CONFIRMED_EFFECT=4, CONFIRMED_SCOPED=19, ISOLATED_NODE=19)
            and Counter(row['hits'] for row in memory) == {'1': 10, '2': 6, '3': 3}
            and sum(bool(row['target_lines']) for row in memory) == 12
            and sum(bool(row['additional_clean_pair']) for row in rows) == 8
            and sum(row['same_family'] == 'True' for row in rows) == 8, 'M26 evidence scope')
    return dict(report, m26_review=dict(counts), m26_credits=0, release_ready=False)


M27_DIGESTS = {
    'certification/m27-independent.csv': '363792c7c12b92df561a23cd5f3c75aad1ca7f699e8109daed183d473941c3a8',
    'certification/m27-profiles.csv': 'c4876f68a2cefd1f72708eeff41d4369decaee65a8d8482761d4930bf147bb57',
    'certification/m27-ledger.csv': '9502b6b6e8c086af349097b5490c058cfbfc13ad6121f6ed53767b77d1924e2e',
    'certification/m27-register.csv': '17526d26715854907c60d50168fc963d0e236c167a9fd9a804d0169960209b78',
    'certification/m27-runner-06.json': '35597cc082939d1e9ef11d344103fcc06862e289711cf3d82eda6bff73199611',
    'gh-preflight-06/artifacts.json': 'eca9e4ac67b229253fe2f4368df88c0cd1ffb7b310ed9f3b3246b2191df020e5',
    'gh-preflight-06/evidence.zip': 'f91e8051e57c4918a592004664aca74251ec1dfa39a9cdedd7ecabcd8f7b4a43',
    'certification/m27-runner-11.json': 'ec8c25e6c304459ee81dab602b81f7f9f64ac942bb75b02727fd69e063933a6b',
    'gh-preflight-11/artifacts.json': '34300cf8ef38e59230b91feddadcbccd358c57c8388dd35a30b4d4d705ac354d',
    'gh-preflight-11/evidence.zip': '0f240a5fc5af5d466b5efd9303fc4480cbe01a33d98e205711cba820e71e2046',
    'certification/m27-runner-12.json': 'c394a2fb9d553af0f2fb65fb97d6a565347c3d04ce7eb035a7aea1f5044fffe6',
    'gh-preflight-12/artifacts.json': 'd1ecb508f8482b547c9647680ee4ef8bd12967d9fdf8c75f5af331307db9b62e',
    'gh-preflight-12/evidence.zip': 'cde057aca1afadfe6e09fdecc826539a5b49756751d422af8c1819ce1988e4c5',
    'certification/m27-runner-13.json': '5c294ecc415a495a97d36a927ca1c7a5c1c8bb5689b777e0cd534a7fa4610adc',
    'gh-preflight-13/artifacts.json': '9257a6d97c4b62a7c641a65ab2fa2f279eed8692b8045f9355ac0d94e7cdbbd2',
    'gh-preflight-13/evidence.zip': '916eb891b9f6afe0a41ec1307aa27a0522f36889e7a7ef357bc5b78fd60ad3d3',
    'certification/m27-runner-14.json': 'ce3cb068ed38d81ca4cb3a3fb0fd96a27fe675e4794433ff313e18d55c27009a',
    'gh-preflight-14/artifacts.json': '62452b158e2c30e993876962941258d10394b3d40bf605c2c5d7e2c08d777bea',
    'gh-preflight-14/evidence.zip': '3ead2781e66fd2fda719b932e4de0ecf71d2444abf848a605678905ae0e9cf46',
}


def _batch_m27(files, batch):
    if batch in ('09', '10'):
        return _runner_m26(files, batch)
    source = json.loads(files[f'certification/m27-runner-{batch}.json'])
    pre, pilot, mapping, refs, checks = _runner_m26(files, batch, source=source)
    if batch == '06':
        # The six skill tests predate the per-module envelope and hit counter.
        parent = ast.parse(source['scripts/mcp_focal_parent.py'])
        nodes, = [ast.literal_eval(t.value) for t in parent.body if isinstance(t, ast.Assign)
                  and any(isinstance(k, ast.Name) and k.id == 'NODES' for k in t.targets)]
        refs = {'_tools': dict(refs, nodes=nodes, forced='x_load_skill__mutmut_orig')}
        for data in (pre, pilot):
            r = data['receipt.json']
            require('modules' not in r and r['fixture_preview_delta'] == [], 'M27 unexpected legacy profile')
            data['receipt.json'] = dict(r, modules={'_tools': dict(controls=r['controls'],
                                                                 generated_sha256=r['generated_sha256'])})
            records = data['junit-records.json']
            require(all('module' not in x and 'observer_invalid' not in x for x in records), 'M27 legacy schema')
            data['junit-records.json'] = [dict(x, module='_tools') for x in records]
    return pre, pilot, mapping, refs, checks


def _selection_m27(files):
    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name].decode()))))

    witnesses = table('m24-witnesses.csv')
    native = {i: r for i, r in table('m25-independent.csv').items() if not r['module'].endswith('/_doctor.py')}
    archived = {i: r for i, r in table('m25-profiles.csv').items() if r['assessment'] == 'ARCHIVED_SOURCE'}
    require(len(native) == 149 and len(archived) == 306 and not native.keys() & archived.keys(), 'M27 partition')
    return witnesses, native, archived


def _audit_m27(files):
    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name].decode()))))

    witnesses, native, archived = _selection_m27(files)
    previous = table('m15-register.csv')
    admitted = table('m7-admission.csv')
    index = table('m11-index.csv')
    catalogue = json.loads(files['catalogue/catalogue.json'])
    pairs = json.loads(files['certification/m3-pairs.json'])['pairs']
    proofs = {k: _unique(v['proofs']) for k, v in pairs.items()}
    rows = {}
    for batch in ('06', '09', '10', '11', '12', '13', '14'):
        pre, pilot, mapping, refs, checks = _batch_m27(files, batch)
        receipt = pilot['receipt.json']
        before = pre['receipt.json']
        require(before['pilot_ids'] == receipt['pilot_ids'] and before['selected4'] == receipt['selected4']
                and set(before['bindings']) == set(receipt['bindings'])
                and all(v == before['bindings'][k] for k, v in receipt['bindings'].items() if k != 'binding_sha256'),
                'M27 preflight binding')
        run = str(json.loads(files[f'gh-pilot-{batch}/run.json'])['id'])
        records = {r['phase']: r for r in pilot['junit-records.json'] if r['phase'] not in ('clean', 'forced')}
        controls = {}
        for position, identity in enumerate(receipt['pilot_ids'], 1):
            if identity not in native and identity not in archived:
                continue
            ref = witnesses[identity]
            if ref['run'] != run:
                # Three owner variants have an earlier, passing observation in batch 13.
                require(batch == '13' and identity.rsplit('_', 1)[1] in ('93', '140', '244')
                        and archived[identity]['batch'] == '14' and records[identity]['raw_exit'] == 0,
                        'M27 unexpected superseded observation')
                continue
            mod = identity.split('.')[1]
            module = index[identity]['module']
            part = receipt['modules'][mod]
            generated = part['generated_sha256']
            if mod not in controls:
                require(generated == pre['receipt.json']['modules'][mod]['generated_sha256'],
                        'M27 generated module changed')
                require(pre['receipt.json']['modules'][mod]['controls']['forced']['forced_origin'] ==
                        part['controls']['forced']['forced_origin'], 'M27 forced origin drift')
                controls[mod] = (_controls_m26(pre, mod, refs[mod], legacy=batch == '06'),
                                 _controls_m26(pilot, mod, refs[mod], legacy=batch == '06'))
            clean, baseline = controls[mod]
            node = mapping[identity]
            item = records[identity]
            forced = part['controls']['forced']
            sentinel, = forced['forced_origin']
            origin, = item['dispatch_origin']
            failure = base64.b64decode(item['xml_base64'], validate=True)
            require(identity not in rows and ref['failure_xml'] == sha(failure) and ref['node'] == node
                    and ref['clean_xml'] == baseline and ref['forced_xml'] == forced['XML_sha256']
                    and ref['generated_sha256'] == origin['sha256'] == generated
                    and origin['node'] == node and origin['marker'] == item['marker'] == identity
                    and origin['original'] == identity.split('.')[-1].rsplit('_', 1)[0] + '_orig'
                    and node in refs[mod]['nodes'] and set(_cases_m18(failure, 1, 1)) == {node}
                    and item['module'] == mod and item['raw_exit'] == 1, 'M27 failure provenance')
            if generated == catalogue['generated_sha256'][module]:
                require(mod == '_mcp', 'M27 unexpected direct match')
                relation = 'EXACT_MODULE'
            else:
                pair = pairs[module]
                proof = proofs[module][identity]
                require(pair['catalogue_sha256'] == catalogue['generated_sha256'][module]
                        and pair['pilot_sha256'] == generated and proof['diff_sha256'] == ref['diff_sha256']
                        and proof['function_sha256'] == index[identity]['function_sha256']
                        and proof['mutant_ast_sha256'] == ref['mutant_ast'], 'M27 M3 identity')
                relation = 'M3_PAIR'
            old = previous[identity]
            decisions = [old[k] for k in ['peer', *(f'm{n}_peer' for n in range(9, 16))] if old[k]]
            if decisions:
                review, = decisions
                require(review in ('CONFIRMED_EFFECT', 'CONFIRMED_SCOPED'), 'M27 prior review')
            else:
                m7 = admitted[identity]
                require(m7['xml_sha256'] == ref['failure_xml'] and m7['node'] == node and m7['run'] == run,
                        'M27 prior witness')
                review = 'M7_ADMISSION'
            same = sentinel['original'] == origin['original']
            require(same or sentinel['node'] != node, 'M27 mismatched family')
            scope = 'NODE_AND_FAMILY' if sentinel['node'] == node else 'FAMILY' if same else 'MODULE'
            hits = origin.get('hits')
            require(('hits' not in origin if batch == '06' else type(hits) is int and hits > 0)
                    and (origin.get('reached') is True if batch in ('13', '14') else 'reached' not in origin),
                    'M27 dispatch schema')
            bindings = receipt['bindings']
            rows[identity] = dict(id=identity, diff_sha256=ref['diff_sha256'], mutant_ast=ref['mutant_ast'],
                cohort='NATIVE' if identity in native else 'ARCHIVED', batch=batch, run=run, position=str(position),
                node=node, generated_sha256=generated, relation=relation, review=review, forced_scope=scope,
                forced_node=sentinel['node'], forced_family=sentinel['original'], hits='' if hits is None else str(hits),
                reached='RECORDED' if 'reached' in origin else 'NOT_RECORDED', pre_clean_xml=clean,
                pilot_clean_xml=baseline, forced_xml=forced['XML_sha256'], failure_xml=ref['failure_xml'],
                clean_position=str(refs[mod]['nodes'].index(node) + 1),
                worker_sha256=checks['scripts/mcp_focal_worker.py'], parent_sha256=checks['scripts/mcp_focal_parent.py'],
                lock_sha256=bindings['lock_sha256'],
                helper_sha256=bindings['test_files']['tests/current/native221/test_native_adaptation_contracts.py'],
                credit='0', verdict='UNRESOLVED', execution_authorized='NO')
    require(rows.keys() == native.keys() | archived.keys() and len({x['failure_xml'] for x in rows.values()}) == 455,
            'M27 incomplete audit')
    return [rows[i] for i in sorted(rows)]


def _register_m27(files, rows):
    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name].decode()))))

    witnesses, native, archived = _selection_m27(files)
    ledger = _unique(rows)
    earlier = table('m26-ledger.csv')
    preparation = table('m25-profiles.csv')
    jaca, profiles = table('m27-independent.csv'), table('m27-profiles.csv')
    require(native.keys() == jaca.keys() and archived.keys() == profiles.keys()
            and not ledger.keys() & earlier.keys(), 'M27 peer cohort')
    catalogue = json.loads(files['catalogue/catalogue.json'])
    pairs = json.loads(files['certification/m3-pairs.json'])['pairs']
    proofs = {k: _unique(v['proofs']) for k, v in pairs.items()}
    index = table('m11-index.csv')
    batches = {}
    labels = {}
    merged = []
    for identity, ref in sorted(witnesses.items()):
        if identity in ledger:
            record = ledger[identity]
            batch = record['batch']
            peer = jaca[identity] if identity in jaca else profiles[identity]
            require(all(peer[k] == record[k] for k in ('id', 'node', 'diff_sha256', 'mutant_ast', 'failure_xml',
                    'credit', 'verdict', 'execution_authorized', 'hits')) and peer['reason'] and peer['limit'],
                    'M27 peer identity')
            if identity in native:
                prior = native[identity]
                require(all(peer[k] == prior[k] for k in ('run', 'position', 'module', 'dispatch', 'frame',
                        'changed_line', 'terminal_frame', 'm11_review', 'latest_review', 'clean_xml', 'forced_xml',
                        'generated_sha256', 'source_sha256', 'test_sha256', 'claim', 'archive', 'preflight',
                        'score', 'policy', 'forced_node')) and peer['latest_review'] == record['review']
                        and peer['admission'] == 'DIAGNOSTIC_ONLY', 'M27 native linkage')
            else:
                require(all(peer[k] == record[k] for k in ('batch', 'clean_position', 'helper_sha256',
                        'worker_sha256', 'parent_sha256', 'lock_sha256', 'pre_clean_xml', 'pilot_clean_xml'))
                        and peer['attempt_position'] == record['position']
                        and peer['executed_test_sha256'] == ref['executed_test_sha256']
                        and peer['assessment'] == ('ARCHIVE_REACHED' if record['reached'] == 'RECORDED'
                                                   else 'ARCHIVE_DISPATCH'), 'M27 archived linkage')
            stage = 'M27'
        elif identity in earlier:
            peer = earlier[identity]
            batch = '09' if peer['review'] == 'M25' else '10'
            stage = 'M26'
        else:
            peer = preparation[identity]
            batch = peer['batch']
            require(batch in ('05', '23-json', '23-owner'), 'M27 unknown preparation')
            stage = 'M25'
        if batch not in batches:
            prefix = 'gh-pilot-' + batch + '/'
            data = _members(files[prefix + 'evidence.zip'])
            batches[batch] = (str(json.loads(files[prefix + 'run.json'])['id']), data['receipt.json'],
                              {r['phase']: r for r in data['junit-records.json']})
        run, receipt, records = batches[batch]
        module = index[identity]['module']
        part = receipt['modules'][identity.split('.')[1]] if 'modules' in receipt else receipt
        item = records[identity]
        forced, = part['controls']['forced']['forced_origin']
        active, = item['dispatch_origin']
        family = forced['original'] == active['original']
        scope = 'NODE_AND_FAMILY' if family and forced['node'] == ref['node'] else 'FAMILY' if family else 'MODULE'
        raw = base64.b64decode(item['xml_base64'], validate=True)
        require(ref['run'] == run and active['node'] == peer['node'] == ref['node']
                and sha(raw) == peer['failure_xml'] == ref['failure_xml'] and item['raw_exit'] == 1,
                'M27 superseded result')
        if identity in native:
            trace = _cases_m18(raw, 1, 1)[ref['node']].find('failure').text
            require(peer['witness'] and peer['witness'] in trace
                    and peer['function_sha256'] == index[identity]['function_sha256'], 'M27 native witness')
        generated = part['generated_sha256']
        require(ref['generated_sha256'] == generated, 'M27 historical generator')
        relation = 'EXACT_MODULE'
        if catalogue['generated_sha256'][module] != generated:
            proof = proofs[module][identity]
            require(pairs[module]['pilot_sha256'] == generated and proof['diff_sha256'] == ref['diff_sha256']
                    and proof['mutant_ast_sha256'] == ref['mutant_ast']
                    and proof['function_sha256'] == index[identity]['function_sha256'], 'M27 historical AST')
            relation = 'M3_PAIR'
        if identity in ledger:
            require(relation == record['relation'] and scope == record['forced_scope'], 'M27 inconsistent control')
        labels[identity] = peer['assessment']
        merged.append(dict(id=identity, stage=stage, batch=batch, run=run, node=ref['node'], failure_xml=ref['failure_xml'],
                      diff_sha256=ref['diff_sha256'], mutant_ast=ref['mutant_ast'], relation=relation, forced_scope=scope,
                      assessment=labels[identity], hits=str(active.get('hits', '')), reached=ref['dispatch'],
                      input_test_sha256=ref['executed_test_sha256'],
                      runtime_test_sha256=preparation[identity]['runtime_test_sha256'] if identity in preparation
                      else ref['executed_test_sha256'], score=ref['score'], credit='0', verdict='UNRESOLVED',
                      execution_authorized='NO'))
    require(Counter(x['stage'] for x in merged) == dict(M25=8, M26=42, M27=455)
            and Counter(x['relation'] for x in merged) == dict(EXACT_MODULE=332, M3_PAIR=173)
            and len({x['failure_xml'] for x in merged}) == len(merged) == 505, 'M27 consolidated coverage')
    return merged


def _validated_m27(directory, files, report):
    for path, digest in M27_DIGESTS.items():
        with (directory / path).open('rb') as stream:
            data = stream.read(2_000_001)
        require(len(data) <= 2_000_000 and sha(data) == digest, 'M27 evidence changed: ' + path)
        files[path] = data
    rows = _audit_m27(files)
    register = _register_m27(files, rows)
    for name, expected in [('m27-ledger.csv', rows), ('m27-register.csv', register)]:
        supplied = list(csv.DictReader(io.StringIO(files['certification/' + name].decode())))
        require(supplied == expected, 'M27 table drift: ' + name)
    controls = Counter(r['forced_scope'] for r in rows)
    require(controls == dict(NODE_AND_FAMILY=81, FAMILY=247, MODULE=127), 'M27 control scope')
    return dict(report, m27_controls=dict(controls), m27_reviewed=len(rows), m27_distinct=len(register),
                m27_credits=0, release_ready=False)


M28_DIGESTS = {
    'certification/m28-lineage.json': 'eaf3915596dd0f88f2e3e046cd8e2c7620bb4fe0cafedf0150b0d27ee0545eaf',
    'certification/m28-independent.csv': 'bff62a697d6910c6b4079b0b2cc2cae2381a4a7838eb65509ce5931ffabb17df',
    'certification/m28-profiles.csv': '1f55d62eddbc41e68526dc9f0bd6fcc049e51a8991250d213461b773350f3378',
    'certification/m28-ledger.csv': 'f71283f737d693797a67731d8902a592283b54ba4937127a1708b7054213fd2f',
    'certification/m28-baseline.csv': '2a084cfb4cd818d05b86a8db4517906a7a7e629b3b8936e9557eeb28bb660d1b',
    'gh-pilot-09/approvals.json': '22c4460c897766510469fe99cf0f4f5c73ac364797aa0ebf19927a56a1cf8eb1',
    'gh-pilot-09/artifacts.json': 'aec963ca376f878234bf492c5c888830538c9f927f9bf3c1bb15bcabf492e80a',
    'gh-pilot-09/steps.json': '64ea188ca4b5ca5f580acc1133ef2960b6eb5f5cee2c7d5a48c23a222983f5c6',
    'gh-pilot-09/exit.json': 'e7cfbdd90331450a627f3f57e74fe76727913dc353cad269f1b1623ec2f97dbe',
    'gh-pilot-09/verified-download.json': '6b133e708c66029ec29fb967209532a87bafc7b8ef978aa6af59dd67a6d4ffaf',
    'gh-pilot-13/approvals.json': '22c4460c897766510469fe99cf0f4f5c73ac364797aa0ebf19927a56a1cf8eb1',
    'gh-pilot-13/artifacts.json': '8e12fdabcb18d566fc184e5c467bb4609c9e777f8b325c93e0f90a2957b433ba',
    'gh-pilot-13/steps.json': '64ea188ca4b5ca5f580acc1133ef2960b6eb5f5cee2c7d5a48c23a222983f5c6',
    'gh-pilot-13/exit.json': 'ff17f7b813175c72cc670d205132d4cbfcf39028e565ed67d940e9b8579cc6c3',
    'gh-pilot-13/verified-download.json': '9da5fd00d18f92fc94c9bf8f51c54ce928ee00d9eee7a9cf81dc5fe19f3df49a',
    'gh-preflight-09/run.json': '7423bf26d7c97d63b20fc49279aa6954577fe7faa2d6b7b9901450caf09386bb',
    'gh-preflight-13/run.json': 'eb9d8c96ab59f103eaa3b042584d64bbc20029d7692de79cdec69a139696500f',
    'gh-quality-03/artifacts.json': 'cab3db8a080817dce1c3e13064ec5346e87a3496e794948808155568f32a9663',
    'gh-quality-03/final-state.json': '5c20a543917cb5df100a37835d81c137a73fdb96584ab23198339bcee1ebc2f3',
    'gh-quality-03/job-results.json': 'd46122c15570f03d4d6b12172c71ff91c3255663bc8c32c2c07d7038cfac61c5',
    'certification/m28-ci/mcp-minimal-mcp-minimal.xml': '78397ee4f3fa845edc5cee37e78736bfbc20954034149cf03ce7dd0e4b709058',
    'certification/m28-ci/offline-python-3.10-installed-mcp-tests.xml': 'ac7e5282083a924def04025a50e45333669c00309e6792bfd2fb450e872f8ac5',
    'certification/m28-ci/offline-python-3.10-installed-tests.xml': 'ad2f9e89d9a4c8b929c1eae71ca25a141470c235fca15ed081b611e532187d84',
    'certification/m28-ci/offline-python-3.10-source-mcp-tests.xml': '2211fc32046b2e964e0f3247565f2ab388a1f865c86127073ab4687c8063a22e',
    'certification/m28-ci/offline-python-3.10-source-tests.xml': '7abcd35cfbcce8619236cc783b1fb6995a0c39a4e2766bd558eb241e7add8ae3',
    'certification/m28-ci/offline-python-3.11-installed-mcp-tests.xml': '0f0d1e30625020faa8b62c2b72203b408a0aba0014d9a181d6da9b4a04de9951',
    'certification/m28-ci/offline-python-3.11-installed-tests.xml': '6c1bd50ea1f328931618dc604eceb7029c8c7000f85065d7ca42cc2278c8f0d8',
    'certification/m28-ci/offline-python-3.11-source-mcp-tests.xml': 'd5a96ba68cdf10990b295d6959d162ec35364df468c456de97ce0ceacb9a41d4',
    'certification/m28-ci/offline-python-3.11-source-tests.xml': '50ebc5716dffeb17ef3245d903943676c1f8d36148430b7ffa7a907a419f242a',
    'certification/m28-ci/offline-python-3.12-installed-mcp-tests.xml': 'd7e279eb69cfca8cc809d8c2ce939cd14b912e5f9392eeffd6567e219f986864',
    'certification/m28-ci/offline-python-3.12-installed-tests.xml': '7e54831ea6cf5c70e81d8c502b9af38dcd68a713013d38c9569346a8a28198f0',
    'certification/m28-ci/offline-python-3.12-source-mcp-tests.xml': '7e927373704b89b88de09450a4fe4a834fa27b92b2e7f70b776a9fd79d8f1a3d',
    'certification/m28-ci/offline-python-3.12-source-tests.xml': 'db5e96c1b160b4ea86e4a6f596c90eedb639353ffc72f50bf977a123a8581663',
    'certification/m28-ci/offline-python-3.13-installed-mcp-tests.xml': '6d461a010a8fc6a897ea4ff68842e8bf3d95f04ee4785b1ab252f2de520cdda9',
    'certification/m28-ci/offline-python-3.13-installed-tests.xml': '31179d016f8383017538017bb3c492734fd4ea676e21420e6bbb626f2ccbdcdd',
    'certification/m28-ci/offline-python-3.13-source-mcp-tests.xml': 'ba600c3239f006f4631c64156a308b7adc6622d710e069729c4c76f77e1414aa',
    'certification/m28-ci/offline-python-3.13-source-tests.xml': '4e6c8eb97dbe6ccf4591c3cb7fc10aab27b57d4c1d6d3185f13cf66a73a4b40d',
    'certification/m28-ci/offline-python-3.14-installed-mcp-tests.xml': '547e40efd06e3908092be3c3f7454a20f8728040594ca06bb4d3b968207f7766',
    'certification/m28-ci/offline-python-3.14-installed-tests.xml': 'c1c69cdaa7314dc97ba28fd26e1e2585e06c9e08b5b474b69e53a2d7f4565acf',
    'certification/m28-ci/offline-python-3.14-source-mcp-tests.xml': '5e86253e8e8af83746851362a4c1dee633d4108204d43b2a0df4d24111327917',
    'certification/m28-ci/offline-python-3.14-source-tests.xml': '3156ad7c94f048b96c3088d4ce11d309c312d35cad030f08bff1099f50caafea',
}


def _provenance_m28(files, batch):
    folder = 'gh-pilot-' + batch + '/'
    path = 'gh-preflight-' + batch + '/'
    data = json.loads(files['certification/m28-lineage.json'])[batch]
    parent = json.loads(files[path + 'run.json'])
    run = json.loads(files[folder + 'run.json'])
    workflow = '.github/workflows/mcp-preflight-only.yml'
    binding = 'quality/mcp-isolation-binding.json'
    approval = 'scripts/mcp_focal_approval.py'
    controller = 'scripts/mcp_focal_parent.py'
    require(parent['conclusion'] == 'success' and run['conclusion'] == 'failure'
            and data['parent'] == parent['head_sha'] and data['child'] == run['head_sha']
            and parent['head_branch'] == run['head_branch'] and parent['updated_at'] <= run['created_at']
            and all(x['event'] == 'push' and x['run_attempt'] == 1 and x['path'] == workflow
                    and x['status'] == 'completed' for x in (parent, run)), 'M28 run lineage')
    pre = json.loads(files[path + 'receipt.json'])
    seal = sha(files[path + 'receipt.json'])
    report = _members(files[folder + 'evidence.zip'])['receipt.json']
    changed = {workflow, binding, approval, controller}
    require(set(data['changes']) == set(data['parent_delta']) == set(data['child_delta']) == changed,
            'M28 unexpected child')
    expected = data['parent_delta'][binding]
    for field, receipt in [('parent_delta', pre), ('child_delta', report)]:
        delta = data[field]
        cfg = json.loads(delta[binding])
        require(sha(delta[binding].encode()) == receipt['bindings']['binding_sha256']
                and cfg['focal_test_files'] == receipt['bindings']['test_files']
                and cfg['focal_helper_files'] == receipt['bindings']['helper_files']
                and cfg['approved_reviewer_ids'] and cfg['pilot_enabled'] is True, 'M28 binding')
        for key in (approval, controller):
            current = sha(delta[key].encode())
            require(current == cfg['parent_files'][key], 'M28 unbound helper')
            if field == 'child_delta':
                old = sha(data['parent_delta'][key].encode())
                require(old != current and expected.count(old) == 1, 'M28 helper delta')
                expected = expected.replace(old, current)
    gate = data['child_delta'][approval]
    flow = data['child_delta'][workflow]
    require(expected == data['child_delta'][binding]
            and all(x in gate and x in flow for x in (seal, str(parent['id']), parent['head_sha'], run['head_branch']))
            and 'environment: mcp-focal-pilot' in flow and "github.run_attempt == '1'" in flow
            and flow.count('--pilot') == 1 and 'actual required human approval history absent' in gate
            and 'in cfg["approved_reviewer_ids"]' in gate and 'mcp-focal-pilot' in gate, 'M28 protected job')
    approvals = json.loads(files[folder + 'approvals.json'])
    require(any(x['state'] == 'approved' and 'mcp-focal-pilot' in x['environments'] for x in approvals),
            'M28 missing approval status')
    steps = json.loads(files[folder + 'steps.json'])
    require([s['name'] for s in steps if s['conclusion'] == 'failure'] ==
            ['Run python3 scripts/mcp_isolation_prepare.py --pilot'] and
            all(sum(mark in s['name'] and s['conclusion'] == 'success' for s in steps) == 1
                for mark in ('Verify human review', 'Verify actual human review', '--cleanup'))
            and sum('actions/upload-artifact@' in s['name'] and s['conclusion'] == 'success' for s in steps) == 2
            and [x['message'] for x in json.loads(files[folder + 'exit.json']) if x['annotation_level'] == 'failure']
            == ['Process completed with exit code 2.'], 'M28 diagnostic exit')
    meta = json.loads(files[folder + 'artifacts.json'])
    download = json.loads(files[folder + 'verified-download.json'])
    require(len(meta) == 2 and len({x['id'] for x in meta}) == 2, 'M28 artifact set')
    for key, name in [('claim.zip', 'mcp-focal-claim-' + seal), ('evidence.zip', 'mcp-focal-pilot-results')]:
        artifact, = [a for a in meta if a['name'] == name]
        raw = files[folder + key]
        require(artifact['size_in_bytes'] == len(raw) and artifact['digest'] == 'sha256:' + sha(raw),
                'M28 pilot artifact')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        require(download == dict(run_id=run['id'], artifact_id=artifact['id'], digest=sha(raw),
                                receipt_sha256=sha(archive.read('receipt.json'))), 'M28 result seal')
    return _members(raw)['junit-records.json']


def _baseline_m28(files, nodes, references):
    prefix = 'gh-quality-03/'
    quality = json.loads(files[prefix + 'final-state.json'])
    inventory = json.loads(files[prefix + 'artifacts.json'])
    jobs = json.loads(files[prefix + 'job-results.json'])
    require(quality['head_sha'] == inventory['commit'] == jobs['rev'] == BASE
            and quality['id'] == inventory['id'] == jobs['id'] and quality['status'] == 'completed'
            and quality['conclusion'] == jobs['conclusion'] == 'success' and quality['run_attempt'] == 1
            and quality['path'] == '.github/workflows/quality.yml'
            and len(jobs['jobs']) == 11 and all(j['conclusion'] == 'success' for j in jobs['jobs']),
            'M28 historical CI')
    require(len(nodes) == 12, 'M28 native nodes')
    rows = []
    require(len(references) == 2, 'M28 reference nodes')
    labels = [f'offline-python-3.{minor}' for minor in range(10, 15)] + ['mcp-minimal']
    for label in labels:
        info, = [a for a in inventory['artifacts'] if a['name'] == label]
        minimal = label == 'mcp-minimal'
        version = '' if minimal else label.split('-')[-1]
        if not minimal:
            require(any(j['name'] == f'offline ({version})' for j in jobs['jobs']), 'M28 missing job')
        for mode in (['minimal'] if minimal else ['source', 'installed']):
            for group, selected in [('REFERENCE', references), ('NATIVE', nodes)]:
                if minimal and group == 'NATIVE':
                    continue
                suffix = '-tests.xml' if group == 'NATIVE' else '-mcp-tests.xml'
                name = 'mcp-minimal.xml' if minimal else mode + suffix
                raw = files['certification/m28-ci/' + label + '-' + name]
                require(not re.search(rb'<!DOCTYPE|<!ENTITY|\x00', raw, re.I), 'M28 XML')
                suite, = ET.fromstring(raw).iter('testsuite')
                cases = list(suite.iter('testcase'))
                require(suite.get('failures') == suite.get('errors') == '0' and int(suite.get('tests')) == len(cases)
                        and not list(suite.iter('failure')) and not list(suite.iter('error')), 'M28 CI suite')
                found = set()
                for case in cases:
                    node = case.get('classname').replace('.', '/') + '.py::' + case.get('name')
                    if node not in selected:
                        continue
                    require(node not in found and case.find('skipped') is None, 'M28 skipped or duplicate test')
                    found.add(node)
                    rows.append(dict(node=node, test_sha256=selected[node], run=str(quality['id']), commit=BASE,
                                     python=version, group=group, mode=mode, xml_sha256=sha(raw), archive_sha256=info['digest'].split(':')[1],
                                     result='CLEAN_ONLY', credit='0'))
                require(found == selected.keys(), 'M28 missing baseline')
    return sorted(rows, key=lambda row: (row['node'], row['python'], row['mode']))



def _review_m28(files):
    def table(name):
        return _unique(list(csv.DictReader(io.StringIO(files['certification/' + name + '.csv'].decode()))))

    previous = table('m27-ledger')
    owners = table('m28-independent')
    native = table('m28-profiles')
    witnesses = table('m24-witnesses')
    require(set(owners) == {k for k, r in previous.items() if r['review'] == 'CONFIRMED_EFFECT'
                            and r['hits'] == '1' and r['forced_scope'] == 'NODE_AND_FAMILY'
                            and r['reached'] == 'RECORDED'} and len(owners) == 26, 'M28 owner selection')
    require(set(native) == {k for k, r in table('m27-independent').items()
                            if r['assessment'] == 'CONFIRMED_EFFECT' and r['dispatch'] == 'ONE_DISPATCH'}
            and len(native) == 37 and not owners.keys() & native.keys(), 'M28 native selection')
    records = {n: {x['phase']: x for x in _provenance_m28(files, n)} for n in ('09', '13')}
    sources = json.loads(files['certification/m5-sources.json'])
    profiles = json.loads(files['certification/m7-profiles.json'])
    catalogue = _unique(json.loads(files['catalogue/catalogue.json'])['rows'])
    ledger, nodes, references = [], {}, {}
    for key, row in sorted((native | owners).items()):
        old, proof = previous[key], witnesses[key]
        batch = '09' if key in native else '13'
        require(old['batch'] == batch and row['credit'] == '0' and row['verdict'] == 'UNRESOLVED'
                and row['execution_authorized'] == 'NO' and row['test_sha256'] == proof['executed_test_sha256']
                and all(row[k] == source[k] for source in (old, proof)
                        for k in row.keys() & source.keys() - {'dispatch'}), 'M28 identity')
        node = row['node']
        path = node.split('::')[0]
        test = sources[batch + '/' + path]
        line = int(row['test_line'])
        require(test['sha256'] == row['test_sha256'] and line > 0
                and test['source'].splitlines()[line - 1].strip() == row['test_statement']
                and all(fragment.strip() and fragment.strip() in catalogue[key]['diff']
                        for field in ('original', 'changed') for fragment in row[field].splitlines()), 'M28 text')
        raw = base64.b64decode(records[batch][key]['xml_base64'], validate=True)
        trace = _cases_m18(raw, 1, 1)[node].find('failure').text
        frames = re.findall(r'File "([^"]+)", line (\d+), in ([^\n]+)', trace)
        require(sha(raw) == row['failure_xml'] and row['witness'] and row['witness'] in trace
                and any(f.endswith('/' + path) and n == str(line) for f, n, _ in frames), 'M28 witness')
        if key in native:
            require(all(profiles[k][path] == row['test_sha256'] for k in ('candidate_files', 'review_files'))
                    and row['dispatch'] == 'ONE_DISPATCH' and proof['dispatch'] == 'DISPATCH_ONLY'
                    and row['clean_xml'] == old['pilot_clean_xml'], 'M28 native profile')
            nodes[node] = row['test_sha256']
            observer = key == 'agentic_systems._tools.xǁ_Toolǁ__call____mutmut_17'
            effect = 'OBSERVER_EFFECT' if observer else 'CONTRACT_EFFECT'
            scope = row['scope']
        else:
            terminal = frames[-1][0].split('/')[-1]
            require(row['terminal_file'] == terminal and row['terminal_line'] == frames[-1][1]
                    and row['reference_ci_count'] == '11' and row['reference_node'] != node, 'M28 owner frame')
            references[row['reference_node']] = row['reference_sha256']
            effect = {'contextlib.py': 'DOUBLE_SIGNATURE', 'test_owner_async.py': 'DOUBLE_ASSERTION',
                      '_mcp.py': 'REAL_EXCEPTION', 'trampoline.py': 'REAL_EXCEPTION'}[terminal]
            scope = 'TRANSPORT_FIXTURE'
        require(row['assessment'] == effect, 'M28 classification')
        ledger.append(dict(id=key, run=row['run'], diff_sha256=row['diff_sha256'], node=node,
                           test_sha256=row['test_sha256'], failure_xml=row['failure_xml'], witness=row['witness'],
                           scope=scope, assessment=effect, forced_scope=old['forced_scope'],
                           limit=row['limit'], next_review={'OBSERVER_EFFECT': 'TRACE_OBSERVER',
                           'CONTRACT_EFFECT': 'CHECK_PROFILE_ADMISSION', 'REAL_EXCEPTION': 'CHECK_EXCEPTION_CONTRACT',
                           'DOUBLE_SIGNATURE': 'CHECK_REAL_CALL', 'DOUBLE_ASSERTION': 'MAP_PUBLIC_OBSERVABLE'}[effect],
                           credit='0', verdict='UNRESOLVED', execution_authorized='NO'))
    require(Counter(r['assessment'] for r in ledger) == dict(CONTRACT_EFFECT=36, OBSERVER_EFFECT=1,
            REAL_EXCEPTION=11, DOUBLE_ASSERTION=12, DOUBLE_SIGNATURE=3), 'M28 effect totals')
    return ledger, _baseline_m28(files, nodes, references)


def _validated_m28(directory, files, report):
    for path, digest in M28_DIGESTS.items():
        with (directory / path).open('rb') as stream:
            data = stream.read(4_000_001)
        require(len(data) <= 4_000_000 and sha(data) == digest, 'M28 evidence changed: ' + path)
        files[path] = data
    ledger, baseline = _review_m28(files)
    for name, expected in [('m28-ledger.csv', ledger), ('m28-baseline.csv', baseline)]:
        supplied = list(csv.DictReader(io.StringIO(files['certification/' + name].decode())))
        require(supplied == expected, 'M28 table drift: ' + name)
    return dict(report, m28_review=dict(Counter(r['assessment'] for r in ledger)),
                m28_baselines=dict(Counter(r['group'] for r in baseline)), m28_credits=0, release_ready=False)


M29_DIGESTS = {
    'certification/m29-provenance.json': 'c44ecac28f64e3d35990ef3e04f8802c38a2d9bf4ddbd868b3e26698c999e32c',
    'certification/m29-independent.csv': '02a5d0d02bee2772e35fa3208c851e77c7a586b3c8a5152dcf35ff2521937fce',
    'certification/m29-profiles.csv': '508b4d8dce832b5dcb095d60d4abe73b30021ab3f24251008669591f4bec773e',
    'certification/m29-ledger.csv': 'cee52c63080f446ee3424ec102e5238b81338358148b79469f55bbb62a87bd2f',
    'certification/m29-references.csv': '46855cae2e500fcc674f9b6f43e2ae6685bed00be7ae0e4c9b41db4ebee4b5bd',
}


def _profile_m29(files):
    data = json.loads(files['certification/m29-provenance.json'])
    config = json.loads(files['gh-preflight-09/receipt.json'])['bindings']
    manifest = {**config['source107'], **config['test_files']}
    commits = [BASE, json.loads(files['certification/m7-profiles.json'])['review']]
    commits += [json.loads(files['gh-' + kind + '-09/run.json'])['head_sha'] for kind in ('preflight', 'pilot')]
    require(commits == data['revisions'] and len(config['source107']) == 107 and len(manifest) == 112
            and manifest.keys() == data['blobs'].keys(), 'M29 manifest')
    for path, digest in manifest.items():
        raw = (ROOT / path).read_bytes()
        if sha(raw) != digest:
            raw = raw.replace(b'\r\n', b'\n')
        blob = b'blob ' + str(len(raw)).encode() + b'\0' + raw
        require(sha(raw) == digest and hashlib.sha1(blob, usedforsecurity=False).hexdigest() == data['blobs'][path],
                'M29 Git content')
    lock = json.loads(files['certification/m13-lock.json'])['lock']
    require(sha(lock.encode()) == config['lock_sha256'], 'M29 lock')
    for path, dep in data['dependencies'].items():
        name = path.split('/')[0]
        require(name + '==' + dep['version'] in lock.split()
                and base64.urlsafe_b64encode(bytes.fromhex(dep['sha256'])).decode().rstrip('=') == dep['record'],
                'M29 dependency')
    return data


def _public_m29(files, public):
    checks = _cases_m18(files['certification/m19-controls.xml'], 7, 1)
    prefix = 'tests/mcp240/test_internal_contracts_240.py::'
    for name in ('test_thread_failure_before_ready', 'test_entry_wait_and_failure', 'test_submit_and_close_limits'):
        require(len(checks[prefix + name]) == 0, 'M29 historical control')
    require(checks[prefix + 'test_explicit_call_contract'].find('failure') is not None, 'M29 unrelated failure')
    first = 'tests/mcp240/test_client_session_lifecycle_contracts.py::'
    nodes = {first + 'test_public_streamable_context_closes_only_owned_session_once',
             first + 'test_public_failed_initialization_closes_and_never_grants_or_reopens[bad-initialize]',
             first + 'test_public_failed_initialization_closes_and_never_grants_or_reopens[wrong-profile]',
             'tests/mcp240/test_metadata_authorization_contracts.py::'
             'test_inspect_reports_profile_and_copy_without_grant_or_extra_rpc[streamable-http]'}
    require(len(public) == 2 and public <= nodes, 'M29 public references')
    reports = []
    for path, raw in sorted(files.items()):
        if not path.startswith('certification/m28-ci/') or not path.endswith(('-mcp-tests.xml', '-mcp-minimal.xml')):
            continue
        found = set()
        for case in ET.fromstring(raw).iter('testcase'):
            node = case.get('classname').replace('.', '/') + '.py::' + case.get('name')
            if node in nodes:
                require(node not in found and len(case) == 0, 'M29 invalid public result')
                found.add(node)
                reports.append(dict(node=node, report=path, xml_sha256=sha(raw), role='CLEAN_REFERENCE', credit='0'))
        require(found == nodes, 'M29 missing reference')
    require(len(reports) == 44, 'M29 public matrix')
    return reports


def _signature_m29(row, tree, deps):
    ordinal = int(row['id'].rsplit('_', 1)[1])
    if ordinal not in (12, 13, 14, 19, 20, 48, 54, 55):
        return ''
    call = next(x for x in ast.walk(tree) if isinstance(x, ast.Call) and x.lineno == int(row['source_line'])
                and isinstance(x.func, ast.Name))
    name = call.func.id
    if name == 'streamable_http_client':
        required = deps['mcp/client/streamable_http.py']['required']
    else:
        ctor = name in ('_SessionTransport', '_GuardTransport')
        body = next(x.body for x in tree.body if isinstance(x, ast.ClassDef) and x.name == name) if ctor else tree.body
        fn, = [x for x in body if isinstance(x, ast.FunctionDef) and x.name == ('__init__' if ctor else name)]
        required = [x.arg for x in fn.args.args[int(ctor):len(fn.args.args) - len(fn.args.defaults)]]
    missing = set(required[len(call.args):]) - {k.arg for k in call.keywords}
    require(len(missing) == 1, 'M29 required argument')
    return name + '.' + missing.pop()


def _anchors_m29(text, numbers):
    lines = text.splitlines()
    indexes = [int(x) for x in numbers.split(',')]
    require(len(set(indexes)) == len(indexes) and min(indexes) > 0 and max(indexes) <= len(lines),
            'M29 line bounds')
    return sha('\n'.join(f'{n}:{lines[n - 1]}' for n in indexes).encode())


def _audit_m29(files):
    def rows(name):
        return list(csv.DictReader(io.StringIO(files['certification/' + name + '.csv'].decode())))

    owners, native = (_unique(rows('m29-' + k)) for k in ('independent', 'profiles'))
    old = {**_unique(rows('m28-independent')), **_unique(rows('m28-profiles'))}
    require(len(owners) == 26 and len(native) == 37 and owners.keys() | native.keys() == old.keys(), 'M29 selection')
    data = _profile_m29(files)
    public = _public_m29(files, {r['public_node'] for r in owners.values()})
    baseline = rows('m28-baseline')
    catalog = _unique(json.loads(files['catalogue/catalogue.json'])['rows'])
    modules = {catalog[k]['module'] for k in old}
    source = {k: (ROOT / k).read_bytes().decode('utf8') for k in modules}
    tests = json.loads(files['certification/m5-sources.json'])
    ledger = []
    for key, r in sorted((native | owners).items()):
        prev = old[key]
        require(all(prev[k] == r[k] for k in prev.keys() & r.keys() - {'assessment', 'reason', 'limit'})
                and r['credit'] == '0' and r['verdict'] == 'UNRESOLVED' and r['execution_authorized'] == 'NO'
                and all(r[k].strip() for k in ('reason', 'limit', 'next_review')), 'M29 identity')
        module = catalog[key]['module']
        src = source[module]
        n = int(r['source_line'])
        require(sha(src.encode()) == r['source_sha256'] and r['source_line'] in r['source_lines'].split(',')
                and src.splitlines()[n - 1].strip() == r['original'].splitlines()[0].strip(), 'M29 origin')
        anchors = _anchors_m29(src, r['source_lines'])
        missing = ''
        if key in native:
            node = r['node']
            text = tests['09/' + node.split('::')[0]]['source']
            start, end = int(r['test_line']), int(r['test_end_line'])
            assertion, = [x for x in ast.walk(ast.parse(text)) if isinstance(x, ast.Assert) and x.lineno == start]
            require(assertion.end_lineno == end and ast.get_source_segment(text, assertion) == r['contract']
                    and set(range(start, end + 1)) <= set(map(int, r['test_lines'].split(','))), 'M29 assertion')
            evidence = _anchors_m29(text, r['test_lines'])
            ci = [x for x in baseline if x['node'] == node and x['group'] == 'NATIVE']
            require(len(ci) == int(r['ci_count']) == 10 and all(x['run'] == r['ci_run'] for x in ci)
                    and ','.join(x['xml_sha256'] for x in ci) == r['ci_xml']
                    and [r[k] for k in ('candidate', 'review', 'pre_commit', 'commit')] == data['revisions'],
                    'M29 native matrix')
            effect = 'PROFILE_COMPATIBLE' if prev['assessment'] == 'CONTRACT_EFFECT' else 'STATIC_OBSERVER_PATH'
        else:
            node = r['public_node']
            text = (ROOT / node.split('::')[0]).read_text(encoding='utf8')
            require(sha(text.encode()) == r['public_test_sha256'] and r['source_sha256'] in text
                    and '== SOURCE_SHA' in text.splitlines()[int(r['guard_line']) - 1]
                    and r['scope'] == 'STATIC_INFERENCE' and r['policy'] == 'NOT_ADMITTED'
                    and r['m28_assessment'] == prev['assessment'] and r['ci_count'] == '11', 'M29 public guard')
            evidence = _anchors_m29(text, r['public_lines'])
            if r['context_file']:
                dep = data['dependencies'][r['context_file']]
                require(dep['sha256'] == r['context_sha256'] and str(dep['line']) == r['context_line'],
                        'M29 external context')
            lines = src.splitlines()
            lines[n - 1] = ' ' * (len(lines[n - 1]) - len(lines[n - 1].lstrip())) + r['changed']
            tree = ast.parse('\n'.join(lines))
            fn, = [x for x in ast.walk(tree) if isinstance(x, ast.AsyncFunctionDef) and x.name == '_owner']
            require(sha(ast.dump(fn).encode()) == r['mutant_ast'], 'M29 owner AST')
            missing = _signature_m29(r, tree, data['dependencies'])
            ordinal = int(key.rsplit('_', 1)[1])
            effect = next((name for name, ids in [('SUBMIT_OR_CLOSE', (1, 2)), ('ENTER_CHAIN', (4, 8, 10, 15, 18)),
                           ('SID_REJECTED', (5, 6, 7)), ('CLEANUP_FAILED', (11,)), ('INSPECT_ERROR', (21,))]
                           if ordinal in ids), 'PRE_READY_ERROR')
            if effect in ('PRE_READY_ERROR', 'ENTER_CHAIN', 'SID_REJECTED'):
                require(n < 682 and {'622', '625', '650', '653', '682'} <= set(r['source_lines'].split(',')),
                        'M29 ready boundary')
        require(effect == r['assessment'], 'M29 scope')
        ledger.append(dict(id=key, diff_sha256=r['diff_sha256'], failure_xml=r['failure_xml'], observed=r['node'],
                           reference=node, assessment=effect, missing_argument=missing, source_anchor=anchors,
                           test_anchor=evidence, next_review=r['next_review'], credit='0', verdict='UNRESOLVED',
                           execution_authorized='NO'))
    return ledger, public


def _validated_m29(directory, files, report):
    for path, digest in M29_DIGESTS.items():
        with (directory / path).open('rb') as stream:
            data = stream.read(4_000_001)
        require(len(data) <= 4_000_000 and sha(data) == digest, 'M29 evidence changed: ' + path)
        files[path] = data
    ledger, baseline = _audit_m29(files)
    for name, expected in [('m29-ledger.csv', ledger), ('m29-references.csv', baseline)]:
        supplied = list(csv.DictReader(io.StringIO(files['certification/' + name].decode())))
        require(supplied == expected, 'M29 table drift: ' + name)
    return dict(report, m29_review=dict(Counter(r['assessment'] for r in ledger)),
                m29_references=len(baseline), m29_credits=0, release_ready=False)


def _validated_m21(directory, files, report):
    for path, digest in M21_DIGESTS.items():
        with (directory / path).open('rb') as stream:
            data = stream.read(6_000_001)
        require(len(data) <= 6_000_000, 'Oversize M21 evidence')
        if path.endswith('.xml'):
            data = re.sub(rb'hostname="[^"]*"', b'hostname="local"', data)
        require(sha(data) == digest, 'M21 evidence changed: ' + path)
        files[path] = data
    for batch, item in json.loads(files['certification/m21-stage.json'])['batches'].items():
        for name, digest in item['hashes'].items():
            require(sha(files['stage21/' + batch + '/' + name]) == digest, 'M21 overlay drift')
    rows = _resolve_m21(files)
    supplied = list(csv.DictReader(io.StringIO(files['certification/m21-references.csv'].decode())))
    require(supplied == rows and len(rows) == 1851, 'M21 reference drift')
    preflight = {kind: _preflight_m21(files, kind) for kind in ('owner', 'json')}
    return dict(report, m21_references=1851, m21_preflight=preflight, m21_authorized=0, release_ready=False)


def verify_delivery(directory, commit, policy):
    require(policy.get('release') == '2.4.0', 'Wrong release candidate')
    if directory is None or not (directory / 'admission-240.json').is_file():
        require(commit == BASE, 'Wrong release candidate')
        report = verify_adjudication(directory)
        require(not report['changed_tests'], 'Historical evidence differs from the release test profile')
        raise ValueError(f"Independent 2.4.0 mutation verification is pending: {report['unresolved']} unresolved")
    from certify_mutations_240 import verify_certificate

    return verify_certificate(directory, commit, policy)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--pilot', type=int, default=13, choices=tuple(PINS))
    mode.add_argument('--review', action='store_true', help='Review all nine diagnostic pilots')
    mode.add_argument('--adjudicate', action='store_true', help='Recompute individual technical decisions')
    args = parser.parse_args()
    if args.adjudicate:
        result = verify_adjudication(args.evidence)
    elif args.review:
        result = verify_review(args.evidence)
    else:
        result = verify_records(read_evidence(args.evidence, pilot=args.pilot), pilot=args.pilot)
    print(json.dumps(result, indent=2, ensure_ascii=True))
    raise SystemExit(2)
