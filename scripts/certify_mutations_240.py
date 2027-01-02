"""Independent per-variant admission for 2.4. No mutation execution or publishing."""
import argparse
import ast
import base64
from collections import Counter
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import review_bundle_240 as bundle  # noqa: E402
from verify_mutations_240 import require, sha, _members, _cases_m18  # noqa: E402
from verify_mutations_240 import JSON_MODES, MODULE, TEST, check_json_observation  # noqa: E402

RULE = '2.4-associated-failure-v5'
PIN = '9103f0bd5fbfd927f7c01432f8598fff7b7c8c958be12bac87c13b2a611d0054'


def table(files, name):
    rows = list(csv.DictReader(io.StringIO(files['certification/' + name + '.csv'].decode())))
    result = {r['id']: r for r in rows}
    require(len(result) == len(rows), 'Duplicate identity in ' + name)
    return result


def pilots(files, batches):
    source = json.loads(files['gh-preflight-09/receipt.json'])['bindings']['source107']
    require(len(source) == 107 and all(sha((ROOT / k).read_bytes()) == v for k, v in source.items()),
            'Product bytes differ from the isolated candidate')
    result = {}
    for batch in sorted(batches):
        prefix = 'gh-pilot-' + batch + '/'
        archive = _members(files[prefix + 'evidence.zip'])
        receipt = archive['receipt.json']
        pre = (_members(files['gh-preflight-22-' + batch[3:] + '/evidence.zip'])['receipt.json']
               if batch.startswith('23-') else json.loads(files['gh-preflight-' + batch + '/receipt.json']))
        run = json.loads(files[prefix + 'run.json'])
        require(receipt['commit'] == run['head_sha'] and run['run_attempt'] == 1
                and pre['bindings']['source107'] == receipt['bindings']['source107'] == source
                and '@sha256:' in receipt['bindings']['OCI']
                and all(pre['bindings'][k] == receipt['bindings'][k] for k in ('OCI', 'lock_sha256', 'test_files')),
                'Isolation or source mismatch ' + batch)
        attempts = {a['id']: a for a in receipt['attempts']}
        records, controls = {}, {}
        for entry in archive['junit-records.json']:
            name = entry['phase']
            raw = base64.b64decode(entry['xml_base64'], validate=True)
            if name in ('clean', 'forced'):
                require(entry['raw_exit'] == int(name == 'forced') and not entry.get('observer_invalid')
                        and (name == 'clean' or entry['forced_origin']), 'Invalid control')
                controls[sha(raw)] = (name, raw)
            else:
                require(name not in records, 'Repeated variant in pilot')
                records[name] = (entry, raw)
        require(attempts.keys() == records.keys() and len(attempts) == len(receipt['attempts']),
                'Incomplete pilot ' + batch)
        controls['test_files'] = receipt['bindings']['test_files']
        result[batch] = (str(run['id']), attempts, records, controls)
    return result


def verify_failure(row, witness, pilot):
    identity, node = row['id'], row['node']
    run, attempts, records, controls = pilot
    attempt = attempts[identity]
    record, raw = records[identity]
    require(run == row['run'] == witness['run'] and all(row[k] == witness[k] for k in
            ('id', 'node', 'diff_sha256', 'mutant_ast', 'failure_xml'))
            and attempt['XML_sha256'] == sha(raw) == row['failure_xml']
            and attempt['marker'] == record['marker'] == identity and attempt['failures'] == 1
            and attempt['raw_exit'] == record['raw_exit'] == 1 and record['forced_origin'] == []
            and not record.get('observer_invalid') and not attempt.get('observer_invalid'), 'Invalid failure')
    require(len(record['dispatch_origin']) == 1 and record['dispatch_origin'] == attempt['dispatch_origin'],
            'Ambiguous dispatcher')
    origin = record['dispatch_origin'][0]
    if identity in ADAPTERS or identity == OWNER + '295':
        require(controls['test_files'][node.split('::')[0]] == row['input_test_sha256']
                and origin['source'] == '/opt/project/mutants/' + MODULE
                and (row['batch'] == '05' or origin.get('reached') is True), 'Invalid pilot binding')
    require(origin['marker'] == identity and origin['target'] == identity.rsplit('.', 1)[1]
            and origin['node'] == node and origin['sha256'] == witness['generated_sha256']
            and origin.get('hits', 1) > 0 and origin.get('reached', True) is True, 'Wrong dispatch')
    clean, baseline = controls[witness['clean_xml']]
    forced, _ = controls[witness['forced_xml']]
    require(clean == 'clean' and forced == 'forced' and witness['clean_xml'] != witness['forced_xml'],
            'Wrong control')
    cases = [x for x in ET.fromstring(baseline).iter('testcase')
             if x.get('classname').replace('.', '/') + '.py::' + x.get('name') == node]
    require(len(cases) == 1 and len(cases[0]) == 0, 'No clean counterpart')
    failed = _cases_m18(raw, 1, 1)
    require(list(failed) == [node], 'Wrong failed node')
    failure = failed[node].find('failure')
    path, name = node.split('::', 1)
    require(failure is not None and path in failure.text and name.split('[')[0] in failure.text,
            'Missing failure attribution')
    return failure.text


