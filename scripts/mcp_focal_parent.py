"""Trusted hosted parent; future use only. Never execute child output on host."""

import base64
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import time
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


def sha(data):
    return hashlib.sha256(data).hexdigest()


FILE = "tests/mcp240/test_tool_binding_contracts.py"
NODES = [
    FILE + "::test_validate_empty_registry_denies_external_resolution_without_fetching",
    FILE + "::test_business_model_uses_json_serialization_before_selected_call",
]


def dispatch_proof(row, marker, origins, generated_sha):
    from mcp_focal_catalogue import PILOT_IDS

    identity = row["current_id"]
    if identity not in PILOT_IDS:
        raise RuntimeError("unapproved JSON proof")
    name = identity.rpartition(".")[2]
    stem = name.rpartition("_")[0]
    reference = row["historical_reference_only"]
    if reference == "agentic_systems._mcp.x__validate__mutmut_21":
        node, family = NODES[0], "x__validate__mutmut"
    elif reference in {
        "agentic_systems._mcp.xǁ_Clientǁtool__mutmut_" + suffix
        for suffix in ("87", "88", "89")
    }:
        node, family = NODES[1], "xǁ_Clientǁtool__mutmut"
    else:
        raise RuntimeError("unexpected reference")
    if (
        marker != identity
        or identity != "agentic_systems._mcp." + name
        or stem != family
        or not re.fullmatch(re.escape(family) + r"_[1-9][0-9]*", name)
        or not re.fullmatch(r"[0-9a-f]{64}", generated_sha or "")
    ):
        raise RuntimeError("active identity mismatch")
    hashes = json.loads((ROOT / "quality/mcp-mutmut-source-hashes.json").read_bytes())
    expected = {
        "node": node,
        "marker": identity,
        "target": name,
        "original": family + "_orig",
        "source": "/opt/project/mutants/src/agentic_systems/_mcp.py",
        "sha256": generated_sha,
        "trampoline_sha256": hashes["python_files"]["mutation/trampoline.py"],
    }
    if origins != [expected]:
        raise RuntimeError("active dispatch provenance mismatch")
    return node


def junit(
    encoded, raw, phase, *, origins=None, generated_sha=None, row=None, marker=None
):
    if type(raw) is not int or raw not in (0, 1):
        raise RuntimeError("infra exit")
    data = base64.b64decode(encoded, validate=True)
    if len(data) > 4194304 or b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise RuntimeError("XML denied")
    root = ET.fromstring(data)
    cases = root.findall(".//testcase")
    if not cases or any(
        c.find("error") is not None or c.find("skipped") is not None for c in cases
    ):
        raise RuntimeError("setup/skip")
    names = [c.attrib["name"] for c in cases]
    expected = [n.split("::")[1] for n in NODES]
    failures = [c for c in cases if c.find("failure") is not None]
    if phase == "clean" and (raw != 0 or names != expected or failures):
        raise RuntimeError("baseline")
    if phase == "forced":
        trace = "\n".join(c.find("failure").text or "" for c in failures)
        if (
            raw != 1
            or names != expected[:1]
            or len(failures) != 1
            or "mutmut.core.MutmutProgrammaticFailException:" not in trace
            or f'File "/opt/project/mutants/{FILE}", line ' not in trace
            or trace.count('/mutmut/mutation/trampoline.py", line ') != 2
            or "in _trampoline_wrapper" not in trace
            or "in trampoline" not in trace
        ):
            raise RuntimeError("forced proof")
        hashes = json.loads(
            (ROOT / "quality/mcp-mutmut-source-hashes.json").read_bytes()
        )
        expected_origin = {
            "node": NODES[0],
            "original": "x__validate__mutmut_orig",
            "source": "/opt/project/mutants/src/agentic_systems/_mcp.py",
            "sha256": generated_sha,
            "trampoline_sha256": hashes["python_files"]["mutation/trampoline.py"],
        }
        if not generated_sha or origins != [expected_origin]:
            raise RuntimeError("forced dispatch provenance mismatch")
    if phase == "mutant":
        node = dispatch_proof(row, marker, origins, generated_sha)
        suites = root.findall("testsuite")
        if (
            root.tag != "testsuites"
            or len(suites) != 1
            or suites[0].findall("testcase") != cases
            or len(cases) != 1
            or names != [node.split("::")[1]]
            or cases[0].get("classname") != FILE[:-3].replace("/", ".")
            or len(root.findall(".//failure")) != len(failures)
            or len(failures) != raw
            or root.findall(".//error")
            or root.findall(".//skipped")
            or any(
                suites[0].get(k) != str(v)
                for k, v in {
                    "tests": 1,
                    "errors": 0,
                    "failures": raw,
                    "skipped": 0,
                }.items()
            )
        ):
            raise RuntimeError("case mismatch")
    return {
        "raw_exit": raw,
        "names": names,
        "failures": len(failures),
        "XML_sha256": sha(data),
        **({"forced_origin": origins} if phase == "forced" else {}),
        **({"marker": marker, "dispatch_origin": origins} if phase == "mutant" else {}),
    }


