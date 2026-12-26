"""Process-local audit guard. This is an offline harness, not an OS sandbox."""

import socket
import os
import platform
from pathlib import Path
import sys
import threading

_lock = threading.Lock()
_installed = False
_blocked = 0
_blocked_records = []
_SOCKETPAIR_CODES = frozenset(
    operation.__code__
    for operation in (getattr(socket, '_fallback_socketpair', None), socket.socketpair)
    if getattr(operation, '__code__', None) is not None
    and operation.__globals__ is socket.__dict__
    and Path(operation.__code__.co_filename).resolve() == Path(socket.__file__).resolve()
)


def _stdlib_self_pipe_connect(args, frame):
    if frame.f_code not in _SOCKETPAIR_CODES:
        return False
    listener = frame.f_locals.get('lsock')
    client = frame.f_locals.get('csock')
    if listener is None or client is None or args[0] is not client:
        return False
    bound = listener.getsockname()[:2]
    return bound[0] in {'127.0.0.1', '::1'} and args[1][:2] == bound


def enforce_offline():
    global _installed
    if os.environ.get('MUTATION_OFFLINE_ROOT'):
        # The mutation controller must spawn only its exact owned test workers.
        # Its inherited guard also denies private configuration and all network.
        import hashlib
        import json
        from pathlib import Path
        import sitecustomize

        root = Path(os.environ['MUTATION_OFFLINE_ROOT']).resolve(strict=True)
        expected = root / 'project/scripts/mutation_offline/sitecustomize.py'
        binding = json.loads((root / 'guard-binding.json').read_text(encoding='utf-8'))
        if (Path(sitecustomize.__file__).resolve() != expected
                or hashlib.sha256(expected.read_bytes()).hexdigest() != binding['guard_sha256']
                or hashlib.sha256(Path(__file__).read_bytes()).hexdigest() != binding['offline_sha256']
                or sitecustomize.verify_active.__code__.co_filename != str(expected)
                or not sitecustomize.verify_active(root)):
            raise RuntimeError('Invalid inherited mutation offline boundary')
        return
    with _lock:
        if not _installed:
            # SDK user-agent headers lazily ask stdlib for OS/CPU metadata.
            # Linux may use `uname -p`, Windows `ver`. Prepare that stdlib cache
            # before the application guard; never permit app subprocesses.
            platform.platform()
            sys.addaudithook(_audit)
            _installed = True


def _audit(event, args):
    global _blocked
    if event == "socket.connect":
        # Windows asyncio needs stdlib socketpair for its self-pipe. Permit
        # only that exact stdlib frame connecting its own ephemeral listener.
        # Ordinary loopback connections, including Ollama, remain forbidden.
        frame = sys._getframe(1)
        if _stdlib_self_pipe_connect(args, frame):
            return
    if event in {
        "socket.connect",
        "socket.getaddrinfo",
        "subprocess.Popen",
        "os.system",
    }:
        with _lock:
            _blocked += 1
        frame = sys._getframe(1)
        locations = []
        for _ in range(12):
            if frame is None:
                break
            locations.append(f"{frame.f_code.co_filename}:{frame.f_lineno}:{frame.f_code.co_name}")
            frame = frame.f_back
        # No event arguments: URLs, subprocess args and credentials stay private.
        with _lock:
            _blocked_records.append({"event": event, "test": os.getenv("PYTEST_CURRENT_TEST", "bootstrap"),
                                     "stack": locations})
        print("Offline blocked:", event, "test:", os.getenv("PYTEST_CURRENT_TEST", "bootstrap"),
              "stack:", " <- ".join(locations), file=sys.stderr)
        raise RuntimeError(f"Offline prototype forbids {event}")


def blocked_attempts():
    return _blocked


def blocked_details():
    return list(_blocked_records)