OWNER = 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_'
CANONICAL = {f'agentic_systems._mcp.x__json_bytes__mutmut_{n}' for n in (50, 55, 57, 59)}
ADAPTERS = {**dict.fromkeys(JSON_MODES, '05'), **dict.fromkeys(CANONICAL, '23-json'),
            OWNER + '89': '23-owner'}
OWNER_TRIGGER = b"""    from mutmut.mutation.trampoline import get_mutant_under_test
    if get_mutant_under_test() == 'fail':
        from concurrent.futures import Future
        probe, ready = object.__new__(bridge._Client), Future()
        import asyncio

        async def trigger():
            await bridge._Client._owner(probe, ready)

        asyncio.run(trigger())
        pytest.fail("missing forced trampoline")
"""


def replace_once(text, old, new):
    require(text.count(old) == 1, 'Ambiguous adapter origin')
    return text.replace(old, new)


def verify_adapter(files, sources, row, ref, pilot):
    """Reconstruct the allowed transformation, then check its specific failing assertion."""
    i, batch = row['id'], row['batch']
    path, node = row['node'].split('::')
    require(ADAPTERS.get(i) == batch, 'Unreviewed adapter')
    raw = pilot[2][i][1]
    failure = ET.fromstring(raw).find('.//failure')
    trace = failure.text
    require(trace.count('Traceback (most recent call last):') == 1 and
            trace.count('AssertionError:') == 1, 'Unexpected adapter exception')
    original = (ROOT / path).read_bytes().replace(b'\r\n', b'\n')
    generated = ref['generated_sha256']
    require(sha(original) == ref['reference_test_sha256'], 'Changed adapter reference')
    if batch == '05':
        require(path == TEST and node == 'test_business_model_uses_json_serialization_before_selected_call'
                and ref['profile'] == 'LINE_ENDINGS' and sources['05/' + path]['source'].encode() == original
                and sha(original) == row['input_test_sha256'] == ref['executed_test_sha256'],
                'Invalid mode contract')
        actual = replace_once(original, sha((ROOT / MODULE).read_bytes()).encode(), generated.encode())
        check_json_observation(i, failure)
    else:
        actual = files['stage22/' + batch[3:] + '_only/' + path]
        require(ref['profile'] == 'ISOLATED_ADAPTER' and sha(actual) == row['input_test_sha256']
                == ref['executed_test_sha256'] and pilot[2][i][0]['dispatch_origin'][0].get('reached') is True,
                'Invalid isolated adapter')
        if batch == '23-owner':
            anchor = b'def test_owner_finishes_both_before_return(endpoint, monkeypatch):\n'
            message = 'AssertionError: owner returned with second admitted waiter unresolved'
            require(path == 'tests/mcp240/test_owner_completion_240.py'
                    and node == 'test_owner_finishes_both_before_return'
                    and actual == replace_once(original, anchor, anchor + OWNER_TRIGGER)
                    and trace.endswith(message) and failure.get('message') == message
                    and 'in check_snapshot\n' in trace and 'missing forced trampoline' not in trace,
                    'Invalid second waiter witness')
        else:
            anchor = b'    assert hashlib.sha256(Path(bridge.__file__).read_bytes()).hexdigest() == SOURCE_SHA'
            guard = (f'    assert hashlib.sha256(Path("/opt/project/{MODULE}").read_bytes()).hexdigest() == SOURCE_SHA\n'
                     f'    assert Path(bridge.__file__) == Path("/opt/project/mutants/{MODULE}")\n'
                     f"    assert hashlib.sha256(Path(bridge.__file__).read_bytes()).hexdigest() == '{generated}'")
            diff = r"At index 14 diff: b'\\' != b'\xe5'" if i.endswith('_57') else "At index 2 diff: b'z' != b'a'"
            require(path == 'tests/mcp240/test_json_pure_contracts.py'
                    and node == 'test_canonical_bytes_sort_keys_without_ascii_escape_or_unicode_normalization'
                    and actual == replace_once(original, anchor, guard.encode())
                    and 'assert bridge._json_bytes(value) == expected\nAssertionError:' in trace
                    and diff in trace and diff in failure.get('message', ''), 'Invalid canonical byte witness')
    require(sha(actual) == row['runtime_test_sha256'], 'Adapter runtime drift')


