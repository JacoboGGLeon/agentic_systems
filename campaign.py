"""Single-use host coordinator. No test imports, network tokens or writable mounts."""
import base64
import tempfile
import time
from collections import Counter
import json
import os
from pathlib import Path
import secrets
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import approval
import prepare  # noqa: E402
from patch240 import reconstruct, sha, require  # noqa: E402


class InvalidResponse(RuntimeError):
    """The worker produced no attributable test outcome."""


def envelope(result):
    # The trial returns just the exception class when pytest cannot finish.
    # Never echo untrusted messages, tracebacks or arbitrary class names.
    if isinstance(result, dict) and set(result) == {'error'}:
        reason = result['error']
        allowed = ('KeyError', 'ImportError', 'ModuleNotFoundError', 'PermissionError',
                   'AssertionError', 'MemoryError', 'TypeError', 'ValueError',
                   'RuntimeError', 'SystemExit', 'AttributeError', 'RecursionError')
        raise InvalidResponse(reason if reason in allowed else 'OtherWorkerError')
    fields = {'id', 'node', 'mode', 'marker', 'xml_sha256', 'xml_base64',
              'loaded', 'observations', 'raw_exit'}
    if not isinstance(result, dict) or set(result) != fields:
        raise InvalidResponse('MalformedResponse')
    if (not all(isinstance(result[k], str) for k in fields - {'raw_exit','loaded','observations'})
            or type(result['raw_exit']) is not int or not isinstance(result['loaded'], list)
            or not isinstance(result['observations'], list)):
        raise InvalidResponse('MalformedResponse')


def validate(case, mode, result, expected):
    envelope(result)
    require(result['id'] == case['id'] and result['node'] == case['node'] and result['mode'] == mode
            and result['marker'] == expected, 'identity')
    if not result['xml_base64'] or not result['observations']:
        return 'INCONCLUSIVE'
    raw = base64.b64decode(result['xml_base64'], validate=True)
    require(sha(raw) == result['xml_sha256'] and b'<!DOCTYPE' not in raw and b'<!ENTITY' not in raw, 'xml')
    suite, = ET.fromstring(raw).iter('testsuite')
    nodes = list(suite.iter('testcase'))
    if len(nodes) != 1 or suite.get('tests') != '1':
        return 'INCONCLUSIVE'
    test, = nodes
    origin, = result['observations']
    if suite.get('errors') != '0' or suite.get('skipped') != '0' or test.find('error') is not None:
        return 'INCONCLUSIVE'
    require(test.get('classname').replace('.', '/') + '.py::' + test.get('name') == case['node']
            and origin['node'] == case['node'], 'unexpected node')
    if not origin['intact'] or not origin['hits'] or result['loaded'] != [expected]:
        return 'NO_DISPATCH'
    require(675 in origin['lines'], 'owner site not reached')
    expected_injections = ['FORCED_DISPATCH_240_' + case['mutant_ast']] if mode == 'forced' else []
    require(origin['injections'] == expected_injections, 'injection mismatch')
    failure = test.find('failure')
    if result['raw_exit'] == 0 and suite.get('failures') == '0' and failure is None:
        return 'PASS'
    if result['raw_exit'] == 1 and suite.get('failures') == '1' and failure is not None:
        if mode == 'forced':
            # The real client sanitizes owner exceptions crossing its thread boundary.
            return 'FORCED' if '_ProtocolError: MCP initialization failed' in (failure.text or '') else 'INCONCLUSIVE'
        return 'FAILURE_OBSERVED'
    return 'INCONCLUSIVE'


