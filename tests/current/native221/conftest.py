"""No physical connections during native contract checks."""

import socket
import sys

import pytest


@pytest.fixture(autouse=True)
def deny_physical(monkeypatch):
    attempts = []

    def deny(*args, **kwargs):
        attempts.append(True)
        raise AssertionError("No physical network in semantic guard tests")

    original_connect = socket.socket.connect
    pair_codes = {
        fn.__code__
        for fn in (socket.socketpair, getattr(socket, "_fallback_socketpair", None))
        if getattr(fn, "__code__", None) is not None
        and fn.__globals__ is socket.__dict__
    }

    def connect(own, address):
        frame = sys._getframe(1)
        if (
            frame.f_code in pair_codes
            and frame.f_globals is socket.__dict__
            and frame.f_locals.get("csock") is own
            and (frame.f_locals.get("addr"), frame.f_locals.get("port")) == address
        ):
            return original_connect(own, address)  # Exact stdlib self-pipe IPC only.
        return deny()

    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", deny)
    monkeypatch.setattr(socket, "getaddrinfo", deny)
    yield
    assert attempts == []