def receipt_exception(row, ref, trace):
    """Only the invalid-input handler with a removed next() default matches this chain."""
    frame = f'File "/opt/project/mutants/{MODULE}", line 117000, in {OWNER.split(".")[-1]}295'
    statement = 'receipt = next((dict(r) for r in guard.records[before:] if r["method"] in {"tools/call", "resources/read"}), )'
    chain = (f'{frame}\n    {statement}\nStopIteration\n\n'
             'The above exception was the direct cause of the following exception:')
    before, _, after = trace.partition(chain)
    return (row['id'] == OWNER + '295' and row['batch'] == '13'
            and row['node'] == 'tests/current/native221/test_owner_async.py::test_owner[invalid_input]'
            and ref['profile'] == 'ARCHIVED' and ref['dispatch'] == 'REACHED_FLAG'
            and 'in x__validate__mutmut_orig' in before and '_ProtocolError: MCP schema validation failed' in before
            and 'During handling of the above exception' in before and 'await client._owner(ready)' in after
            and trace.count('Traceback (most recent call last):') == 3
            and after.endswith('RuntimeError: coroutine raised StopIteration'))


VALIDATE = 'agentic_systems._mcp.x__validate__mutmut_21'
INTERNAL = {OWNER + str(n) for n in (66, 67, 68, 69, 70, 71, 326, 328)}


def review_selection(files, batch, catalogue):
    """Bind the count-only reservation to its actual preflight, without inventing named rights."""
    prefix = 'gh-pilot-' + batch + '/'
    claim_bytes = files[prefix + 'claim.zip']
    claim = _members(claim_bytes)['mcp-focal-claim.json']
    pre_bytes = files['gh-preflight-' + batch + '/receipt.json']
    pre = json.loads(pre_bytes)
    evidence = files[prefix + 'evidence.zip']
    data = _members(evidence)
    result = data['receipt.json']
    run = json.loads(files[prefix + 'run.json'])
    selection = pre['selected4']
    ids = [x['current_id'] for x in selection]
    require(claim['approved_preflight_sha256'] == sha(pre_bytes)
            and claim['commit'] == result['commit'] == run['head_sha']
            and claim['run_id'] == str(run['id']) and claim['attempt'] == '1'
            and pre['created_epoch'] <= result['created_epoch'] < min(pre['expires_epoch'], claim['expires_epoch'])
            and pre['status'] == 'PREFLIGHT_COMPLETE_NOT_PILOT_APPROVAL'
            and selection == result['selected4'] and len(ids) == len(set(ids)) == claim['reserved_attempts']
            and ids == [r['id'] for r in result['attempts']]
            and all(x['diff_sha256'] == catalogue[x['current_id']]['diff_sha256'] for x in selection),
            'Broken preflight selection')
    if batch == '04':
        require(ids == [VALIDATE, *JSON_MODES] and 'reserved_ids' not in claim
                and pre['fixture_preview_delta'] == result['fixture_preview_delta'], 'Unbound validation cohort')
    else:
        require(ids == claim['reserved_ids'] == result['pilot_ids'] == pre['pilot_ids']
                and INTERNAL <= set(ids), 'Wrong owner reservation')
    forced, = [x for x in data['junit-records.json'] if x['phase'] == 'forced']
    origin, = forced['forced_origin']
    return result, origin, (sha(claim_bytes), sha(pre_bytes), sha(evidence))


