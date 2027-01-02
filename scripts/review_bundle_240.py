"""Build or replay a data-only review bundle. This command never authorizes delivery."""
import argparse
import io
import json
from pathlib import Path
import re
import stat
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import verify_mutations_240 as verifier  # noqa: E402

BUNDLE = ROOT / 'quality/mutation-review-240.zip'
PIN = ROOT / 'release/mutation-review-240.sha256'
MAX_BYTES = 32 * 1024 * 1024
MAX_TOTAL = 192 * 1024 * 1024
MAX_FILE = 6_000_000


class Snapshot:
    """Expose only exact paths requested by the trusted verifier. No extraction."""
    def __init__(self, source):
        self.source = source
        self.data = {}

    def __truediv__(self, key):
        if key not in self.data:
            if not re.fullmatch(r'[a-zA-Z0-9_./-]+', key) or any(
                    part in ('', '.', '..') for part in key.split('/')):
                raise ValueError('Invalid evidence path')
            with (self.source / key).open('rb') as stream:
                raw = stream.read(MAX_FILE + 1)
            if len(raw) > MAX_FILE:
                raise ValueError('Oversize evidence')
            if key.endswith('.xml'):
                raw = re.sub(rb'hostname="[^"]*"', b'hostname="local"', raw)
            self.data[key] = raw
        return Member(self.data[key])


class Member:
    def __init__(self, data):
        self.data = data

    def open(self, mode):
        if mode != 'rb':
            raise ValueError('Read-only evidence')
        return io.BytesIO(self.data)


def build(source, output):
    snapshot = Snapshot(source)
    verifier.verify_adjudication(snapshot)
    with zipfile.ZipFile(output, 'x') as archive:
        for name, raw in sorted(snapshot.data.items()):
            archive.writestr(zipfile.ZipInfo(name), raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return verifier.sha(output.read_bytes())


def replay(bundle, expected, *, include_files=False):
    with bundle.open('rb') as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES or verifier.sha(data) != expected:
        raise ValueError('Untrusted review bundle')
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        if not 0 < len(entries) <= 1024 or sum(e.file_size for e in entries) > MAX_TOTAL:
            raise ValueError('Review bundle limits')
        names = {e.filename for e in entries}
        if len(names) != len(entries) or any(
                e.orig_filename != e.filename or e.is_dir() or e.file_size > MAX_FILE or stat.S_ISLNK(e.external_attr >> 16)
                or e.compress_type != zipfile.ZIP_DEFLATED or e.flag_bits & 1
                or not re.fullmatch(r'[a-zA-Z0-9_./-]+', e.filename)
                or any(p in ('', '.', '..') for p in e.filename.split('/')) for e in entries):
            raise ValueError('Unexpected review member')
        snapshot = Snapshot(zipfile.Path(archive))
        report = verifier.verify_adjudication(snapshot)
        if names != snapshot.data.keys():
            raise ValueError('Unused evidence')
    if report['release_ready'] is not False or report['credited'] != 0 or report['release_credits'] != 0:
        raise ValueError('Diagnostic cannot grant release credit')
    return (report, snapshot.data) if include_files else report


def review(commit, output):
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    import tomllib
    version = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf8'))['project']['version']
    if version != '2.4.0' or not re.fullmatch('[a-f0-9]{40}', commit) or commit != head:
        raise ValueError('Wrong review commit or version')
    digest = PIN.read_text(encoding='ascii').strip()
    report = replay(BUNDLE, digest)
    summary = dict(version=version, checkout=commit, historical_base=verifier.BASE,
                   bundle_sha256=digest, status='DIAGNOSTIC_ONLY', release_ready=False,
                   unresolved=report['unresolved'], credited=report['credited'],
                   technical=report['m23_technical'], profiles=report['m24_profiles'],
                   admission=report['m25_admission'], focused_review=report['m26_review'],
                   m27_controls=report['m27_controls'], distinct_failures=report['m27_distinct'],
                   m28_review=report['m28_review'], m28_baselines=report['m28_baselines'],
                   m29_review=report['m29_review'], m29_references=report['m29_references'])
    with output.open('x', encoding='ascii') as stream:
        json.dump(summary, stream, sort_keys=True, indent=2)
    print(json.dumps(summary, sort_keys=True))
    return 2


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--build-from', type=Path)
    mode.add_argument('--review-commit')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.build_from:
        print(build(args.build_from, args.output))
    else:
        raise SystemExit(review(args.review_commit, args.output))
