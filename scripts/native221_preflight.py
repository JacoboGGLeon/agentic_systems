"""Bounded, one-shot native221 gate for the reviewed temporary branch."""

import base64
import secrets
import sys
import xml.etree.ElementTree as ET
import hashlib
import json
import os
from pathlib import Path
import re
import selectors
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def verify_member(root, name, digest):
    parts = name.split("/")
    if (
        any(p in ("", ".", "..", ".git") or p.startswith(".env") for p in parts)
        or ":" in name
        or "\\" in name
    ):
        raise SystemExit("BLOCKED: unsafe input path")
    path = root.joinpath(*parts)
    if (
        any(p.is_symlink() for p in [path, *path.parents])
        or not path.is_file()
        or hashlib.sha256(path.read_bytes()).hexdigest() != digest
    ):
        raise SystemExit("BLOCKED: missing/link/hash-drift input")


def validate_lock(text, pins):
    logical_text = text.replace("\\\n", " ")
    for line in logical_text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not re.fullmatch(
            r"\s*[A-Za-z0-9][A-Za-z0-9_.-]*==[A-Za-z0-9.+!-]+(?:\s+--hash=sha256:[a-f0-9]{64})+\s*",
            line,
        ):
            raise SystemExit(
                "BLOCKED: only exact hashed requirements, no directives/URLs/extras/markers"
            )
    for package_name, version in pins.items():
        if not re.search(
            r"^" + re.escape(package_name + "==" + version) + r"\s+--hash=",
            logical_text,
            re.MULTILINE,
        ):
            raise SystemExit("BLOCKED: exact pins absent from lock")


def validate_container(item):
    host = item["HostConfig"]
    valid = (
        host["NetworkMode"] == "none"
        and not host["Privileged"]
        and host["ReadonlyRootfs"]
        and "ALL" in host["CapDrop"]
        and not host["CapAdd"]
        and not host["Binds"]
        and not host["Devices"]
        and not host["PidMode"]
        and not host.get("DeviceRequests")
        and item["Config"]["User"] == "65532:65532"
        and all(
            m["Type"] == "tmpfs" and m["Destination"] == "/tmp" for m in item["Mounts"]
        )
        and "no-new-privileges:true" in host["SecurityOpt"]
    )
    if not valid:
        raise SystemExit("BLOCKED: trusted-parent inspect rejected container")


def cleanup(name):
    if not re.fullmatch(r"native221-preflight-\d+-\d+", name):
        raise SystemExit("BLOCKED: cleanup identity is not an owned run container")
    ids = (
        subprocess.check_output(
            ["docker", "container", "ls", "-aq", "--filter", f"name=^/{name}$"],
            timeout=10,
        )
        .decode()
        .split()
    )
    if ids:
        subprocess.run(["docker", "rm", "-f", name], check=True, timeout=20)
    after = subprocess.check_output(
        ["docker", "container", "ls", "-aq", "--filter", f"name=^/{name}$"], timeout=10
    ).strip()
    if after:
        raise SystemExit("INFRA: owned container remains")


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate field")
    return result


def reject_constant(value):
    raise ValueError("non-finite constant")


def reject_failure(result, raw, request):
    from native221_diagnostics import validated

    if raw == 0:
        if "failure" in result:
            raise RuntimeError("failure envelope with success exit")
        return
    if (
        raw != 86
        or set(result) != {"phase", "nonce", "failure"}
        or result["phase"] != request["phase"]
        or result["nonce"] != request["nonce"]
    ):
        raise RuntimeError("invalid failure envelope")
    diagnosis = validated(result["failure"])
    record = dict(
        scope="NATIVE221_PREFLIGHT_FAILURE",
        commit=os.environ["GITHUB_SHA"],
        phase=request["phase"],
        exit_code=86,
        diagnosis=diagnosis,
        mutants_executed=0
        if request["phase"] in ("baseline", "catalogue", "clean", "forced")
        else None,
        phase_only=True,
    )
    with (Path(os.environ["RUNNER_TEMP"]) / "native221-diagnostic.json").open(
        "x"
    ) as output:
        json.dump(record, output, sort_keys=True)
    print("Isolated diagnostic", json.dumps(diagnosis, sort_keys=True), flush=True)
    raise RuntimeError("isolated preflight failed, exit 86")


