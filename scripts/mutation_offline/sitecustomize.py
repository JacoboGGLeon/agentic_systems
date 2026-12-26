"""Inherited offline boundary for mutation workers; active only in the runner."""
from collections.abc import Mapping
import json
import hashlib
import os
from pathlib import Path
import platform
import re
import subprocess
import socket
import sys

_proof = None
_POPEN_TYPE = subprocess.Popen
_POSIX_SPAWN_CODE = getattr(getattr(_POPEN_TYPE, '_posix_spawn', None), '__code__', None)
_SOCKETPAIR_CODES = frozenset(
    operation.__code__
    for operation in (getattr(socket, '_fallback_socketpair', None), socket.socketpair)
    if getattr(operation, '__code__', None) is not None
    and operation.__globals__ is socket.__dict__
    and Path(operation.__code__.co_filename).resolve() == Path(socket.__file__).resolve()
)


def permitted_posix_spawn(executable, command, frame):
    return (_POSIX_SPAWN_CODE is not None and frame.f_code is _POSIX_SPAWN_CODE
            and isinstance(frame.f_locals.get('self'), _POPEN_TYPE)
            and command is frame.f_locals.get('args')
            and permitted_process(executable, command))


def permitted_spawn_environment(environment, root):
    # CPython posix_spawn accepts None to inherit the current sanitized env.
    inherited = os.environ if environment is None else environment
    return isinstance(inherited, Mapping) and inherited.get('MUTATION_OFFLINE_ROOT') == str(root)


def verify_active(root):
    """Challenge the registered hook, rather than trusting an environment flag."""
    return _proof is not None and _proof(Path(root).resolve())


def permitted_process(executable, command):
    """Recognize exact mutmut worker and stdlib multiprocessing bootstraps."""
    python = str(Path(sys.executable).resolve())
    worker = [python, '-m', 'mutmut.workers.spawn_worker']
    if isinstance(command, str):
        if command == subprocess.list2cmdline(worker):
            return executable is None or Path(executable).resolve() == Path(python)
        # Windows multiprocessing uses this fixed stdlib command, not user code.
        expression = r'from multiprocessing.spawn import spawn_main; spawn_main\(parent_pid=\d+, pipe_handle=\d+\)'
        prefix = subprocess.list2cmdline([python, '-c']) + ' "'
        return (executable is not None and Path(executable).resolve() == Path(python)
                and command.startswith(prefix) and command.endswith('" --multiprocessing-fork')
                and re.fullmatch(expression, command[len(prefix):-len('" --multiprocessing-fork')]) is not None)
    if not isinstance(command, (list, tuple)) or not command:
        return False
    if Path(command[0]).resolve() != Path(python):
        return False
    if executable is not None and Path(executable).resolve() != Path(python):
        return False
    if list(command[1:]) == worker[1:]:
        return True
    tail = list(command[1:])
    if len(tail) == 3 and tail[0] == '-c' and tail[-1] == '--multiprocessing-fork':
        return re.fullmatch(r'from multiprocessing.spawn import spawn_main; spawn_main\((?:tracker_fd=\d+, pipe_handle=\d+|parent_pid=\d+, pipe_handle=\d+)\)', tail[1]) is not None
    return (len(tail) == 2 and tail[0] == '-c'
            and re.fullmatch(r'from multiprocessing.resource_tracker import main;main\(\d+\)', tail[1]) is not None)


