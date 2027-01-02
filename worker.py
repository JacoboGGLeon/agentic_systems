"""Read-only clean pytest preflight. No mutation library or variant execution."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import xml.etree.ElementTree as ET

ROOT = Path("/opt/project")
PROFILE = "urllib3-2.8.1-offline-no-ipv6-probe"
LIMIT = 8 * 1024 * 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(value):
    if not value:
        raise ValueError("preflight contract")


def selection():
    raw = (ROOT / "selection.json").read_bytes()
    rows = json.loads(raw)
    ids, files, mapping = set(), {}, {}
    for row in rows:
        node, module = row["node"], row["module"]
        file, sep, name = node.partition("::")
        require(sep and name.startswith("test_") and "\0" not in node)
        require(re.fullmatch(r"tests/(?:\w+/)*test_\w+\.py", file))
        require(re.fullmatch(r"src/agentic_systems/_\w+\.py", module))
        require(row["id"] not in ids)
        ids.add(row["id"])
        if file not in files:
            files[file] = digest((ROOT / file).read_bytes().replace(b"\r\n", b"\n"))
        require(files[file] == row["test_sha256"] and (ROOT / module).is_file())
        mapping.setdefault(node, set()).add(module)
    require(mapping)
    return digest(raw), mapping


def offline(event, args):
    if event == "socket.__new__" and args[1] != socket.AF_UNIX:
        raise PermissionError("network disabled")
    if event in {"socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr",
                 "socket.getnameinfo", "socket.connect", "socket.bind"}:
        raise PermissionError("network disabled")


def child(file, tmp):
    from importlib.metadata import version

    os.chdir(ROOT)
    _, mapping = selection()
    nodes = sorted(n for n in mapping if n.partition("::")[0] == file)
    require(nodes and version("urllib3") == "2.8.1")
    sys.addaudithook(offline)
    ipv6 = socket.has_ipv6
    try:
        socket.has_ipv6 = False
        from urllib3.util.connection import HAS_IPV6
        require(HAS_IPV6 is False)
    finally:
        socket.has_ipv6 = ipv6
    sys.path[:0] = [str(ROOT / "src"), str((ROOT / file).parent), str(ROOT)]
    import pytest

    traces = {}
    targets = {str(ROOT / m): m for node in nodes for m in mapping[node]}

    class Observer:
        def pytest_collection_finish(self, session):
            require(sorted(i.nodeid for i in session.items) == nodes)

        @pytest.hookimpl(wrapper=True, tryfirst=True)
        def pytest_runtest_protocol(self, item):
            node = item.nodeid
            require(node in nodes and node not in traces)
            hits = {m: set() for m in mapping[node]}
            active = True

            def trace(frame, event, arg):
                if not active:
                    return None
                module = targets.get(frame.f_code.co_filename)
                if module not in hits:
                    return None
                if event == "line" and frame.f_lineno > 0:
                    hits[module].add(frame.f_lineno)
                return trace

            require(sys.gettrace() is None and threading.gettrace() is None)
            threading.settrace(trace)
            sys.settrace(trace)
            try:
                return (yield)
            finally:
                active = False
                valid = sys.gettrace() is trace and threading.gettrace() is trace
                sys.settrace(None)
                threading.settrace(None)
                require(valid)
                traces[node] = {m: sorted(lines) for m, lines in hits.items()}

    rc = pytest.main(["-q", "-p", "no:cacheprovider", "--color=no", "--tb=no",
                      "--junitxml=" + str(tmp / "result.xml"), "-o", "junit_logging=no",
                      "--rootdir=" + str(ROOT), *nodes], plugins=[Observer()])
    require(set(traces) == set(nodes))
    (tmp / "trace.json").write_text(json.dumps(traces))
    return int(rc)


def run():
    sha, mapping = selection()
    deadline = time.monotonic() + 1800
    groups, results = [], []
    output = dict(status="INCOMPLETE", selection_sha256=sha, profile=PROFILE,
                  results=results, groups=groups)
    files = sorted({n.partition("::")[0] for n in mapping})
    remaining = 4 * 1024 * 1024
    for group, file in enumerate(files):
        nodes = sorted(n for n in mapping if n.partition("::")[0] == file)
        code, xml, statuses, traces = 125, b"", {}, {}
        with tempfile.TemporaryDirectory(dir="/tmp") as directory:
            tmp = Path(directory)
            env = dict(HOME=directory, TMPDIR=directory, PATH="/opt/venv/bin:/usr/bin:/bin",
                       PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", LANG="C.UTF-8", LC_ALL="C.UTF-8")
            try:
                timeout = min(120, deadline - time.monotonic())
                if timeout <= 0:
                    raise TimeoutError
                code = subprocess.run([sys.executable, "-I", "-B", __file__, file, directory],
                                      cwd=ROOT, env=env, timeout=timeout, stdin=subprocess.DEVNULL,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
                with (tmp / "result.xml").open("rb") as stream:
                    data = stream.read(remaining + 1)
                require(len(data) <= remaining and b"<!DOCTYPE" not in data and b"<!ENTITY" not in data)
                root = ET.fromstring(data)
                xml = data
                remaining -= len(xml)
                candidate = json.loads((tmp / "trace.json").read_bytes())
                require(sorted(candidate) == nodes)
                parsed = {}
                for case in root.iter("testcase"):
                    node = case.attrib["classname"].replace(".", "/") + ".py::" + case.attrib["name"]
                    require(node in nodes and node not in parsed)
                    parsed[node] = next((s for k, s in (("error", "ERROR"), ("failure", "FAIL"),
                                        ("skipped", "SKIP")) if case.find(k) is not None), "PASS")
                require(sorted(parsed) == nodes and code in (0, 1))
                statuses, traces = parsed, candidate
            except (subprocess.TimeoutExpired, TimeoutError):
                code = 124
            except (OSError, ValueError, KeyError, ET.ParseError):
                pass
        groups.append(dict(group=group, file=file, raw_exit=code, xml_sha256=digest(xml),
                           xml_base64=base64.b64encode(xml).decode("ascii")))
        results.extend(dict(node=n, group=group, status=statuses.get(n, "MISSING"),
                            lines=traces.get(n, {})) for n in nodes)
    if all(g["raw_exit"] == 0 for g in groups) and all(r["status"] == "PASS" for r in results):
        output["status"] = "CLEAN"
    return output


if __name__ == "__main__":
    if len(sys.argv) == 3:
        sys.exit(child(sys.argv[1], Path(sys.argv[2])))
    try:
        require(len(sys.argv) == 1)
        report = run()
        encoded = json.dumps(report, separators=(",", ":"), allow_nan=False)
        require(len(encoded) < LIMIT)
    except Exception:
        print('{"status":"INVALID","groups":[],"results":[]}')
        sys.exit(2)
    print(encoded)
    sys.exit(0 if report["status"] == "CLEAN" else 1)