def bounded_start(name, request):
    process = subprocess.Popen(
        ["docker", "start", "-a", "-i", name],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    output = bytearray()
    selector = selectors.DefaultSelector()
    selector.register(process.stdout, selectors.EVENT_READ)
    selector.register(process.stderr, selectors.EVENT_READ)
    diagnostic_bytes = 0
    deadline = time.monotonic() + 240
    try:
        process.stdin.write(json.dumps(request).encode())
        process.stdin.close()
        while selector.get_map():
            if time.monotonic() >= deadline:
                raise RuntimeError("OS preflight TTL exceeded")
            for key, _ in selector.select(0.2):
                data = os.read(key.fd, 4096)
                if not data:
                    selector.unregister(key.fileobj)
                    continue
                if key.fileobj is process.stderr:
                    diagnostic_bytes += len(data)
                    if diagnostic_bytes > 65536:
                        raise RuntimeError("diagnostic limit exceeded")
                    continue
                output.extend(data)
                if len(output) > 8 * 1048576:
                    raise RuntimeError("OS preflight output limit exceeded")
        raw = process.wait(timeout=5)
        if raw not in (0, 86) or (raw == 86 and len(output) > 4096):
            raise RuntimeError(f"isolated {request['phase']} rejected, exit {raw}")
        state = json.loads(
            subprocess.check_output(["docker", "inspect", name], timeout=10)
        )[0]["State"]
        if state["Running"] or state["ExitCode"] != raw or state.get("OOMKilled"):
            raise RuntimeError("OS preflight container failed")
        # Never relay untrusted bytes or search for JSON embedded in noisy output.
        sizes = f"stdout_bytes={len(output)} stderr_bytes={diagnostic_bytes}"
        print(f"isolated response {sizes} exit={raw}", flush=True)
        try:
            result = json.loads(
                output.decode("utf-8"),
                object_pairs_hook=unique_object,
                parse_constant=reject_constant,
            )
        except (ValueError, RecursionError):
            raise RuntimeError(f"invalid isolated JSON envelope {sizes}") from None
        if not isinstance(result, dict):
            raise RuntimeError("expected one isolated JSON object")
        if (
            result.get("nonce") != request["nonce"]
            or result.get("phase") != request["phase"]
        ):
            raise RuntimeError("worker envelope identity mismatch")
        reject_failure(result, raw, request)
        return result
    finally:
        selector.close()
        if process.poll() is None:
            process.kill()
            process.wait(timeout=5)
        process.stdout.close()
        process.stderr.close()


PARENT = "df92de592f6df48b4422eee464c4059d564cf45f"
PRIOR_ROOT = "38bda230d39ef8196f0078cf1a10192a5bfbe395"
TOOLS_FOCUS = "02abb2a315601cfe3e695ae92b9a1ab9f9d4c146"
FIRST_FOCUS = "a7c87753fc36a19bfa8be5294d2eb03655cc5f04"
PREFLIGHT = "ae4f81ad2b3cfccb76b814efbffc13b00f3a1efc"
DIAGNOSTICS = "47c9af2ff174e260c4f3047e5eeb8e786466f763"
FIRST = "1d577ac1192c62b43bef1a702d1d816b079c41e8"
BASE = "d78980791afb77f860815b0683c346d24f5a2bbc"
IMAGE = "python:3.14.8-slim-bookworm@sha256:ddec44f5ab04dd68aaee83d7dc9831c964a4bb9e950c89960e60760373fbf54f"
LOCK = "quality/native221-linux.lock"
REFERENCE = "quality/native221-reference.json"
TESTS = "tests/current/native221/"
MODS = ("_tools", "_context", "_doctor")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify_inputs():
    if sys.version_info[:3] != (3, 14, 8) or sys.implementation.name != "cpython":
        raise RuntimeError("exact CPython 3.14.8 required")

    def git(*args):
        return (
            subprocess.check_output(["git", *args], cwd=ROOT, timeout=20)
            .decode()
            .strip()
        )

    if (
        git("rev-parse", "HEAD") != os.environ["GITHUB_SHA"]
        or git("show", "-s", "--format=%P", "HEAD") != PARENT
        or git("show", "-s", "--format=%P", PARENT) != PRIOR_ROOT
        or git("show", "-s", "--format=%P", PRIOR_ROOT) != TOOLS_FOCUS
        or git("show", "-s", "--format=%P", TOOLS_FOCUS) != FIRST_FOCUS
        or git("show", "-s", "--format=%P", FIRST_FOCUS) != PREFLIGHT
        or git("show", "-s", "--format=%P", PREFLIGHT) != DIAGNOSTICS
        or git("show", "-s", "--format=%P", DIAGNOSTICS) != FIRST
        or git("show", "-s", "--format=%P", FIRST) != BASE
        or set(git("diff", "--name-only", PARENT, "HEAD").splitlines())
        != {
            ".github/workflows/native221-catalogue.yml",
            "quality/native221-bindings.json",
            "quality/native221-context.json",
            "scripts/native221_campaign.py",
            "scripts/native221_probe.py",
            "scripts/native221_preflight.py",
            "scripts/test_native221_preflight.py",
            "tests/current/native221/test_context_memory_semantic_contracts.py",
            "scripts/test_native221_campaign.py",
        }
        or git("diff", "--name-only", BASE, "HEAD", "--", "src", "pyproject.toml")
    ):
        raise RuntimeError("unreviewed source revision")
    if set(git("diff", "--name-only", BASE, "HEAD", "--", "tests").splitlines()) != {
        "tests/current/native221/test_native_adaptation_contracts.py",
        "tests/current/native221/test_native_skill_metadata_contracts.py",
        "tests/current/native221/test_doctor_dependency_contracts.py",
        "tests/current/native221/test_context_memory_semantic_contracts.py",
    }:
        raise RuntimeError("unreviewed tests")
    manifest = json.loads((ROOT / "quality/native221-bindings.json").read_bytes())
    for path, h in manifest.items():
        verify_member(ROOT, path, h)
    for prefix, count in [("src/", 105), (TESTS, 6)]:
        paths = {p for p in manifest if p.startswith(prefix)}
        if len(paths) != count or paths != set(
            git("ls-files", prefix + "*.py").splitlines()
        ):
            raise RuntimeError("input inventory drift")
    refs = json.loads((ROOT / REFERENCE).read_bytes())
    if set(refs["source_files"]) != {
        f"src/agentic_systems/{m}.py" for m in MODS
    } or any(
        manifest[k] != v["current_sha256"] for k, v in refs["source_files"].items()
    ):
        raise RuntimeError("reference source mismatch")
    validate_lock(
        (ROOT / LOCK).read_text(),
        {
            "mutmut": "3.10.0",
            "pytest": "9.2.0",
            "jsonschema": "4.26.0",
            "urllib3": "2.8.1",
        },
    )
    return manifest


def build(
    root, tag, manifest, *, requirements=None, project_tests=None, extra_files=None
):
    wheels = root / "wheels"
    wheels.mkdir()
    (root / "requirements.txt").write_bytes(
        (ROOT / LOCK).read_bytes() if requirements is None else requirements
    )
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-m",
            "pip",
            "--isolated",
            "download",
            "--disable-pip-version-check",
            "--no-cache-dir",
            "--require-hashes",
            "--only-binary=:all:",
            "--dest",
            str(wheels),
            "-r",
            str(root / "requirements.txt"),
        ],
        check=True,
        timeout=240,
    )
    if len(list(wheels.glob("*.whl"))) != 63:
        raise RuntimeError("wheel set incomplete")
    policy = root / "policy"
    policy.mkdir()
    sources = {}
    for path, h in manifest.items():
        if path.startswith("src/") or (
            path.startswith(TESTS) if project_tests is None else path in project_tests
        ):
            target = policy / "project" / path
            if path.startswith("src/"):
                sources[path[4:]] = h
        elif path in (
            "scripts/native221_diagnostics.py",
            "scripts/native221_guard.py",
            "scripts/native221_worker.py",
            "scripts/native221_os.py",
            "scripts/native221_offline.py",
            "quality/native221-mutmut.json",
            "scripts/native221_probe.py",
            "quality/native221-context.json",
        ) and (extra_files is None or not path.startswith("quality/")):
            target = policy / Path(path).name
        else:
            continue
        target.parent.mkdir(exist_ok=True, parents=True)
        payload = (ROOT / path).read_bytes()
        if sha(payload) != h:
            raise RuntimeError("build input drift")
        target.write_bytes(payload)
    if extra_files is not None:
        for filename, data in extra_files.items():
            if not re.fullmatch(r"[a-z0-9_-]+[.](py|json)", filename):
                raise ValueError("unexpected policy filename")
            with (policy / filename).open("xb") as stream:
                stream.write(data)
    for phase in ("baseline", "catalogue"):
        (policy / (phase + ".json")).write_text(
            json.dumps(
                dict(
                    sdk_root="/opt/project/src",
                    sources=sources,
                    generation=phase == "catalogue",
                )
            )
        )
    if extra_files is not None:
        project = (ROOT / "pyproject.toml").read_bytes()
        if sha(project) != manifest["pyproject.toml"]:
            raise RuntimeError("project input drift")
        (policy / "project/pyproject.toml").write_bytes(project)
    else:
        (policy / "project/pyproject.toml").write_text(
            '[tool.mutmut]\nsource_paths=["src/agentic_systems"]\nmutate_only_covered_lines=false\n'
        )
    entry = "general221_worker" if extra_files is not None else "native221_worker"
    (root / "Dockerfile").write_text(f"""FROM {IMAGE}
COPY wheels /wheels
COPY requirements.txt /requirements.txt
RUN python -m pip install --no-index --require-hashes --find-links=/wheels -r /requirements.txt && python -m pip check
COPY policy /opt
USER 65532:65532
ENTRYPOINT ["python","-I","-B","/opt/{entry}.py"]
""")
    subprocess.run(
        ["docker", "build", "--network=none", "-t", tag, str(root)],
        check=True,
        timeout=240,
    )