def claim(path, identity):
    ledger = json.loads(path.read_text())
    from mcp_focal_catalogue import PILOT_IDS

    prior = ledger["attempted"]
    if (
        identity not in PILOT_IDS
        or identity in prior
        or len(prior) >= 3
        or prior + [identity] != list(PILOT_IDS[:len(prior) + 1])
    ):
        raise RuntimeError("retry/cap")
    ledger["attempted"].append(identity)
    with path.open("w") as stream:
        json.dump(ledger, stream)
        stream.flush()
        os.fsync(stream.fileno())


def run(name, image, action, current_id=None):
    from mcp_isolation_prepare import validate_container, bounded_start, cleanup

    request = {
        "action": action,
        "nonce": secrets.token_hex(32),
        "current_id": current_id,
    }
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
            "--memory=1536m",
            "--memory-swap=1536m",
            "--pids-limit=32",
            "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777",
            "--env=HOME=/tmp",
            "--env=PYTHONUTF8=1",
            image,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        timeout=20,
    )
    try:
        item = json.loads(
            subprocess.check_output(["docker", "inspect", name], timeout=10)
        )[0]
        validate_container(item)
        return bounded_start(name, request)
    finally:
        cleanup(name)


def image(context, base, cfg, generated=None, selection=None):
    from mcp_isolation_prepare import verify_member

    own = context / ("generated" if generated else "generator")
    own.mkdir()
    project = own / "project"
    policy = own / "policy"
    policy.mkdir()
    sources, fixture_delta = {}, []
    for name, digest in {**cfg["source107"], **cfg["focal_test_files"]}.items():
        verify_member(ROOT, name, digest)
        data = (ROOT / name).read_bytes()
        if generated and name == "src/agentic_systems/_mcp.py":
            data = generated
        if generated and name == FILE:
            old = cfg["source107"]["src/agentic_systems/_mcp.py"].encode()
            if data.count(old) != 1:
                raise RuntimeError("fixture origin binding ambiguous")
            data = data.replace(old, sha(generated).encode())
            fixture_delta.append(
                {
                    "file": name,
                    "before": digest,
                    "after": sha(data),
                    "change": "source SHA literal ONLY",
                }
            )
        target = project / "mutants" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        if name.startswith("src/"):
            sources[name[4:]] = sha(data)
            original = project / name
            original.parent.mkdir(parents=True, exist_ok=True)
            original.write_bytes((ROOT / name).read_bytes())
    for name, digest in cfg["focal_helper_files"].items():
        verify_member(ROOT, name, digest)
        basename = {
            "mcp-mutmut-source-hashes.json": "tool-hashes.json",
            "mcp-focal4-reference.json": "reference4.json",
        }.get(Path(name).name, Path(name).name)
        (policy / basename).write_bytes((ROOT / name).read_bytes())
    (policy / "source-binding.json").write_text(
        json.dumps(
            {
                "sdk_root": "/opt/project/mutants/src",
                "sources": sources,
                "generation": generated is None,
            }
        )
    )
    (policy / "selected4.json").write_text(
        json.dumps({"selected4": selection or [], "tests": NODES})
    )
    (project / "pyproject.toml").write_text(
        '[tool.mutmut]\npaths_to_mutate=["src/agentic_systems/_mcp.py"]\nmutants_dir="mutants"\nmutate_only_covered_lines=false\npytest_add_cli_args=["--noconftest","-p","no:cacheprovider","-o","pythonpath=","--junitxml=/tmp/result.xml"]\n'
    )
    (own / "Dockerfile").write_text(
        f'FROM {base}\nCOPY project /opt/project\nCOPY policy /opt/policy\nUSER 65532:65532\nENTRYPOINT ["python","-I","-B","/opt/policy/mcp_focal_worker.py"]\n'
    )
    tag = base + ("-generated" if generated else "-generator")
    subprocess.run(
        ["docker", "build", "--network=none", "-t", tag, str(own)],
        check=True,
        stdout=subprocess.DEVNULL,
        timeout=60,
    )
    return tag, sources, fixture_delta


