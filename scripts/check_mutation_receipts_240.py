"""Challenge the offline verifier with altered in-memory records, never SDK code."""
import argparse
import json
from pathlib import Path

from verify_mutations_240 import PILOT, PRE, read_evidence, verify_records, require


def challenge(directory):
    files = read_evidence(directory)
    baseline = verify_records(files)
    rejected = []
    archive = PILOT + 'evidence.zip/'
    for name, key, alter in (
        ('duplicate id', 'catalogue/catalogue.json', lambda d: d['rows'].__setitem__(1, d['rows'][0])),
        ('altered delta', 'catalogue/catalogue.json', lambda d: d['rows'][0].update(diff='')),
        ('missing approval', PILOT + 'reviewer-confirmed.json', lambda d: d.clear()),
        ('replayed job', PILOT + 'run.json', lambda d: d.update(run_attempt=2)),
        ('empty reservation', PILOT + 'claim.zip/mcp-focal-claim.json', lambda d: d.update(reserved_attempts=0)),
        ('wrong preflight', PRE + 'evidence.zip/receipt.json', lambda d: d.update(commit='invalid')),
        ('missing attempt', archive + 'mcp-focal-ledger.json', lambda d: d['attempted'].pop()),
        ('partial inconsistency', archive + 'partial-receipt.json', lambda d: d['attempts'].pop()),
        ('missing XML', archive + 'junit-records.json', lambda d: d.pop()),
        ('swapped XML', archive + 'junit-records.json', lambda d: d.reverse()),
        ('altered XML', archive + 'junit-records.json', lambda d: d[-1].update(xml_base64='')),
        ('wrong marker', archive + 'junit-records.json', lambda d: d[-1].update(marker='other')),
        ('wrong origin', archive + 'junit-records.json', lambda d: d[-1]['dispatch_origin'][0].update(target='other')),
        ('wrong exit', archive + 'junit-records.json', lambda d: d[-1].update(raw_exit=0)),
        ('cleanup absent', PILOT + 'job.json', lambda d: d.update(steps=[])),
    ):
        record = json.loads(files[key])
        alter(record)
        try:
            verify_records({**files, key: json.dumps(record).encode()})
        except ValueError as exc:
            rejected.append(dict(name=name, reason=str(exc)))
        else:
            raise ValueError('Accepted invalid evidence: ' + name)
    require(len(rejected) == 15, 'Incomplete challenges')
    return dict(baseline=baseline, rejected=rejected)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    print(json.dumps(challenge(parser.parse_args().directory), indent=2))