def isolated(name, phase, *, identity=None, module=None):
    request = {"phase": phase, "nonce": secrets.token_hex(32)}
    if module is not None:
        if phase != "catalogue" or module not in (
            "_configuration",
            "_contracts",
            "_results",
        ):
            raise ValueError("invalid catalogue module")
        request["module"] = module
    if identity is not None:
        if phase not in ("clean", "forced", "mutant"):
            raise ValueError("invalid execution phase")
        request["identity"] = identity
    elif phase not in ("baseline", "catalogue"):
        raise ValueError("no execution phase")
    try:
        subprocess.run(
            [
                "docker",
                "create",
                "-i",
                "--name",
                name,
                "--network=none",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges:true",
                "--read-only",
                "--user=65532:65532",
                "--cpus=1",
                "--memory=768m",
                "--memory-swap=768m",
                "--pids-limit=32",
                "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777",
                "--env=HOME=/tmp",
                "--env=PYTHONUTF8=1",
                name if identity is None else name + "-bound",
            ],
            check=True,
            timeout=20,
        )
        item = json.loads(
            subprocess.check_output(["docker", "inspect", name], timeout=10)
        )[0]
        validate_container(item)
        result = bounded_start(name, request)
        if result["guard_events"] != 0 or (
            phase == "catalogue" and result["sdk_modules"] != 0
        ):
            raise RuntimeError("guard rejected")
        return result
    finally:
        cleanup(name)


