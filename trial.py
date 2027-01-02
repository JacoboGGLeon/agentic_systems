"""One fixed node and one isolated import, with the SDK files read-only."""
import base64
import importlib.abc
import importlib.util
from importlib.metadata import version
import json
import linecache
import os
from pathlib import Path
import socket
import sys
import threading

ROOT = Path('/opt/project')
sys.path.insert(0, str(ROOT))
from worker import offline  # noqa: E402
from patch240 import reconstruct, require, sha  # noqa: E402


def run():
    request = json.loads((ROOT / 'attempt.json').read_bytes())
    mode, case = request['mode'], request['case']
    require(mode in ('clean', 'forced', 'variant'), 'mode')
    source = ROOT / case['module']
    raw = source.read_bytes()
    changed, first, function = reconstruct(case, raw)
    node = case['node']
    test = ROOT / node.split('::')[0]
    require(sha(test.read_bytes()) == case['test_sha256'], 'test')
    package = '.'.join(Path(case['module']).with_suffix('').parts[1:])
    require(package not in sys.modules and version('urllib3') == '2.8.1', 'import')
    sys.addaudithook(offline)
    ipv6 = socket.has_ipv6
    try:
        socket.has_ipv6 = False
        from urllib3.util.connection import HAS_IPV6
        require(not HAS_IPV6, 'offline')
    finally:
        socket.has_ipv6 = ipv6
    sys.path[:0] = [str(ROOT / 'src'), str(test.parent)]
    import pytest

    code = changed if mode == 'variant' else raw.decode()
    # All selected tool edits are inside its nested decorator.
    if package == 'agentic_systems._tools' and function == 'tool':
        require(first == 150 and case['lines'][0] in (152,154,155), 'decorator drift')
        first, function = 151, 'decorate'
    marker = sha(code.encode())
    loaded = []
    filename = str(source)

    class Loader(importlib.abc.MetaPathFinder, importlib.abc.Loader):
        def find_spec(self, fullname, path=None, target=None):
            if fullname == package:
                return importlib.util.spec_from_file_location(fullname, filename, loader=self)

        def exec_module(self, module):
            require(module.__name__ == package and not loaded, 'reload')
            loaded.append(marker)
            linecache.cache[filename] = (len(code), None, code.splitlines(True), filename)
            exec(compile(code, filename, 'exec', dont_inherit=True), module.__dict__)

    sys.meta_path.insert(0, Loader())
    observations = []
    force = 'FORCED_DISPATCH_240_' + case['mutant_ast']
    calls = []

    class DispatchControl(BaseException):
        pass

    class Observer:
        def pytest_collection_finish(self, session):
            require([i.nodeid for i in session.items] == [node], 'collection')

        @pytest.hookimpl(wrapper=True, tryfirst=True)
        def pytest_runtest_protocol(self, item):
            require(item.nodeid == node and not observations, 'node')
            active = True
            lines = set()

            def trace(frame, event, arg):
                c = frame.f_code
                if (not active or c.co_filename != filename or c.co_name != function
                        or c.co_firstlineno != first or frame.f_globals.get('__name__') != package):
                    return None
                if event == 'call':
                    calls.append(1)
                    if mode == 'forced':
                        raise DispatchControl(force)
                elif event == 'line':
                    lines.add(frame.f_lineno)
                return trace

            require(sys.gettrace() is None and threading.gettrace() is None, 'observer')
            threading.settrace(trace)
            sys.settrace(trace)
            try:
                return (yield)
            finally:
                active = False
                intact = threading.gettrace() is trace and (mode == 'forced' or sys.gettrace() is trace)
                sys.settrace(None)
                threading.settrace(None)
                observations.append(dict(node=node, hits=len(calls), lines=sorted(lines), intact=intact))

    xml = Path('/tmp/result.xml')
    rc = pytest.main(['-q', '-p', 'no:cacheprovider', '--color=no', '--tb=short',
                      '--junitxml=' + str(xml), '-o', 'junit_logging=no', '--rootdir=' + str(ROOT), node],
                     plugins=[Observer()])
    data = xml.read_bytes() if xml.exists() and xml.stat().st_size <= 512000 else b''
    return dict(id=case['id'], node=node, mode=mode, raw_exit=int(rc), marker=marker,
                loaded=loaded, observations=observations, xml_sha256=sha(data),
                xml_base64=base64.b64encode(data).decode('ascii'))


if __name__ == '__main__':
    saved = os.dup(1)
    with open(os.devnull, 'wb') as sink:
        os.dup2(sink.fileno(), 1)
        os.dup2(sink.fileno(), 2)
    try:
        result = run()
    except BaseException as exc:
        result = dict(error=type(exc).__name__)
    with os.fdopen(saved, 'wb') as out:
        out.write(json.dumps(result, ensure_ascii=True).encode())