def review_contract(identity, trace, test, item):
    """Internal assertions establish only the exact helper contract tested."""
    statement = test.splitlines()[int(item['test_line']) - 1].strip()
    require(statement.startswith('assert ') and statement + '\nAssertionError:' in trace
            and trace.count('Traceback (most recent call last):') == 1
            and item['witness'] in trace, 'Unrelated archived failure')
    if identity == VALIDATE:
        require("local.setattr(urllib.request, 'urlopen', reject_fetch)" in test
                and "bridge._validate({'$ref': uri}, {})" in test and 'attempted.append(True)' in test
                and trace.endswith("AssertionError: Validation attempted to fetch an external schema\nassert not [True]"),
                'Missing intercepted resolution')
        return
    require(identity in INTERNAL, 'Not a reviewed internal contract')
    number = int(identity.rsplit('_', 1)[1])
    if number in (66, 67, 68, 69):
        message = 'MCP protocol or capability mismatch'
        observed = {66: 'None', 67: 'XX' + message + 'XX', 68: message.lower(), 69: message.upper()}[number]
        expected = f"assert str(caught.value) == '{message}'"
        scenario, witness = 'bad_protocol', '  + ' + observed
    elif number in (70, 71):
        expected = 'assert ready.done() and ready.result(timeout=0) is True'
        scenario = 'call'
        witness = 'AssertionError: assert (True and ' + ('None' if number == 70 else 'False') + ' is True)'
    else:
        expected = 'assert guard.list_allowed is False and guard.resource_list_allowed is False'
        scenario = 'tools' if number == 326 else 'resources'
        witness = 'AssertionError: assert (' + ('' if number == 326 else 'False is False and ') + 'None is False)'
    require(statement == expected and witness in trace.splitlines()
            and item['node'] == f'tests/current/native221/test_owner_async.py::test_owner[{scenario}]',
            'Wrong internal observation')


def reviewed_failures(files, catalogue, statuses, history, sources):
    items = table(files, 'm24-independent')
    selections = {b: review_selection(files, b, catalogue) for b in ('04', '13')}
    for identity in sorted(INTERNAL | {VALIDATE}):
        item, status = items[identity], statuses[identity]
        batch = '04' if identity == VALIDATE else '13'
        result, forced, digests = selections[batch]
        require(item['pilot'] == batch and item['commit'] == result['commit']
                and digests == (item['claim_zip_sha256'], item['preflight_sha256'], item['evidence_zip_sha256'])
                and status['current_result'] == 'REVIEW_FAILURE' and status['historical_run'] == item['run']
                and status['historical_xml'] == item['xml_sha256']
                and all(status[k] == item[k] for k in ('id', 'node', 'test_sha256', 'diff_sha256', 'mutant_ast')),
                'Conflicting archived observation')
        path = item['node'].split('::')[0]
        source = sources[batch + '/' + path]
        test = source['source']
        require(source['revision'] == item['commit'] and identity in source['ids']
                and sha(test.encode()) == source['sha256'] == item['test_sha256']
                == result['bindings']['test_files'][path], 'Wrong archived test')
        pilot = history[batch]
        row = dict(item, failure_xml=item['xml_sha256'], batch=batch)
        trace = verify_failure(row, row, pilot)
        origin, = pilot[2][identity][0]['dispatch_origin']
        control = _cases_m18(pilot[3][item['forced_xml']][1], 1, 1)
        require(list(control) == [item['forced_node']] and forced['node'] == item['forced_node']
                and forced['original'] == origin['original'] == identity.rsplit('_', 1)[0].split('.')[-1] + '_orig'
                and forced['sha256'] == origin['sha256'] and forced['source'] == origin['source']
                == '/opt/project/mutants/' + MODULE and 'FailException: Verifying setup.' in
                control[item['forced_node']].find('failure').text, 'Unrelated forced control')
        runtime = item['test_sha256']
        if identity == VALIDATE:
            runtime = sha(replace_once(test.encode(), sha((ROOT / MODULE).read_bytes()).encode(),
                                       item['generated_sha256'].encode()))
            require(path == TEST and item['node'] == item['forced_node']
                    and result['fixture_preview_delta'] == [dict(file=TEST, before=item['test_sha256'],
                                                                 after=runtime, change='source SHA literal ONLY')],
                    'Wrong validation source adapter')
        else:
            require(origin.get('hits') == 1 and origin.get('reached') is True, 'Missing internal dispatch')
        review_contract(identity, trace, test, item)
        yield identity, dict(row, runtime_test_sha256=runtime)


