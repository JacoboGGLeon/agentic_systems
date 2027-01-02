"""Bind one reviewed run to the single traced owner association."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

PARENT = BASE = "90d8da5d7cf8bc13a6d5f4e64c1720e43effae29"
BRANCH = "tmp/mcp-240-owner-45"
REPO = "JacoboGGLeon/agentic_systems"
PRE = 53319703980
MANIFEST = "4b169844d577f56b601d3ce30768bdde8bb8183ef4f19be8b9ddd99feabdefea"
EVIDENCE = "662897e52b04a6deff3496d82fbd92629a68258e7888c3ef59e72b9341f13aa3"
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
    require(len(cases)==len(selection)==len({c['id'] for c in cases})==1, 'identity')
    require(all(all(c[k]==v for k,v in row.items()) for c,row in zip(cases,selection)), 'selection')
    return cases


def check():
    env = os.environ
    require(env['GITHUB_REPOSITORY'] == REPO and env['GITHUB_EVENT_NAME'] == 'push'
            and env['GITHUB_REF'] == 'refs/heads/' + BRANCH and env['GITHUB_RUN_ATTEMPT'] == '1',
            'wrong repository, branch or attempt')
    require(git('rev-parse', 'HEAD') == env['GITHUB_SHA'] and git('show', '-s', '--format=%P', 'HEAD') == PARENT
            and set(git('diff', '--name-only', PARENT, 'HEAD').splitlines()) == {
                '.github/workflows/protected-240.yml', '.github/workflows/clean-240.yml', 'cases.json', 'patch240.py', 'trial.py', 'approval.py', 'campaign.py', 'prepare.py'}
            and not git('status', '--porcelain', '--untracked-files=no'), 'changed flight inputs')
    run = env['GITHUB_RUN_ID']
    reviews = api('runs/' + run + '/approvals')
    require(any(x['state'] == 'approved' and x.get('user', {}).get('id') == 31189712
                and any(e['name'] == 'mcp-focal-pilot' for e in x['environments']) for x in reviews),
            'human approval absent')
    pre = api(f'runs/{PRE}')
    require(pre['head_sha'] == BASE and pre['conclusion'] == 'success' and pre['run_attempt'] == 1
            and pre['path'] == '.github/workflows/clean-240.yml', 'wrong clean run')
    artifact = api('artifacts/18473638409')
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
                     ids=[r['id'] for r in cases], partitions=1, workers=1)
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
        require(0 <= int(time.time()) - int(os.environ['RESERVED_AT']) < 1800, 'expired reservation')


if __name__ == '__main__':
    main()
