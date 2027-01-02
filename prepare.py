"""Prepare a single clean, offline worker on a GitHub Ubuntu runner."""

import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import selectors
import subprocess
import sys
import tempfile
import time


ROOT = Path(__file__).resolve().parent
BASE = "python:3.14.8-slim-bookworm@sha256:ddec44f5ab04dd68aaee83d7dc9831c964a4bb9e950c89960e60760373fbf54f"
LOCK = "a384f03bac8ec3e85cd132d628c1639cf150dacb4f0e1f8bcf0b4de248963f72"
ENTRY = ["/opt/venv/bin/python", "-I", "-B", "/opt/project/trial.py"]
TMP = "rw,noexec,nosuid,nodev,size=128m,mode=1777"


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def command(*args, timeout=15):
    return subprocess.check_output(args, cwd=ROOT, stdin=subprocess.DEVNULL, timeout=timeout)


def stage(project, context):
    commit = os.environ["GITHUB_SHA"]
    require(re.fullmatch("[0-9a-f]{40}", commit) and
            command("git", "rev-parse", "HEAD").decode().strip() == commit, "wrong commit")
    wanted = {"worker.py", "selection.json", "pyproject.toml", "lock.txt", "prepare.py"}
    optional = {"tutorials/_offline.py", "examples/mcp_tokyo/example.py",
                "examples/checked_composition/example.py", "examples/common_graph/example.py"}
    tree = command("git", "ls-tree", "-rz", commit, "--", "src", "tests", *sorted(wanted | optional))
    for entry in tree.rstrip(b"\0").split(b"\0"):
        meta, path = entry.decode().split("\t", 1)
        mode, kind, oid = meta.split()
        parts = path.split("/")
        require(kind == "blob" and mode in ("100644", "100755") and
                (path in wanted or path in optional or parts[0] in ("src", "tests")) and
                all(p not in ("", ".", "..", ".git") and not p.startswith(".env")
                    for p in parts), "unsafe project input")
        source = ROOT / path
        require(not any(p.is_symlink() for p in (source, *source.parents)) and
                source.is_file(), "linked or absent input")
        data = source.read_bytes()
        # Match the checked-out bytes against the exact Git blob, including newlines.
        header = f"blob {len(data)}\0".encode()
        require(hashlib.sha1(header + data, usedforsecurity=False).hexdigest() == oid,
                "checkout differs from committed bytes")
        wanted.discard(path)
        if path == "prepare.py":
            continue
        if path == "lock.txt":
            require(hashlib.sha256(data).hexdigest() == LOCK, "unexpected lock")
            target = context / path
        else:
            target = project / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        target.chmod(0o444)
    require(not wanted and all((project / d).is_dir() for d in ("src", "tests")),
            "incomplete project")


def build(context, image):
    command(sys.executable, "-I", "-B", "-m", "pip", "--isolated",
            "--disable-pip-version-check", "download", "--require-hashes",
            "--only-binary=:all:", "--python-version", "3.14.8", "--implementation", "cp",
            "--abi", "cp314", "--dest", context / "wheels", "-r", context / "lock.txt",
            timeout=240)
    (context / "Dockerfile").write_text(f"""FROM {BASE}
COPY wheels /wheels
COPY lock.txt /lock.txt
RUN python -I -m venv /opt/venv && /opt/venv/bin/python -I -m pip install --no-index --require-hashes --only-binary=:all: --find-links=/wheels -r /lock.txt && /opt/venv/bin/python -I -m pip check
WORKDIR /opt/project
USER 65532:65532
ENTRYPOINT {json.dumps(ENTRY)}
""")
    command("docker", "build", "--network=none", "--quiet", "-t", image, context, timeout=240)


def inspect_container(name):
    return json.loads(command("docker", "container", "inspect", name))[0]