def admit(files):
    catalogue = table(files, 'm11-index')
    statuses = table(files, 'm23-register')
    failures = table(files, 'm27-register')
    witnesses = table(files, 'm24-witnesses')
    contracts = table(files, 'm27-profiles')
    sources = json.loads(files['certification/m5-sources.json'])
    require(len(catalogue) == 3101 and catalogue.keys() == statuses.keys()
            and failures.keys() == witnesses.keys() == {i for i, x in statuses.items()
                                                       if x['current_result'] == 'TEST_FAILURE'}
            and len({r['failure_xml'] for r in failures.values()}) == len(failures), 'Incomplete partition')
    history = pilots(files, {r['batch'] for r in failures.values()} | {'04'})
    decisions = {}
    for identity, row in failures.items():
        ref = witnesses[identity]
        trace = verify_failure(row, ref, history[row['batch']])
        path, name = row['node'].split('::', 1)
        if identity in ADAPTERS or row['batch'] in ADAPTERS.values():
            verify_adapter(files, sources, row, ref, history[row['batch']])
            decisions[identity] = 'KILLED'
            continue
        source = sources[row['batch'] + '/' + path]
        require(sha(source['source'].encode()) == row['runtime_test_sha256'] == row['input_test_sha256']
                == ref['executed_test_sha256'], 'Unverified runtime source')
        definitions = [f for f in ast.walk(ast.parse(source['source']))
                       if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) and f.name == name.split('[')[0]]
        require(len(definitions) == 1, 'Missing test definition')
        if ref['profile'] == 'ARCHIVED':
            peer = contracts[identity]
            require(all(peer[k] == row[k] for k in ('id', 'node', 'failure_xml', 'mutant_ast', 'diff_sha256'))
                    and peer['executed_test_sha256'] == row['runtime_test_sha256'] and peer['reason'].strip()
                    and peer['assessment'] in ('ARCHIVE_REACHED', 'ARCHIVE_DISPATCH'), 'Unverified archive')
        else:
            require(ref['profile'] == 'LINE_ENDINGS' and
                    sha((ROOT / path).read_bytes().replace(b'\r\n', b'\n')) == row['runtime_test_sha256'],
                    'Changed native contract')
        if identity == OWNER + '295' or 'coroutine raised StopIteration' in trace:
            decisions[identity] = 'KILLED' if receipt_exception(row, ref, trace) else 'REVIEW_FIXTURE'
        else:
            decisions[identity] = 'KILLED'
    for identity, row in reviewed_failures(files, catalogue, statuses, history, sources):
        require(identity not in failures, 'Duplicate archived observation')
        failures[identity] = row
        decisions[identity] = 'KILLED'
    require(len({r['failure_xml'] for r in failures.values()}) == len(failures), 'Reused failure XML')
    return catalogue, statuses, failures, decisions


def unchanged_case(files, path, node, digest, text):
    """Keep unchanged cases as preflight targets only, never inherit their results."""
    if path == 'tests/mcp240/test_rejection_reasons_240.py':
        original = text.replace(b"    if site == 899:\n        operation.__annotations__['return'] = dict\n", b'')
        return sha(original) == digest and node.endswith(']') and not node.endswith('[899]')
    if path == 'tests/mcp240/test_trace_gaps_240.py':
        original = text.replace(b'    def invalid(payload: str)',
                                b'    @toolkit.tool(input_schema=Payload)\n    def invalid(payload: str)')
        original = original.replace(b'toolkit.tool(invalid, input_schema=Payload)', b'invalid._to_engine()')
    elif path == 'tests/mcp240/test_tool_binding_contracts.py':
        original = json.loads(files['certification/m18-ci-source.json'])[path].encode()
    else:
        return False
    name = node.split('::')[1].split('[')[0]

    def definition(data):
        matches = [ast.dump(x) for x in ast.parse(data).body if getattr(x, 'name', '') == name]
        return matches[0] if len(matches) == 1 else None

    return sha(original) == digest and definition(original) is not None and definition(original) == definition(text)