def sequence(context, base, cfg, label, pilot=False, previous=None):
    from mcp_focal_catalogue import PILOT_IDS, json_rows, match_four

    name = "mcp-preflight-" + label
    gen_image, _, _ = image(context, base, cfg)
    generated = run(name, gen_image, "generate")
    if (
        generated.get("status") != "GENERATION_ONLY"
        or generated.get("SDK_imports") != 0
    ):
        raise RuntimeError("generation proof")
    data = base64.b64decode(generated["generated_base64"], validate=True)
    if len(data) > 16 * 1048576 or sha(data) != generated["generated_sha256"]:
        raise RuntimeError("generation bytes")
    refs = json.loads((ROOT / "quality/mcp-focal4-reference.json").read_text())
    selected = match_four(
        generated["candidate_rows"],
        refs,
        cfg["source107"]["src/agentic_systems/_mcp.py"],
    )
    allowed = json_rows(selected)
    if selected != generated["selected4"]:
        raise RuntimeError("selection mismatch")
    bindings = {
        "binding_sha256": sha(
            (ROOT / "quality/mcp-isolation-binding.json").read_bytes()
        ),
        "lock_sha256": cfg["requirements_lock_sha256"],
        "OCI": cfg["base_image"],
        "source107": cfg["source107"],
        "helper_files": cfg["focal_helper_files"],
        "test_files": cfg["focal_test_files"],
    }
    if pilot:
        from mcp_focal_approval import preflight_binding

        # Compare the full preflight binding with the two verified controller
        # hash changes reversed. Keep the current identity in the pilot receipt.
        expected_previous = dict(bindings, binding_sha256=preflight_binding())
    if pilot and (
        not previous
        or previous["generated_sha256"] != sha(data)
        or previous["bindings"] != expected_previous
        or previous["selected4"] != selected
        or previous.get("pilot_ids") != list(PILOT_IDS)
    ):
        raise RuntimeError("approved preflight identity changed")
    worker_image, sources, changes = image(context, base, cfg, data, selected)
    controls = {}
    xml_records = []

    def retain(phase, result):
        xml_records.append(
            {
                "phase": phase,
                "raw_exit": result["raw_exit"],
                "xml_base64": result["xml_base64"],
                "marker": result.get("marker"),
                "forced_origin": result.get("forced_origin"),
                "dispatch_origin": result.get("dispatch_origin"),
            }
        )
        (Path(os.environ["RUNNER_TEMP"]) / "junit-records.json").write_text(
            json.dumps(xml_records)
        )

    for phase in ("clean", "forced"):
        result = run(name, worker_image, phase)
        retain(phase, result)
        if phase == "clean" and result.get("marker") != "":
            raise RuntimeError("clean marker mismatch")
        if phase == "forced" and result.get("marker") != "fail":
            raise RuntimeError("forced marker mismatch")
        controls[phase] = junit(
            result["xml_base64"],
            result["raw_exit"],
            phase,
            origins=result.get("forced_origin"),
            generated_sha=sha(data),
        )
    created_epoch = time.time()
    receipt = {
        "status": "PREFLIGHT_COMPLETE_NOT_PILOT_APPROVAL",
        "commit": os.environ["GITHUB_SHA"],
        "created_epoch": created_epoch,
        "expires_epoch": created_epoch + 21600,
        "selected4": selected,
        "pilot_ids": list(PILOT_IDS),
        "generated_sha256": sha(data),
        "source107": sources,
        "bindings": bindings,
        "fixture_preview_delta": changes,
        "controls": controls,
        "attempts": [],
    }
    if pilot:
        if time.time() >= previous["expires_epoch"]:
            raise RuntimeError("expired before first attempt")
        ledger = Path(os.environ["RUNNER_TEMP"]) / "mcp-focal-ledger.json"
        with ledger.open("x") as stream:
            json.dump({"attempted": []}, stream)
        for selected_row in allowed:
            if time.time() >= previous["expires_epoch"]:
                raise RuntimeError("expired before JSON attempt")
            identity = selected_row["current_id"]
            claim(
                ledger, identity
            )  # BEFORE Docker create, including failures/timeouts.
            result = run(name, worker_image, "mutant", identity)
            retain(identity, result)
            receipt["attempts"].append(
                {
                    "id": identity,
                    **junit(
                        result["xml_base64"],
                        result["raw_exit"],
                        "mutant",
                        origins=result.get("dispatch_origin"),
                        generated_sha=sha(data),
                        row=selected_row,
                        marker=result.get("marker"),
                    ),
                    "score": "NONE",
                }
            )
            (Path(os.environ["RUNNER_TEMP"]) / "partial-receipt.json").write_text(
                json.dumps(receipt)
            )
        if [row["id"] for row in receipt["attempts"]] != list(PILOT_IDS):
            raise RuntimeError("incomplete JSON attempts")
        receipt["status"] = "THREE_JSON_RAW_RESULTS_NEED_REVIEW_NOT_RELEASE"
    return receipt
