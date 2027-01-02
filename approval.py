"""Bind one reviewed run to the 2,409 exact traced associations."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

BASE = "515ce4a5d81526952e0d28e5116695bb0b13f337"
BRANCH = "tmp/mcp-240-campaign-2409"
REPO = "JacoboGGLeon/agentic_systems"
PRE = 53242184513
MANIFEST = "bebee4a10fa9af309d145b9f538f26a0d48827727c372f5964289c6d373a98d1"
EVIDENCE = "b85af6406ac963a4ced6531626b463e6ff7cc2ff3aaf5a28b419d62324c00779"
CLAIM = "claim-240-" + MANIFEST
ROOT = Path(__file__).resolve().parent


def require(value, reason):
    if not value:
        raise RuntimeError(reason)


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True, timeout=15).strip()


def api(path):
    data = subprocess.check_output(['gh', 'api', 'repos/' + REPO + '/actions/' + path], timeout=30)
    return json.loads(data)


def manifest():
    data = (ROOT / 'cases.json').read_bytes()
    require(hashlib.sha256(data).hexdigest() == MANIFEST, 'unreviewed selection')
    cases = json.loads(data)
    require(len({r['id'] for r in cases}) == len(cases) == 2409, 'duplicate identity')
    return cases


def check():
    env = os.environ
    require(env['GITHUB_REPOSITORY'] == REPO and env['GITHUB_EVENT_NAME'] == 'push'
            and env['GITHUB_REF'] == 'refs/heads/' + BRANCH and env['GITHUB_RUN_ATTEMPT'] == '1',
            'wrong repository, branch or attempt')
    require(git('rev-parse', 'HEAD') == env['GITHUB_SHA'] and git('show', '-s', '--format=%P', 'HEAD') == BASE
            and set(git('diff', '--name-only', BASE, 'HEAD').splitlines()) == {
                '.github/workflows/protected-240.yml', 'cases.json', 'approval.py', 'campaign.py',
                'patch240.py', 'trial.py', 'prepare.py'}
            and not git('status', '--porcelain', '--untracked-files=no'), 'changed flight inputs')
    run = env['GITHUB_RUN_ID']
    reviews = api('runs/' + run + '/approvals')
    require(any(x['state'] == 'approved' and x.get('user', {}).get('id') == 31189712
                and any(e['name'] == 'mcp-focal-pilot' for e in x['environments']) for x in reviews),
            'human approval absent')
    pre = api(f'runs/{PRE}')
    require(pre['head_sha'] == BASE and pre['conclusion'] == 'success' and pre['run_attempt'] == 1
            and pre['path'] == '.github/workflows/clean-240.yml', 'wrong clean run')
    artifact = api('artifacts/18442882388')
    require(artifact['workflow_run']['id'] == PRE and artifact['name'] == 'clean-240'
            and not artifact['expired'] and artifact['digest'] == 'sha256:' + EVIDENCE, 'clean artifact drift')
    return run


def main():
    run = check()
    cases = manifest()
    if os.environ['GITHUB_JOB'] == 'reserve':
        require(api('artifacts?name=' + CLAIM)['total_count'] == 0, 'already reserved')
        claim = dict(run=run, commit=os.environ['GITHUB_SHA'], attempt=1, manifest=MANIFEST,
                     preflight=PRE, evidence=EVIDENCE, created=int(time.time()),
                     ids=[r['id'] for r in cases], partitions=5, workers=1)
        with (Path(os.environ['RUNNER_TEMP']) / 'reservation.json').open('x') as stream:
            json.dump(claim, stream, sort_keys=True)
    else:
        require(os.environ['GITHUB_JOB'] == 'partition', 'unknown job')
        found = api('artifacts?name=' + CLAIM)
        require(found['total_count'] == 1, 'missing or duplicate reservation')
        item, = found['artifacts']
        require(item['workflow_run']['id'] == int(run) and item['name'] == CLAIM and not item['expired']
                and item['digest'] == 'sha256:' + os.environ['RESERVATION_DIGEST'].removeprefix('sha256:')
                and str(item['id']) == os.environ['RESERVATION_ID'], 'reservation drift')
        require(0 <= int(time.time()) - int(os.environ['RESERVED_AT']) < 36000, 'expired reservation')


if __name__ == '__main__':
    main()
