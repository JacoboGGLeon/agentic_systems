"""Bind one reviewed run to the 538 exact traced associations."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

PARENT = BASE = "85cf8cfbc6b075226f99d0f662ccd76c876bfe6b"
BRANCH = "tmp/mcp-240-protected-538"
REPO = "JacoboGGLeon/agentic_systems"
PRE = 53310497705
MANIFEST = "eb328a2ba6daf11180854c8690a512d860f241da3e7e7269d0b49018fa3d0731"
EVIDENCE = "b15099f2e462724094bede4668fb3b9894d3ad77deefd44c8158082d9668d265"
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
    require(hashlib.sha256(data).hexdigest()==MANIFEST, 'manifest')
    cases=json.loads(data)
    selection=json.loads((ROOT/'selection.json').read_bytes())
    require(len(cases)==len(selection)==len({c['id'] for c in cases})==538, 'identity')
    require(all(all(c[k]==v for k,v in row.items()) for c,row in zip(cases,selection)), 'selection')
    return cases


def check():
    env = os.environ
    require(env['GITHUB_REPOSITORY'] == REPO and env['GITHUB_EVENT_NAME'] == 'push'
            and env['GITHUB_REF'] == 'refs/heads/' + BRANCH and env['GITHUB_RUN_ATTEMPT'] == '1',
            'wrong repository, branch or attempt')
    require(git('rev-parse', 'HEAD') == env['GITHUB_SHA'] and git('show', '-s', '--format=%P', 'HEAD') == PARENT
            and set(git('diff', '--name-only', PARENT, 'HEAD').splitlines()) == {
                '.github/workflows/protected-240.yml', 'cases.json', 'patch240.py', 'trial.py', 'approval.py', 'campaign.py', 'prepare.py'}
            and not git('status', '--porcelain', '--untracked-files=no'), 'changed flight inputs')
    run = env['GITHUB_RUN_ID']
    reviews = api('runs/' + run + '/approvals')
    require(any(x['state'] == 'approved' and x.get('user', {}).get('id') == 31189712
                and any(e['name'] == 'mcp-focal-pilot' for e in x['environments']) for x in reviews),
            'human approval absent')
    pre = api(f'runs/{PRE}')
    require(pre['head_sha'] == BASE and pre['conclusion'] == 'success' and pre['run_attempt'] == 1
            and pre['path'] == '.github/workflows/clean-240.yml', 'wrong clean run')
    artifact = api('artifacts/18469874230')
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
                     ids=[r['id'] for r in cases], partitions=2, workers=1)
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
        require(0 <= int(time.time()) - int(os.environ['RESERVED_AT']) < 10800, 'expired reservation')


if __name__ == '__main__':
    main()