def plan(files):
    # Pre-3.13 ast.dump includes empty fields absent from the archived fingerprints.
    if sys.version_info < (3, 13):
        raise ValueError("Incompatible AST format for 2.4 receipts")
    catalogue, statuses, failures, decisions = admit(files)
    refs, cache = {}, {}
    for key, node, digest in [('m17-specific', 'proposed_node', 'test_sha256'),
                              ('m17-functions', 'proposed_node', 'test_sha256'),
                              ('m18-references', 'node', 'test_sha256'),
                              ('m19-references', 'node', 'test_sha256'),
                              ('m21-references', 'node', 'test_sha256'),
                              ('m22-independent', 'preferred_node', 'reference_sha256'),
                              ('m23-independent', 'preferred_node', 'reference_sha256')]:
        for i, item in table(files, key).items():
            if not item[node] or not item[digest]:
                continue
            path = item[node].split('::')[0]
            if not path.startswith('tests/') or '..' in path.split('/') or '\\' in path:
                continue
            p = ROOT / path
            if p.is_file():
                if path not in cache:
                    raw = p.read_bytes()
                    text = raw.replace(b'\r\n', b'\n')
                    if path == 'tests/mcp240/test_boundary_gaps.py':
                        from verify_mutations_240 import archived_boundary
                        raw = text = archived_boundary(text)
                    cache[path] = (sha(raw), sha(text), text)
                if path == 'tests/mcp240/test_boundary_gaps.py':
                    require('test_abandoned_waiter_is_skipped' not in item[node], 'Changed waiter reference')
                exact, lf, text = cache[path]
                if item[digest] in (exact, lf):
                    refs[i] = (item[node], item[digest], 'MATCH')
                elif unchanged_case(files, path, item[node], item[digest], text):
                    refs[i] = (item[node], lf, 'UPDATED_FIXTURE')
    server = 'tests/mcp240/test_trace_gaps_240.py::test_server_explicit_rejection'
    require(len(_cases_m18(files['certification/m21-controls.xml'], 8, 1)[server]) == 0,
            'Missing clean server rejection')
    for i, status in statuses.items():
        if status['route'] == 'MESSAGE':
            require(i in {'agentic_systems._mcp.xǁ_Serverǁrun__mutmut_15',
                          'agentic_systems._mcp.xǁ_Serverǁrun__mutmut_16'}, 'Unrecognized server mutation')
            refs[i] = (server, sha((ROOT / server.split('::')[0]).read_text(encoding='utf8').encode()),
                       'UPDATED_FIXTURE')
    rows = []
    for i, c in sorted(catalogue.items()):
        status = statuses[i]
        prior = failures.get(i, {})
        require(all(c[k] == status[k] and (not prior or c[k] == prior[k])
                    for k in ('diff_sha256', 'mutant_ast')), 'Catalogue identity conflict')
        node, digest, match = refs.get(i, ('', '', ''))
        outcome = status['current_result']
        if i in decisions:
            decision = decisions[i]
            node, digest, match = prior['node'], prior['runtime_test_sha256'], 'EXECUTED'
        elif outcome != 'NO_CANDIDATE_OBSERVATION':
            decision = 'REVIEW_SINGLE_TEST_PASS' if outcome == 'SINGLE_TEST_PASS' else 'REVIEW_FAILURE'
        elif status['route'] == 'DOMAIN':
            decision = 'REVIEW_EQUIVALENCE'
        else:
            decision = 'PREFLIGHT_CANDIDATE' if node else 'NEEDS_ASSOCIATION'
        rows.append(dict(id=i, module=c['module'], diff_sha256=c['diff_sha256'], mutant_ast=c['mutant_ast'],
                         decision=decision, node=node, test_sha256=digest, association=match, run=prior.get('run', ''),
                         failure_xml=prior.get('failure_xml', ''), evidence=status['evidence']))
    from equivalence_240 import verify

    equivalents = verify(files, rows)
    for row in rows:
        if row['id'] in equivalents:
            row.update(decision='EQUIVALENT', equivalence_rule=equivalents[row['id']])
    return rows