def validate(item, project):
    host, cfg = item["HostConfig"], item["Config"]
    mounts = item["Mounts"]
    require(item["State"]["Status"] == "created" and cfg["Entrypoint"] == ENTRY
            and not cfg["Cmd"] and cfg["User"] == "65532:65532"
            and cfg["WorkingDir"] == "/opt/project"
            and host["NetworkMode"] == "none" and host["ReadonlyRootfs"]
            and "ALL" in host["CapDrop"] and "no-new-privileges:true" in host["SecurityOpt"]
            and not any(host.get(k) for k in ("Privileged", "CapAdd", "Devices", "Binds",
                                              "DeviceRequests", "PidMode"))
            and host["Tmpfs"] == {"/tmp": TMP} and host["PidsLimit"] == 32
            and host["Memory"] == host["MemorySwap"] == 1536 * 1024**2
            and host["NanoCpus"] == 1_000_000_000, "unexpected isolation")
    binds = [m for m in mounts if m["Type"] == "bind"]
    require(len(binds) == 1 and binds[0]["Source"] == str(project)
            and binds[0]["Destination"] == "/opt/project" and not binds[0]["RW"]
            and all(m["Type"] == "bind" or (m["Type"] == "tmpfs" and
                    m["Destination"] == "/tmp") for m in mounts), "unexpected mount")


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def reject(value):
    raise ValueError("nonfinite JSON")


class WorkerDeadline(TimeoutError):
    pass


def start(name):
    data = bytearray()
    diagnostics = 0
    deadline = time.monotonic() + 90
    with subprocess.Popen(["docker", "start", "-a", name], stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
        try:
            with selectors.DefaultSelector() as sel:
                for stream in (proc.stdout, proc.stderr):
                    sel.register(stream, selectors.EVENT_READ)
                while sel.get_map():
                    if time.monotonic() >= deadline:
                        raise WorkerDeadline("worker timeout")
                    for key, _ in sel.select(0.25):
                        block = os.read(key.fd, 16384)
                        if not block:
                            sel.unregister(key.fileobj)
                        elif key.fileobj is proc.stderr:
                            diagnostics += len(block)
                            require(diagnostics <= 65536, "diagnostic limit")
                        else:
                            data.extend(block)
                            require(len(data) <= 12_000_000, "result limit")
            try:
                code = proc.wait(timeout=max(0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired as exc:
                raise WorkerDeadline("worker timeout") from exc
        finally:
            if proc.poll() is None:
                proc.kill()
    state = inspect_container(name)["State"]
    require(state["Status"] == "exited" and state["ExitCode"] == code and code in (0, 1, 2)
            and not state["OOMKilled"] and not state["Error"],
            f"isolated worker failed (exit {code}, stderr bytes {diagnostics})")
    try:
        obj = json.loads(data.decode("utf-8"), object_pairs_hook=unique, parse_constant=reject)
        require(isinstance(obj, dict), "expected JSON object")
        json.dumps(obj, allow_nan=False)
    except (ValueError, RecursionError):
        raise RuntimeError("invalid worker JSON") from None
    return data, code


def main(output):
    require(os.environ["GITHUB_RUN_ATTEMPT"] == "1", "no reruns")
    require(not output.exists() and not output.is_symlink() and output.parent.is_dir(),
            "new output path required")
    os.umask(0o022)
    name = "clean240-" + secrets.token_hex(16)
    image = name + ":local"
    with tempfile.TemporaryDirectory() as folder:
        project, context = Path(folder) / "project", Path(folder) / "build"
        context.mkdir()
        stage(project, context)
        build(context, image)
        try:
            command("docker", "create", "--name", name, "--pull=never", "--network=none",
                    "--cap-drop=ALL", "--security-opt=no-new-privileges:true", "--read-only",
                    "--user=65532:65532", "--cpus=1", "--memory=1536m", "--memory-swap=1536m",
                    "--pids-limit=32", "--ulimit=fsize=12582912:12582912", "--log-driver=none",
                    "--tmpfs=/tmp:" + TMP, "--env=HOME=/tmp", "--env=PYTHONUTF8=1",
                    "--mount", f"type=bind,src={project},dst=/opt/project,readonly", image)
            validate(inspect_container(name), project)
            result, code = start(name)
        finally:
            try:
                query = ("docker", "container", "ls", "-aq", "--filter", f"name=^/{name}$")
                if command(*query).strip():
                    command("docker", "rm", "-f", name, timeout=25)
                require(not command(*query).strip(), "owned container remains")
            finally:
                command("docker", "image", "rm", image, timeout=30)
    with output.open("xb") as stream:
        stream.write(result)
    return code


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: prepare.py NEW_OUTPUT_JSON")
    raise SystemExit(main(Path(sys.argv[1])))
