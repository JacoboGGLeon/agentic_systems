"""Mutation infrastructure cannot turn an environment flag into process permission."""
import importlib.util
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('mutation_boundary', ROOT / 'scripts/mutation_offline/sitecustomize.py')
boundary = importlib.util.module_from_spec(spec)
spec.loader.exec_module(boundary)


def test_only_exact_owned_worker_command_is_permitted():
    python = str(Path(sys.executable).resolve())
    worker = [python, '-m', 'mutmut.workers.spawn_worker']
    assert boundary.permitted_process(python, worker)
    assert boundary.permitted_process(None, subprocess.list2cmdline(worker))
    for command in (worker + ['extra'], [python, '-c', 'import os; os.system("echo bad")'], [python, '-m', 'pytest'], ['other-python', *worker[1:]], subprocess.list2cmdline(worker) + ' & extra'):
        assert not boundary.permitted_process(None, command)


def test_multiprocessing_command_cannot_embed_arbitrary_code():
    python = str(Path(sys.executable).resolve())
    command = [python, '-c', 'from multiprocessing.spawn import spawn_main; spawn_main(parent_pid=12, pipe_handle=34)', '--multiprocessing-fork']
    assert boundary.permitted_process(python, command)
    command[2] += '; print("unapproved")'
    assert not boundary.permitted_process(python, command)


def test_uninstalled_guard_cannot_claim_an_active_proof(tmp_path):
    assert not boundary.verify_active(tmp_path)


def test_spoofed_environment_fails_closed_before_normal_hook(monkeypatch, tmp_path):
    spec = importlib.util.spec_from_file_location('offline_adapter_test', ROOT / 'tutorials/_offline.py')
    offline = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(offline)
    monkeypatch.setenv('MUTATION_OFFLINE_ROOT', str(tmp_path))
    monkeypatch.setitem(sys.modules, 'sitecustomize', SimpleNamespace(__file__=str(tmp_path / 'fake.py'), verify_active=lambda root: True))
    with pytest.raises((OSError, ValueError, RuntimeError)):
        offline.enforce_offline()
    assert not offline._installed


def test_normal_offline_path_still_installs_existing_hook(monkeypatch):
    spec = importlib.util.spec_from_file_location('offline_normal_test', ROOT / 'tutorials/_offline.py')
    offline = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(offline)
    installed = []
    monkeypatch.delenv('MUTATION_OFFLINE_ROOT', raising=False)
    monkeypatch.setattr(offline.platform, 'platform', lambda: 'synthetic')
    monkeypatch.setattr(sys, 'addaudithook', installed.append)
    offline.enforce_offline()
    assert installed == [offline._audit]
    assert offline._installed