def attempt(project, image, case, mode, index, log):
    def persist(event, **fields):
        print(json.dumps(dict(index=index, id=case['id'], mode=mode, event=event, **fields),
                         sort_keys=True, separators=(',', ':')), file=log, flush=True)
        os.fsync(log.fileno())

    raw = (project / case['module']).read_bytes()
    changed, _, _ = reconstruct(case, raw)
    expected = sha(changed.encode() if mode == 'variant' else raw)
    require(sha((project / case['node'].split('::')[0]).read_bytes()) == case['test_sha256'], 'test drift')
    request = json.dumps(dict(case=case, mode=mode), sort_keys=True).encode()
    (project / 'attempt.json').write_bytes(request)
    name = 'case240-' + secrets.token_hex(16)
    prepare.command("docker", "create", "--name", name, "--pull=never", "--network=none",
                    "--cap-drop=ALL", "--security-opt=no-new-privileges:true", "--read-only",
                    "--user=65532:65532", "--cpus=1", "--memory=1536m", "--memory-swap=1536m",
                    "--pids-limit=32", "--ulimit=fsize=12582912:12582912", "--log-driver=none",
                    "--tmpfs=/tmp:" + prepare.TMP, "--env=HOME=/tmp", "--env=PYTHONUTF8=1",
                    "--mount", f"type=bind,src={project},dst=/opt/project,readonly", image)
    try:
        prepare.validate(prepare.inspect_container(name), project)
        persist('START', request=sha(request), expected=expected)
        try:
            data, code = prepare.start(name)
            result = json.loads(data)
            require(code == 0, 'worker failed')
            outcome = validate(case, mode, result, expected)
            persist('RESULT', outcome=outcome, result=result)
            return outcome
        except InvalidResponse as exc:
            persist('ERROR', error='InvalidResponse', reason=str(exc))
            raise
        except prepare.WorkerDeadline:
            if mode != 'variant':
                raise
            # Only a worker deadline can continue. Cleanup must finish first.
            persist('DEADLINE', seconds=90)
        except Exception as exc:
            persist('ERROR', error=type(exc).__name__)
            raise
    finally:
        prepare.command('docker', 'rm', '-f', name, timeout=20)
    require(not prepare.command('docker', 'container', 'ls', '-aq', '--filter', f'name=^/{name}$').strip(),
            'timed-out container remains')
    persist('TIMEOUT', removed=True)
    return 'TIMEOUT'


def main():
    os.umask(0o022)
    part = int(os.environ['PART'])
    require(part == 0 and os.environ['GITHUB_RUN_ATTEMPT'] == '1' and 'GH_TOKEN' not in os.environ,
            'partition')
    cases = approval.manifest()
    indexes = list(range(len(cases)))
    folder = Path(os.environ['RUNNER_TEMP']) / 'results'
    folder.mkdir()
    image = 'sdk240-' + secrets.token_hex(16) + ':local'
    deadline = time.monotonic() + 25 * 60
    counts = Counter()
    with tempfile.TemporaryDirectory() as tmp, (folder / 'attempts.jsonl').open('x') as log:
        project, context = Path(tmp) / 'project', Path(tmp) / 'context'
        context.mkdir()
        prepare.stage(project, context)
        for path in ('patch240.py', 'trial.py'):
            (project / path).write_bytes((ROOT / path).read_bytes())
        prepare.build(context, image)
        try:
            receipt = dict(part=part, indexes=indexes, run=os.environ['GITHUB_RUN_ID'],
                           commit=os.environ['GITHUB_SHA'], claim=os.environ['RESERVATION_ID'],
                           manifest=approval.MANIFEST, image=prepare.BASE, lock=prepare.LOCK,
                           built=prepare.command('docker', 'image', 'inspect', '--format={{.Id}}', image).decode().strip())
            (folder / 'receipt.json').write_text(json.dumps(receipt, sort_keys=True))
            for i in (0,):
                for mode, outcome in [('clean', 'PASS'), ('forced', 'FORCED')]:
                    require(attempt(project, image, cases[i], mode, i, log) == outcome, f'{mode} control {i}')
            print('Owner control pair verified', flush=True)
            for num, i in enumerate(indexes, 1):
                require(time.monotonic() < deadline, 'time budget exhausted')
                outcome = attempt(project, image, cases[i], 'variant', i, log)
                counts[outcome] += 1
                if num % 40 == 0:
                    print(num, dict(counts), flush=True)
            print('Finished', len(indexes), dict(counts))
            (folder / 'counts.json').write_text(json.dumps(counts, sort_keys=True))
        finally:
            prepare.command('docker', 'image', 'rm', image, timeout=30)


if __name__ == '__main__':
    main()