def compute(commit, *, profile=None):
    require(profile in (None, 'scope67', 'reviewed'), 'Unknown certification profile')
    require(commit == subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
            'Checkout mismatch')
    require(bundle.PIN.read_text().strip() == PIN, 'Unreviewed archive')
    _, files = bundle.replay(bundle.BUNDLE, PIN, include_files=True)
    from campaign_evidence_240 import apply as apply_campaign, MANIFEST, RESUME_MANIFEST

    rows = plan(files)
    from reinforced_240 import apply as apply_reinforced, MANIFEST as FOCAL_MANIFEST
    campaign = apply_campaign(rows, include_continuation=True)
    from reinforced_240 import apply_final19, FINAL_MANIFEST
    reinforced = apply_reinforced(rows)
    final19 = apply_final19(rows)
    scope = None
    if profile in ('scope67', 'reviewed'):
        from scope_240 import admit
        scope = admit(rows, files)
        if profile == 'reviewed':
            from final_scope_240 import admit as admit_final
            scope = admit_final(rows, files, scope)
    from owner_echo_240 import apply as apply_owner_echo
    owner_manifest = apply_owner_echo(rows)
    counts = Counter(r['decision'] for r in rows)
    unresolved = len(rows) - counts['KILLED'] - counts['EQUIVALENT'] - counts['PROFILE_EQUIVALENT']
    report = dict(release='2.4.0', commit=commit, rule=RULE, evidence=PIN, campaign=campaign,
                  campaign_manifest=MANIFEST, continuation_manifest=RESUME_MANIFEST,
                  reinforced=reinforced, reinforced_manifest=FOCAL_MANIFEST,
                  final19=final19, final19_manifest=FINAL_MANIFEST, owner_echo_manifest=owner_manifest,
                  counts=dict(sorted(counts.items())),
                  unresolved=unresolved, release_ready=unresolved == 0, ledger=rows)
    if scope is not None:
        report.update(rule='2.4-profile-reviewed-v1' if profile == 'reviewed' else '2.4-profile-scope67-v1', certification_scope=scope,
                      profile_complete=unresolved == 0, release_ready=False)
    return report


REVIEWED = '2.4-profile-reviewed-v1'
SCOPE_PIN = '9f1614a4fc06f2ab9d08bdf1512ab109eb76009fa26559dd51c6f99ac65204e8'


def accepts_reviewed(report):
    """Only call on a locally recomputed report, never on uploaded counts alone."""
    return (report.get('rule') == REVIEWED and report.get('release') == '2.4.0'
            and report.get('profile_complete') is True and report.get('unresolved') == 0
            and report.get('release_ready') is False
            and report.get('counts') == dict(KILLED=2988, EQUIVALENT=29, PROFILE_EQUIVALENT=84)
            and sha(json.dumps(report.get('certification_scope'), sort_keys=True).encode()) == SCOPE_PIN)


def produce(commit, output, *, profile=None):
    report = compute(commit, profile=profile)
    with output.open('x', encoding='utf8', newline='\n') as stream:
        json.dump(report, stream, sort_keys=True, ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in report.items() if k != 'ledger'}, sort_keys=True))


def verify_certificate(directory, commit, policy):
    path = directory / 'admission-240.json'
    require(not path.is_symlink() and set(directory.iterdir()) == {path}, 'Unexpected certificate contents')
    require(policy.get('release') == '2.4.0' and policy.get('publication_authorized') is True
            and policy.get('mode') == 'offline-verified-feature-release'
            and policy.get('artifact_scope') == 'sdk-only' and policy.get('new_live_inference') is False,
            'Candidate policy cannot seal a certificate')
    require(policy.get('mutation_profile') == REVIEWED, 'Unexpected mutation profile')
    trusted = compute(commit, profile='reviewed')
    require(accepts_reviewed(trusted), 'Open mutation ledger')
    require(path.read_bytes() == json.dumps(trusted, sort_keys=True, ensure_ascii=False, indent=1).encode(),
            'Certificate differs from checked evidence')
    return dict({k: v for k, v in trusted.items() if k != 'ledger'}, mutation_certified=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--commit', required=True)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--profile', choices=['scope67', 'reviewed'], help='Replay the pinned public behavior profile only')
    args = parser.parse_args()
    produce(args.commit, args.output, profile=args.profile)
