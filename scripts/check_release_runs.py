"""Check GitHub run metadata before fetching release artifacts."""
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
QUALITY_240 = {
    'build', 'release-integrity',
    'MCP 2.4 independent of Strands and OpenAI Agents',
    'Historical Studio and ADA normal installation with public SDK 2.2',
    'windows-portability (3.10)', 'windows-portability (3.14)',
    *(f'offline (3.{minor})' for minor in range(10, 15)),
}


def validate(run, jobs, artifacts, *, version, workflow, commit, repo, run_id):
    if version not in ('2.2.1', '2.4.0') or workflow not in ('quality', 'mutation'):
        raise ValueError('Unsupported release or workflow')
    if not (run['id'] == int(run_id) and run['head_sha'] == commit and run['head_branch'] == 'main'
            and run['head_repository']['full_name'] == repo and run['event'] in ('push', 'workflow_dispatch')
            and run['path'] == f'.github/workflows/{workflow}.yml'
            and run['status'] == 'completed' and run['conclusion'] == 'success'):
        raise ValueError('Run provenance mismatch')
    if not jobs or any(j['conclusion'] != 'success' or j['run_id'] != run['id'] for j in jobs):
        raise ValueError('Incomplete job results')
    names = [j['name'] for j in jobs]
    if workflow == 'quality':
        if version == '2.4.0':
            if set(names) != QUALITY_240 or len(names) != len(QUALITY_240):
                raise ValueError('Incomplete quality matrix')
        elif len([n for n in names if n.startswith('offline (')]) != 5:
            raise ValueError('Incomplete offline matrix')
        expected = 'current-candidate-bytes'
    else:
        if names != ['mutation']:
            raise ValueError('Unexpected mutation jobs')
        expected = 'mutation-certified-240' if version == '2.4.0' else 'mutation-results-221'
    matches = [a for a in artifacts if a['name'] == expected]
    if len(matches) != 1 or matches[0]['expired'] is not False or matches[0]['size_in_bytes'] <= 0:
        raise ValueError('Expected a single live release artifact')
    return expected


def check(workflow, version):
    repo = os.environ['GITHUB_REPOSITORY']
    run_id = os.environ[workflow.upper() + '_RUN_ID']
    if not re.fullmatch(r'[1-9][0-9]*', run_id):
        raise ValueError('Invalid run ID')
    endpoint = f'repos/{repo}/actions/runs/{run_id}'

    def pages(name):
        raw = subprocess.check_output(['gh', 'api', '--paginate', '--slurp', endpoint + '/' + name + '?per_page=100'])
        return [row for page in json.loads(raw) for row in page[name]]

    run = json.loads(subprocess.check_output(['gh', 'api', endpoint]))
    return validate(run, pages('jobs'), pages('artifacts'), version=version, workflow=workflow,
                    commit=os.environ['GITHUB_SHA'], repo=repo, run_id=run_id)


if __name__ == '__main__':
    import tomllib
    version = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf8'))['project']['version']
    check('quality', version)
    name = check('mutation', version)
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='ascii') as stream:
        stream.write(f'artifact={name}\n')