def install(root):
    global _proof
    root = Path(root).resolve(strict=True)
    own = Path(__file__).resolve(strict=True)
    expected = root / 'project/scripts/mutation_offline/sitecustomize.py'
    binding = json.loads((root / 'guard-binding.json').read_text(encoding='utf-8'))
    if own != expected or hashlib.sha256(own.read_bytes()).hexdigest() != binding['guard_sha256']:
        raise RuntimeError('Invalid mutation guard binding')
    temporary = root / 'tmp'
    journal = root / 'guard.jsonl'
    token = object()

    class Proof(Exception):
        pass
    if sys.platform == 'win32':
        win = sys.getwindowsversion()
        # platform.uname otherwise spawns cmd/ver; no shell permission is needed.
        platform._uname_cache = platform.uname_result('Windows', 'offline', str(win.major), str(win.build), 'AMD64')
        native = win.platform_version
        def native_version(system='', release='', version='', supported_platforms=('win32',)):
            return 'Windows', str(native[0]), '.'.join(map(str, native))
        platform._syscmd_ver = native_version
    else:
        uname = os.uname()
        platform._uname_cache = platform.uname_result(*uname)
    platform._uname_cache.__dict__['processor'] = platform._uname_cache.machine

    def record(kind, event):
        with journal.open('a', encoding='utf-8') as stream:
            entry = {'kind': kind, 'event': event, 'pid': os.getpid()}
            if kind == 'violation':
                frame = sys._getframe(1)
                names = []
                while frame is not None and len(names) < 8:
                    names.append(frame.f_code.co_name)
                    frame = frame.f_back
                entry['functions'] = names
            stream.write(json.dumps(entry) + '\n')

    def deny(event):
        record('violation', event)
        raise PermissionError('Mutation offline boundary: ' + event)

    def audit(event, args):
        if event == 'agentic.mutation.guard.probe' and args == (token,):
            raise Proof()
        if event.startswith('socket.') and event not in {'socket.__new__', 'socket.gethostname'}:
            frame = sys._getframe(1)
            selfpipe = False
            if frame.f_code in _SOCKETPAIR_CODES:
                listener = frame.f_locals.get('lsock')
                if event == 'socket.bind' and args[0] is listener:
                    selfpipe = args[1] in {('127.0.0.1', 0), ('::1', 0)}
                if event == 'socket.connect' and listener is not None and args[0] is frame.f_locals.get('csock'):
                    bound = listener.getsockname()[:2]
                    selfpipe = bound[0] in {'127.0.0.1', '::1'} and args[1][:2] == bound
            connection = sys.modules.get('urllib3.util.connection')
            probe = getattr(connection, '_has_ipv6', None)
            ipv6_probe = (event == 'socket.bind' and probe is not None
                          and frame.f_code is probe.__code__
                          and Path(frame.f_code.co_filename).resolve() == Path(binding['urllib3_connection_path'])
                          and hashlib.sha256(Path(frame.f_code.co_filename).read_bytes()).hexdigest() == binding['urllib3_connection_sha256']
                          and args[0] is frame.f_locals.get('sock')
                          and args[1] == ('::1', 0)
                          and args[0].family == socket.AF_INET6
                          and args[0].type == socket.SOCK_STREAM)
            if ipv6_probe:
                record('housekeeping', 'urllib3_ipv6_capability_bind')
            if not selfpipe and not ipv6_probe:
                deny(event)
        if event == 'os.posix_spawn':
            if (not permitted_posix_spawn(args[0], args[1], sys._getframe(1))
                    or not Path.cwd().resolve().is_relative_to(root / 'project')
                    or not permitted_spawn_environment(args[2], root)):
                deny(event)
            record('worker', event)
        if event in {'os.system', 'os.exec', 'os.spawn'}:
            deny(event)
        if event == 'subprocess.Popen':
            executable, command = args[:2]
            if not permitted_process(executable, command):
                # mutmut probes Git even when Git change detection is disabled.
                # Suppress that optional tool probe, never execute Git or a shell.
                if command == ['git', 'rev-parse', 'HEAD'] or command == 'git rev-parse HEAD':
                    raise PermissionError('Git metadata probe disabled')
                deny(event)
            record('worker', event)
        if event == 'open' and isinstance(args[0], (str, bytes)):
            path = Path(os.fsdecode(args[0])).resolve()
            parts = {part.lower() for part in path.parts}
            private = bool(parts & {'.aws', '.ssh', '.azure', '.config'}) or path.name.lower().startswith('.env')
            # Unit tests deliberately create synthetic configuration in private TEMP.
            if private and not path.is_relative_to(temporary):
                deny('private_configuration')

    sys.addaudithook(audit)
    def proof(claimed_root):
        if claimed_root != root:
            return False
        try:
            sys.audit('agentic.mutation.guard.probe', token)
        except Proof:
            return True
        return False
    _proof = proof
    os.environ['MUTATION_OFFLINE_GUARD'] = 'active-v2'
    record('startup', 'sitecustomize')


if __name__ == 'sitecustomize' and os.environ.get('MUTATION_OFFLINE_ROOT'):
    install(os.environ['MUTATION_OFFLINE_ROOT'])
