"""Challenge the offline verifier with altered in-memory records, never SDK code."""
import argparse
import json
from pathlib import Path

from verify_mutations_240 import PILOT, PRE, read_evidence, verify_records, require


def challenge(directory, pilot=13):
    pre_dir, pilot_dir = ("gh-preflight-05/", "gh-pilot-05/") if pilot == 15 else (PRE, PILOT)
    files = read_evidence(directory, pilot=pilot)
    baseline = verify_records(files, pilot=pilot)
    rejected = []
    archive = pilot_dir + 'evidence.zip/'
    extra = ()
    if pilot == 15:
        excluded = 'agentic_systems._mcp.x__validate__mutmut_21'
        extra = (
            ('extra identity', archive + 'receipt.json', lambda d: d['pilot_ids'].append(excluded)),
            ('wrong reservation', pilot_dir + 'claim.zip/mcp-focal-claim.json',
             lambda d: d['reserved_ids'].__setitem__(0, excluded)),
            ('reordered attempts', archive + 'mcp-focal-ledger.json', lambda d: d['attempted'].reverse()),
        )
    for name, key, alter in (
        ('duplicate id', 'catalogue/catalogue.json', lambda d: d['rows'].__setitem__(1, d['rows'][0])),
        ('altered delta', 'catalogue/catalogue.json', lambda d: d['rows'][0].update(diff='')),
        ('missing approval', pilot_dir + 'reviewer-confirmed.json', lambda d: d.clear()),
        ('replayed job', pilot_dir + 'run.json', lambda d: d.update(run_attempt=2)),
        ('empty reservation', pilot_dir + 'claim.zip/mcp-focal-claim.json', lambda d: d.update(reserved_attempts=0)),
        ('wrong preflight', pre_dir + 'evidence.zip/receipt.json', lambda d: d.update(commit='invalid')),
        ('missing attempt', archive + 'mcp-focal-ledger.json', lambda d: d['attempted'].pop()),
        ('partial inconsistency', archive + 'partial-receipt.json', lambda d: d['attempts'].pop()),
        ('missing XML', archive + 'junit-records.json', lambda d: d.pop()),
        ('swapped XML', archive + 'junit-records.json', lambda d: d.reverse()),
        ('altered XML', archive + 'junit-records.json', lambda d: d[-1].update(xml_base64='')),
        ('wrong marker', archive + 'junit-records.json', lambda d: d[-1].update(marker='other')),
        ('wrong origin', archive + 'junit-records.json', lambda d: d[-1]['dispatch_origin'][0].update(target='other')),
        ('wrong exit', archive + 'junit-records.json', lambda d: d[-1].update(raw_exit=0)),
        ('cleanup absent', pilot_dir + 'job.json', lambda d: d.update(steps=[])),
        *extra,
    ):
        record = json.loads(files[key])
        alter(record)
        try:
            verify_records({**files, key: json.dumps(record).encode()}, pilot=pilot)
        except ValueError as exc:
            rejected.append(dict(name=name, reason=str(exc)))
        else:
            raise ValueError('Accepted invalid evidence: ' + name)
    require(len(rejected) == 15 + len(extra), 'Incomplete challenges')
    return dict(baseline=baseline, rejected=rejected)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--pilot', type=int, choices=(13, 15), default=13)
    args = parser.parse_args()
    print(json.dumps(challenge(args.directory, args.pilot), indent=2))
