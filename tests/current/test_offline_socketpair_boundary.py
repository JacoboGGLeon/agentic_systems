"""Only captured stdlib self-pipe frames may connect to their own listener."""
import asyncio
import importlib.util
from pathlib import Path
import socket
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load_guard():
    spec = importlib.util.spec_from_file_location('isolated_socketpair_guard', ROOT / 'tutorials/_offline.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_real_stdlib_socketpair_and_asyncio_self_pipe():
    first, second = socket.socketpair()
    first.close()
    second.close()
    loop = asyncio.new_event_loop()
    loop.close()


@pytest.mark.parametrize('change', ['caller', 'socket', 'address', 'port', 'listener'])
def test_self_pipe_permission_requires_exact_code_socket_and_bound_address(change):
    guard = load_guard()
    assert guard._SOCKETPAIR_CODES
    client = object()
    listener = SimpleNamespace(getsockname=lambda: ('127.0.0.1', 49152))
    frame = SimpleNamespace(f_code=next(iter(guard._SOCKETPAIR_CODES)), f_locals={'lsock': listener, 'csock': client})
    args = [client, ('127.0.0.1', 49152)]
    assert guard._stdlib_self_pipe_connect(args, frame)
    if change == 'caller':
        frame.f_code = (lambda: None).__code__
    if change == 'socket':
        args[0] = object()
    if change == 'address':
        args[1] = ('192.0.2.1', 49152)
    if change == 'port':
        args[1] = ('127.0.0.1', 49153)
    if change == 'listener':
        frame.f_locals['lsock'] = None
    assert not guard._stdlib_self_pipe_connect(args, frame)


def test_ordinary_loopback_is_still_blocked_before_any_socket_operation():
    guard = load_guard()
    with pytest.raises(RuntimeError, match='socket.connect'):
        guard._audit('socket.connect', (object(), ('127.0.0.1', 49152)))
    assert guard.blocked_attempts() == 1
