"""Create a new isolated mutation run, with an inherited offline boundary."""
import argparse
from datetime import datetime, timezone
import hashlib
from importlib.metadata import distribution, version
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import tomllib


def launch(command, *, cwd, env, log, timeout, identity_name='controller-identity.json'):
    """Own the controller tree before releasing its startup handshake."""
    job = None
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes

        class Basic(ctypes.Structure):
            _fields_ = [('process_time', ctypes.c_int64), ('job_time', ctypes.c_int64), ('flags', wintypes.DWORD), ('minimum', ctypes.c_size_t), ('maximum', ctypes.c_size_t), ('active', wintypes.DWORD), ('affinity', ctypes.c_size_t), ('priority', wintypes.DWORD), ('scheduling', wintypes.DWORD)]

        class IO(ctypes.Structure):
            _fields_ = [(name, ctypes.c_uint64) for name in ('read_ops', 'write_ops', 'other_ops', 'read_bytes', 'write_bytes', 'other_bytes')]

        class Extended(ctypes.Structure):
            _fields_ = [('basic', Basic), ('io', IO), ('process_limit', ctypes.c_size_t), ('job_limit', ctypes.c_size_t), ('peak_process', ctypes.c_size_t), ('peak_job', ctypes.c_size_t)]

        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        kernel.CreateJobObjectW.restype = wintypes.HANDLE
        kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        kernel.GetProcessTimes.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        kernel.IsProcessInJob.argtypes = [wintypes.HANDLE, wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL)]
        native = ctypes.WinDLL('ntdll')
        native.NtResumeProcess.argtypes = [wintypes.HANDLE]
        native.NtResumeProcess.restype = ctypes.c_long

        def birth(handle):
            values = [ctypes.c_uint64() for _ in range(4)]
            if not kernel.GetProcessTimes(handle, *(ctypes.byref(value) for value in values)):
                raise OSError(ctypes.get_last_error(), 'Cannot bind owned process creation time')
            return values[0].value
        job = kernel.CreateJobObjectW(None, None)
        limits = Extended()
        limits.basic.flags = 0x2000
        if not job or not kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
            if job:
                kernel.CloseHandle(job)
            raise OSError(ctypes.get_last_error(), 'Cannot establish mutation job boundary')
    process = None
    try:
        process = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT, start_new_session=os.name != 'nt', creationflags=0x4 if os.name == 'nt' else 0)
        if job and not kernel.AssignProcessToJobObject(job, int(process._handle)):
            raise OSError(ctypes.get_last_error(), 'Cannot bind controller to job')
        identity = {'runner_pid': os.getpid(), 'controller_launcher_pid': process.pid, 'output_root': str(cwd.parent.resolve()), 'executable': sys.executable, 'created_utc': datetime.now(timezone.utc).isoformat()}
        if job:
            identity.update(runner_creation_filetime=birth(kernel.GetCurrentProcess()), controller_creation_filetime=birth(int(process._handle)))
            member = wintypes.BOOL()
            if not kernel.IsProcessInJob(int(process._handle), job, ctypes.byref(member)) or not member.value:
                raise OSError(ctypes.get_last_error(), 'Controller is not in its owned job')
            identity.update(suspended_before_job_binding=True, assigned_own_job=True, job_limit_flags=0x2000)
        with (cwd.parent / identity_name).open('x') as identity_file:
            json.dump(identity, identity_file, indent=2)
        if job:
            status = native.NtResumeProcess(int(process._handle))
            if status < 0:
                raise OSError(status, 'Cannot resume owned controller')
        process.stdin.write(b'GO\n')
        process.stdin.close()
        try:
            return process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return 'TIMEOUT'
    finally:
        if job:
            kernel.CloseHandle(job)
        elif process is not None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        if process is not None:
            if process.poll() is None:
                process.kill()
            process.wait()


def snapshot(source, target):
    selected = ['src', 'tests', 'scripts', 'tutorials', 'examples', 'skills', 'docs', '.github', 'README.md', 'pyproject.toml', 'mutation-policy-230.json']
    inventory = {}
    for name in selected:
        entry = source / name
        members = sorted(entry.rglob('*')) if entry.is_dir() else [entry]
        for item in members:
            relative = item.relative_to(source)
            if '__pycache__' in relative.parts or item.suffix == '.pyc':
                continue
            if item.name == '.env.example':
                continue  # Public templates are unnecessary for the selected tests.
            if item.is_symlink():
                raise ValueError('Snapshot links are forbidden: ' + str(relative))
            if item.is_file():
                if item.name.startswith('.env'):
                    raise ValueError('Private configuration cannot enter the snapshot')
                data = item.read_bytes()
                destination = target / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(data)
                inventory[relative.as_posix()] = hashlib.sha256(data).hexdigest()
    return inventory


