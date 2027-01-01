"""Trusted dependency preparation; no SDK test, generation or mutant entrypoint."""

import argparse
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
    if not re.fullmatch(r"mcp-preflight-\d+-\d+", name):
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


def bounded_start(name, request=None):
    process = subprocess.Popen(
        ["docker", "start", "-a"] + (["-i"] if request else []) + [name],
        stdin=subprocess.PIPE if request else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if request:
        process.stdin.write(json.dumps(request).encode())
        process.stdin.close()
    output = bytearray()
    selector = selectors.DefaultSelector()
    selector.register(process.stdout, selectors.EVENT_READ)
    selector.register(process.stderr, selectors.EVENT_READ)
    diagnostic_bytes = 0
    deadline = time.monotonic() + (180 if request else 60)
    try:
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
                if len(output) > (32 * 1048576 if request else 65536):
                    raise RuntimeError("OS preflight output limit exceeded")
        raw = process.wait(timeout=5)
        if raw not in ((0, 1) if request else (0,)):
            reason = {81:"bootstrap",82:"guard",83:"generation",84:"offline import",
                      85:"pytest execution",86:"guard bootstrap",87:"postcheck",91:"network socket",
                      92:"network/DNS",93:"process or native loader",94:"private file",95:"other guard",
                      137:"killed"}.get(raw,"unexpected exit")
            raise RuntimeError(f"isolated launch failed, code={raw}, stage={reason}")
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
        if request:
            if result.get("nonce") != request["nonce"] or raw != result.get(
                "raw_exit", 0
            ):
                raise RuntimeError("worker envelope identity/raw mismatch")
            return result
        if result["status"] != "OS_PREFLIGHT_ONLY":
            raise RuntimeError("OS preflight receipt rejected")
        print(
            json.dumps(
                {
                    "status": "PREFLIGHT_ONLY_NOT_PILOT_ELIGIBILITY",
                    "container_exit": 0,
                    "checkout_sha": os.environ["GITHUB_SHA"],
                }
            )
        )
    finally:
        selector.close()
        if process.poll() is None:
            process.kill()
            process.wait(timeout=5)
        process.stdout.close()
        process.stderr.close()


def binding():
    cfg = json.loads((ROOT / "quality/mcp-isolation-binding.json").read_text())
    if cfg["status"] != "INPUTS_REVIEWED":
        raise SystemExit("BLOCKED: inputs/enabling code require review")
    if not re.fullmatch(
        r"python:3\.14\.8-slim(?:-[a-z0-9]+)?@sha256:[a-f0-9]{64}",
        cfg["base_image"] or "",
    ):
        raise SystemExit("BLOCKED: immutable official Python image digest required")
    if (
        cfg["pins"] != {"mutmut": "3.10.0", "mcp": "1.30.0", "jsonschema": "4.26.0"}
        or len(cfg["source107"]) != 107
    ):
        raise SystemExit("BLOCKED: tool/source bindings missing")
    head = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    if head != os.environ.get("GITHUB_SHA"):
        raise SystemExit("BLOCKED: checkout differs from workflow SHA")
    for name, digest in {
        **cfg["source107"],
        **cfg["focal_test_files"],
        **cfg["focal_helper_files"],
        **cfg["parent_files"],
        cfg["requirements_lock"]: cfg["requirements_lock_sha256"],
    }.items():
        verify_member(ROOT, name, digest)
    return cfg


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--cleanup", action="store_true")
    parser.add_argument("--pilot", action="store_true")
    args = parser.parse_args()
    label = f"{os.environ['GITHUB_RUN_ID']}-{os.environ['GITHUB_RUN_ATTEMPT']}"
    if not re.fullmatch(r"\d+-\d+", label):
        raise SystemExit("Invalid owned identity")
    container_name = "mcp-preflight-" + label
    if args.cleanup:
        cleanup(container_name)
        return
    cfg = binding()
    if not args.prepare and not args.pilot:
        return
    previous = None
    if args.pilot:
        from mcp_focal_approval import previous_receipt, confirm_uploaded_claim

        previous = previous_receipt()
        confirm_uploaded_claim()
        reservation = json.loads(
            (Path(os.environ["RUNNER_TEMP"]) / "mcp-focal-claim.json").read_text()
        )
        if (
            not cfg["pilot_enabled"]
            or reservation.get("reserved_ids") != ['agentic_systems._context.x__encode__mutmut_11', 'agentic_systems._context.x__encode__mutmut_12', 'agentic_systems._context.x__encode__mutmut_3', 'agentic_systems._context.x__encode__mutmut_4', 'agentic_systems._context.x__encode__mutmut_6', 'agentic_systems._context.x__encode__mutmut_7', 'agentic_systems._context.x__encode__mutmut_8', 'agentic_systems._context.x__scope_context__mutmut_13', 'agentic_systems._context.x__scope_context__mutmut_51', 'agentic_systems._context.xǁContextǁ__init____mutmut_14', 'agentic_systems._context.xǁContextǁ__init____mutmut_15', 'agentic_systems._context.xǁContextǁ__init____mutmut_16', 'agentic_systems._context.xǁContextǁ__init____mutmut_17', 'agentic_systems._context.xǁContextǁ__init____mutmut_4', 'agentic_systems._context.xǁContextǁ__init____mutmut_42', 'agentic_systems._context.xǁContextǁ__init____mutmut_43', 'agentic_systems._context.xǁContextǁ__init____mutmut_5', 'agentic_systems._context.xǁContextǁ__init____mutmut_51', 'agentic_systems._context.xǁContextǁ__init____mutmut_52', 'agentic_systems._context.xǁContextǁ__init____mutmut_6', 'agentic_systems._context.xǁContextǁ__init____mutmut_7', 'agentic_systems._context.xǁMemoryǁ__init____mutmut_1', 'agentic_systems._context.xǁMemoryǁ__init____mutmut_10', 'agentic_systems._context.xǁMemoryǁ__init____mutmut_14', 'agentic_systems._context.xǁMemoryǁ__init____mutmut_5', 'agentic_systems._context.xǁMemoryǁ__init____mutmut_6', 'agentic_systems._context.xǁMemoryǁ__init____mutmut_7', 'agentic_systems._context.xǁMemoryǁ__init____mutmut_8', 'agentic_systems._context.xǁMemoryǁ__init____mutmut_9', 'agentic_systems._context.xǁMemoryǁ_snapshot__mutmut_2', 'agentic_systems._context.xǁMemoryǁ_view_in__mutmut_11', 'agentic_systems._context.xǁMemoryǁ_view_in__mutmut_5', 'agentic_systems._context.xǁMemoryǁ_view_in__mutmut_6', 'agentic_systems._context.xǁMemoryǁremember__mutmut_13', 'agentic_systems._context.xǁMemoryǁremember__mutmut_14', 'agentic_systems._context.xǁMemoryǁremember__mutmut_15', 'agentic_systems._context.xǁMemoryǁremember__mutmut_19', 'agentic_systems._context.xǁMemoryǁremember__mutmut_20', 'agentic_systems._context.xǁMemoryǁremember__mutmut_23', 'agentic_systems._context.xǁMemoryǁremember__mutmut_24', 'agentic_systems._context.xǁMemoryǁremember__mutmut_27', 'agentic_systems._context.xǁMemoryǁremember__mutmut_28', 'agentic_systems._context.xǁMemoryǁremember__mutmut_30', 'agentic_systems._context.xǁMemoryǁremember__mutmut_31', 'agentic_systems._context.xǁMemoryǁremember__mutmut_32', 'agentic_systems._context.xǁMemoryǁremember__mutmut_33', 'agentic_systems._context.xǁMemoryǁremember__mutmut_34', 'agentic_systems._context.xǁMemoryǁremember__mutmut_6', 'agentic_systems._context.xǁMemoryǁremember__mutmut_7', 'agentic_systems._context.xǁMemoryǁremember__mutmut_8', 'agentic_systems._context.xǁMemoryǁremember__mutmut_9', 'agentic_systems._doctor.x__probe__mutmut_24', 'agentic_systems._doctor.x__probe__mutmut_68', 'agentic_systems._doctor.x__probe__mutmut_71', 'agentic_systems._doctor.x__probe__mutmut_72', 'agentic_systems._doctor.x__probe__mutmut_76', 'agentic_systems._doctor.x__probe__mutmut_77', 'agentic_systems._doctor.x__probe__mutmut_81', 'agentic_systems._doctor.x__probe__mutmut_83', 'agentic_systems._doctor.x__requirements__mutmut_15', 'agentic_systems._doctor.x__requirements__mutmut_16', 'agentic_systems._doctor.x__requirements__mutmut_20', 'agentic_systems._doctor.x__requirements__mutmut_21', 'agentic_systems._doctor.x__requirements__mutmut_22', 'agentic_systems._doctor.x__requirements__mutmut_23', 'agentic_systems._doctor.x__requirements__mutmut_26', 'agentic_systems._doctor.x__requirements__mutmut_41', 'agentic_systems._doctor.x__requirements__mutmut_42', 'agentic_systems._doctor.x__requirements__mutmut_52', 'agentic_systems._doctor.x__requirements__mutmut_54', 'agentic_systems._doctor.x__requirements__mutmut_63', 'agentic_systems._doctor.x__requirements__mutmut_64', 'agentic_systems._doctor.x__requirements__mutmut_73', 'agentic_systems._doctor.x__requirements__mutmut_8', 'agentic_systems._tools.x_load_skill__mutmut_17', 'agentic_systems._tools.x_load_skill__mutmut_18', 'agentic_systems._tools.x_load_skill__mutmut_19', 'agentic_systems._tools.x_load_skill__mutmut_2', 'agentic_systems._tools.x_load_skill__mutmut_20', 'agentic_systems._tools.x_load_skill__mutmut_3', 'agentic_systems._tools.x_load_skill__mutmut_31', 'agentic_systems._tools.x_load_skill__mutmut_4', 'agentic_systems._tools.x_load_skill__mutmut_70', 'agentic_systems._tools.x_load_skill__mutmut_71', 'agentic_systems._tools.x_load_skill__mutmut_72', 'agentic_systems._tools.x_load_skill__mutmut_75', 'agentic_systems._tools.x_load_skill__mutmut_76', 'agentic_systems._tools.x_load_skill__mutmut_77', 'agentic_systems._tools.x_skill__mutmut_1', 'agentic_systems._tools.x_skill__mutmut_10', 'agentic_systems._tools.x_skill__mutmut_15', 'agentic_systems._tools.x_skill__mutmut_16', 'agentic_systems._tools.x_skill__mutmut_17', 'agentic_systems._tools.x_skill__mutmut_18', 'agentic_systems._tools.x_skill__mutmut_21', 'agentic_systems._tools.x_skill__mutmut_26', 'agentic_systems._tools.x_skill__mutmut_27', 'agentic_systems._tools.x_skill__mutmut_28', 'agentic_systems._tools.x_skill__mutmut_29', 'agentic_systems._tools.x_skill__mutmut_3', 'agentic_systems._tools.x_skill__mutmut_33', 'agentic_systems._tools.x_skill__mutmut_7', 'agentic_systems._tools.x_skill__mutmut_8', 'agentic_systems._tools.x_skill__mutmut_9', 'agentic_systems._tools.x_tool__mutmut_25', 'agentic_systems._tools.x_tool__mutmut_26', 'agentic_systems._tools.x_tool__mutmut_27', 'agentic_systems._tools.x_tool__mutmut_28', 'agentic_systems._tools.x_tool__mutmut_30', 'agentic_systems._tools.x_tool__mutmut_37', 'agentic_systems._tools.x_tool__mutmut_38', 'agentic_systems._tools.x_tool__mutmut_39', 'agentic_systems._tools.x_tool__mutmut_40', 'agentic_systems._tools.x_tool__mutmut_5', 'agentic_systems._tools.x_tool__mutmut_54', 'agentic_systems._tools.x_tool__mutmut_55', 'agentic_systems._tools.x_tool__mutmut_56', 'agentic_systems._tools.x_tool__mutmut_57', 'agentic_systems._tools.x_tool__mutmut_58', 'agentic_systems._tools.x_tool__mutmut_6', 'agentic_systems._tools.x_tool__mutmut_7', 'agentic_systems._tools.x_tool__mutmut_8', 'agentic_systems._tools.xǁ_Skillǁ_to_engine__mutmut_10', 'agentic_systems._tools.xǁ_Skillǁ_to_engine__mutmut_11', 'agentic_systems._tools.xǁ_Skillǁ_to_engine__mutmut_12', 'agentic_systems._tools.xǁ_Skillǁ_to_engine__mutmut_13', 'agentic_systems._tools.xǁ_Skillǁ_to_engine__mutmut_14', 'agentic_systems._tools.xǁ_Skillǁ_to_engine__mutmut_3', 'agentic_systems._tools.xǁ_Skillǁ_to_engine__mutmut_4', 'agentic_systems._tools.xǁ_Skillǁ_to_engine__mutmut_5', 'agentic_systems._tools.xǁ_Skillǁ_to_engine__mutmut_6', 'agentic_systems._tools.xǁ_Skillǁ_to_engine__mutmut_9', 'agentic_systems._tools.xǁ_Skillǁinspect__mutmut_1', 'agentic_systems._tools.xǁ_Skillǁinspect__mutmut_11', 'agentic_systems._tools.xǁ_Skillǁinspect__mutmut_12', 'agentic_systems._tools.xǁ_Skillǁinspect__mutmut_13', 'agentic_systems._tools.xǁ_Skillǁinspect__mutmut_2', 'agentic_systems._tools.xǁ_Skillǁinspect__mutmut_3', 'agentic_systems._tools.xǁ_Skillǁinspect__mutmut_4', 'agentic_systems._tools.xǁ_Toolǁ__call____mutmut_13', 'agentic_systems._tools.xǁ_Toolǁ__call____mutmut_14', 'agentic_systems._tools.xǁ_Toolǁ__call____mutmut_17', 'agentic_systems._tools.xǁ_Toolǁ__call____mutmut_19', 'agentic_systems._tools.xǁ_Toolǁ__call____mutmut_21', 'agentic_systems._tools.xǁ_Toolǁ__call____mutmut_22', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_36', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_43', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_44', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_45', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_46', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_52', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_53', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_54', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_55', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_58', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_59', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_67', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_70', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_73', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_76', 'agentic_systems._tools.xǁ_Toolǁinspect__mutmut_3', 'agentic_systems._tools.xǁ_Toolǁinspect__mutmut_4', 'agentic_systems._tools.xǁ_Toolǁinspect__mutmut_5', 'agentic_systems._tools.xǁ_Toolǁinspect__mutmut_6', 'agentic_systems._tools.xǁ_Toolǁinspect__mutmut_7', 'agentic_systems._tools.xǁ_Toolǁrun__mutmut_5']
            or reservation.get("reserved_attempts") != 166
            or reservation.get("attempt") != "1"
            or previous.get("pilot_ids") != reservation["reserved_ids"]
            or not time.time() < reservation["expires_epoch"]
            or os.environ.get("GITHUB_JOB") != "pilot"
            or reservation["run_id"] != os.environ["GITHUB_RUN_ID"]
            or reservation["commit"] != os.environ["GITHUB_SHA"]
            or reservation["approved_preflight_sha256"]
            != os.environ["APPROVED_PREFLIGHT_SHA"]
        ):
            raise SystemExit("BLOCKED: separate uploaded budget claim absent")
    with tempfile.TemporaryDirectory(prefix="mcp-preflight-") as own:
        context = Path(own)
        (context / "wheels").mkdir()
        lock = ROOT / cfg["requirements_lock"]
        text = lock.read_text()
        validate_lock(text, cfg["pins"])
        subprocess.run(
            [
                "python3",
                "-m",
                "pip",
                "download",
                "--require-hashes",
                "--only-binary=:all:",
                "--python-version",
                "3.14.8",
                "--implementation",
                "cp",
                "--abi",
                "cp314",
                "--dest",
                str(context / "wheels"),
                "-r",
                str(lock),
            ],
            check=True,
            timeout=240,
        )
        (context / "requirements.txt").write_bytes(lock.read_bytes())
        (context / "preflight.py").write_bytes(
            (ROOT / "scripts/mcp_os_preflight.py").read_bytes()
        )
        (context / "Dockerfile").write_text(f"""FROM {cfg["base_image"]}
COPY wheels /wheels
COPY requirements.txt /requirements.txt
RUN python -m pip install --no-index --require-hashes --find-links=/wheels -r /requirements.txt && python -m pip check && rm -rf /wheels
COPY preflight.py /preflight.py
USER 65532:65532
ENTRYPOINT ["python", "-I", "-B", "/preflight.py"]
""")
        image = "mcp-preflight:" + label
        subprocess.run(
            ["docker", "build", "--network=none", "-t", image, own],
            check=True,
            timeout=240,
        )
        subprocess.run(
            [
                "docker",
                "create",
                "--name",
                container_name,
                "--network=none",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges:true",
                "--read-only",
                "--user=65532:65532",
                "--cpus=1",
                "--memory=768m",
                "--memory-swap=768m",
                "--pids-limit=32",
                "--ulimit",
                "fsize=1048576:1048576",
                "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=32m,mode=1777",
                "--env=HOME=/tmp",
                "--env=PYTHONUTF8=1",
                image,
            ],
            check=True,
            timeout=20,
        )
        try:
            item = json.loads(
                subprocess.check_output(
                    ["docker", "inspect", container_name], timeout=10
                )
            )[0]
            validate_container(item)
            bounded_start(container_name)
        finally:
            cleanup(container_name)
        from mcp_focal_parent import sequence

        receipt = sequence(
            context, image, cfg, label, pilot=args.pilot, previous=previous
        )
        (Path(os.environ["RUNNER_TEMP"]) / "receipt.json").write_text(
            json.dumps(receipt, indent=2)
        )
        if args.pilot:
            raise SystemExit(2)  # Diagnostic completion, never a green mutation gate.


if __name__ == "__main__":
    main()