def baseline_digest(response):
    data = base64.b64decode(response["xml"], validate=True)
    if len(data) > 1048576 or b"<!" in data:
        raise ValueError("unsafe XML")
    cases = ET.fromstring(data).findall(".//testcase")
    if (
        len(cases) != 104
        or len({(c.attrib["classname"], c.attrib["name"]) for c in cases}) != 104
        or any(
            any(c.find(k) is not None for k in ("error", "failure", "skipped"))
            for c in cases
        )
    ):
        raise ValueError("native baseline did not pass")
    return sha(data)


def main():
    name = f"native221-preflight-{os.environ['GITHUB_RUN_ID']}-{os.environ['GITHUB_RUN_ATTEMPT']}"
    if not re.fullmatch(r"native221-preflight-\d+-1", name):
        raise RuntimeError("retry or invalid run")
    if sys.argv[1:] == ["--cleanup"]:
        cleanup(name)
        return
    if (
        sys.argv[1:] != ["--campaign"]
        or os.environ.get("APPROVED_PARENT") != PARENT
        or os.environ["GITHUB_EVENT_NAME"] != "push"
        or os.environ["GITHUB_REF"] != "refs/heads/tmp/native221-catalogue"
        or os.environ["GITHUB_REPOSITORY"] != "JacoboGGLeon/agentic_systems"
    ):
        raise RuntimeError("unapproved invocation")
    manifest = verify_inputs()
    from native221_catalogue import match

    with tempfile.TemporaryDirectory() as folder:
        build(Path(folder), name, manifest)
    response = isolated(name, "baseline")
    if response.get("offline_profile") != "urllib3-2.8.1-offline-no-ipv6-probe":
        raise RuntimeError("offline profile mismatch")
    baseline = baseline_digest(response)
    nodes = sorted(
        c.attrib["classname"].split(".")[-1] + "::" + c.attrib["name"]
        for c in ET.fromstring(base64.b64decode(response["xml"])).findall(".//testcase")
    )
    if (
        sha("\n".join(nodes).encode())
        != "36a43570d2e9279a9b79b7d3542884a2bac7656d66775d5fc0f417713c3b189b"
    ):
        raise RuntimeError("baseline node identity drift")
    print("Baseline 104 passed. Starting syntax inventory only.", flush=True)
    result = isolated(name, "catalogue")
    rows = result["rows"]
    if (
        set(result["generated_hashes"]) != set(MODS)
        or len(rows) != len({r["id"] for r in rows})
        or not rows
    ):
        raise RuntimeError("invalid catalogue")
    if any(
        not re.fullmatch(
            r"agentic_systems\.(?:_context|_doctor|_tools)\.x[\wǁ]+__mutmut_\d+",
            r["id"],
        )
        for r in rows
    ):
        raise RuntimeError("unexpected function")
    if any(
        not re.fullmatch("[a-f0-9]{64}", h) for h in result["generated_hashes"].values()
    ):
        raise RuntimeError("unexpected generated hash")
    mapped = match(rows, json.loads((ROOT / REFERENCE).read_bytes()))
    if len(mapped) != 222 or len({r["historical_id"] for r in mapped}) != 222:
        raise RuntimeError("incomplete reconciliation")
    selected = [r["current_id"] for r in mapped if r["current_id"]]
    if len(selected) != len(set(selected)):
        raise RuntimeError("duplicate match")
    receipt = dict(
        scope="NATIVE221_CATALOGUE_ONLY",
        commit=os.environ["GITHUB_SHA"],
        baseline=BASE,
        image=IMAGE,
        manifest=manifest,
        baseline_xml_sha256=baseline,
        offline_profile=response["offline_profile"],
        passed=104,
        generated_hashes=result["generated_hashes"],
        guard_events=0,
        inventory={r["id"]: sha(r["diff"].encode()) for r in rows},
        references=mapped,
        unique_matches=len(selected),
        pending=222 - len(selected),
        mutants_executed=0,
        execution_authorized=False,
    )
    with (Path(os.environ["RUNNER_TEMP"]) / "native221-report.json").open(
        "x"
    ) as output:
        json.dump(receipt, output, sort_keys=True)
    print(
        f"222 historical references, {len(selected)} unique matches, {222 - len(selected)} pending, zero mutations executed"
    )

    from native221_campaign import campaign

    campaign(name, receipt, result["payload"], nodes, isolated)


if __name__ == "__main__":
    main()