def run(output, max_children=2, timeout=3600, mutants=()):
    if version('mutmut') != '3.10.0':
        raise ValueError('Requires reviewed mutmut 3.10.0')
    if not 1 <= max_children <= 8 or not 1 <= timeout <= 14400:
        raise ValueError('Invalid process/time bound')
    if any(re.fullmatch(r'agentic_systems\._(?:configuration|contracts|results|skill_package)\.[A-Za-z0-9_ǁ]+__mutmut_\d+', name) is None for name in mutants):
        raise ValueError('Invalid targeted mutation selector')
    source = Path(__file__).resolve().parents[1]
    output = output.resolve()
    output.mkdir(exist_ok=False)
    project = output / 'project'
    project.mkdir()
    inventory = snapshot(source, project)
    (output / 'snapshot.json').write_text(json.dumps(inventory, indent=2, sort_keys=True))
    dependency = Path(distribution('urllib3').locate_file('urllib3/util/connection.py')).resolve(strict=True)
    (output / 'guard-binding.json').write_text(json.dumps({'guard_sha256': inventory['scripts/mutation_offline/sitecustomize.py'], 'offline_sha256': inventory['tutorials/_offline.py'], 'urllib3_connection_path': str(dependency), 'urllib3_connection_sha256': hashlib.sha256(dependency.read_bytes()).hexdigest()}))
    for folder in ('home', 'tmp'):
        (output / folder).mkdir()
    names = ('SYSTEMROOT', 'WINDIR', 'COMSPEC', 'PATH')
    environment = {key: os.environ[key] for key in names if key in os.environ}
    environment.update(HOME=str(output / 'home'), USERPROFILE=str(output / 'home'), TMP=str(output / 'tmp'), TEMP=str(output / 'tmp'), TMPDIR=str(output / 'tmp'), PYTHONPATH=str(project / 'scripts/mutation_offline'), PYTHONNOUSERSITE='1', PYTEST_DISABLE_PLUGIN_AUTOLOAD='1', AWS_EC2_METADATA_DISABLED='true', MUTATION_OFFLINE_ROOT=str(output), AGENTIC_TEST_REQUIRE_INSTALLED='0')
    environment.update(PYTHONUTF8='1', PYTHONIOENCODING='utf-8')
    environment.update(OPENAI_AGENTS_DISABLE_TRACING='1', OTEL_SDK_DISABLED='true')
    environment['AGENTIC_TEST_VERSION'] = tomllib.loads((project / 'pyproject.toml').read_text(encoding='utf-8'))['project']['version']
    started = time.monotonic()
    journal = output / 'guard.jsonl'
    handshake = 'import sys, os, sitecustomize; assert sys.stdin.readline() == "GO\\n"; assert sitecustomize.verify_active(os.environ["MUTATION_OFFLINE_ROOT"]); '
    preflight = handshake + 'import tomllib; sys.path.insert(0,"src"); import pytest; config=tomllib.load(open("pyproject.toml","rb")); raise SystemExit(pytest.main(["-c","pyproject.toml","-q","-x","-o","pythonpath=","-p","mutation_guard_plugin",*config["tool"]["mutmut"]["pytest_add_cli_args_test_selection"]]))'
    with (output / 'sdk-preflight.log').open('xb') as log:
        preflight_code = launch([sys.executable, '-c', preflight], cwd=project, env=environment, log=log, timeout=min(timeout, 600), identity_name='preflight-controller-identity.json')
    preflight_events = [json.loads(line) for line in journal.read_text(encoding='utf-8').splitlines()] if journal.exists() else []
    preflight_ok = (preflight_code == 0 and any(item['kind'] == 'startup' for item in preflight_events)
                    and not any(item['kind'] == 'violation' for item in preflight_events))
    with (output / 'sdk-preflight.json').open('x') as result:
        json.dump({'exit_code': preflight_code, 'boundary_pass': preflight_ok, 'guard_violations': sum(item['kind'] == 'violation' for item in preflight_events)}, result, indent=2)
    exit_code = 'PREFLIGHT_FAILED'
    if preflight_ok:
        command = [sys.executable, '-c', handshake + 'from mutmut.__main__ import cli; cli()', 'run', '--max-children', str(max_children), *mutants]
        with (output / 'mutation-run.log').open('xb') as log:
            exit_code = launch(command, cwd=project, env=environment, log=log, timeout=timeout)
    events = [json.loads(line) for line in journal.read_text(encoding='utf-8').splitlines()] if journal.exists() else []
    catalog = {}
    for path in (project / 'mutants').rglob('*.meta'):
        data = json.loads(path.read_text(encoding='utf-8'))
        if 'exit_code_by_key' in data:
            catalog[path.relative_to(project / 'mutants').as_posix().removesuffix('.meta')] = data['exit_code_by_key']
    summary = {'exit_code': exit_code, 'preflight_exit_code': preflight_code, 'preflight_boundary_pass': preflight_ok, 'elapsed_s': time.monotonic() - started, 'versions': {'python': sys.version.split()[0], 'mutmut': version('mutmut')}, 'guard_startups': sum(e['kind'] == 'startup' for e in events), 'guard_violations': sum(e['kind'] == 'violation' for e in events), 'counts': {key: len(value) for key, value in catalog.items()}, 'statuses': {str(status): sum(code == status for records in catalog.values() for code in records.values()) for status in (None, 0, 1, 3, 5, 33, 34, 35, 36, 37)}, 'mutation_gate': 'NOT_EVALUATED', 'inference_requests': 0}
    (output / 'catalog.json').write_text(json.dumps(catalog, indent=2, sort_keys=True))
    summary['targeted_selectors'] = list(mutants)
    (output / 'run-summary.json').write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))
    return 0 if exit_code == 0 and summary['guard_startups'] and not summary['guard_violations'] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--max-children', type=int, default=2)
    parser.add_argument('--timeout', type=int, default=3600)
    parser.add_argument('--mutants', nargs='+', default=[])
    args = parser.parse_args()
    raise SystemExit(run(args.output, args.max_children, args.timeout, args.mutants))


if __name__ == '__main__':
    main()
