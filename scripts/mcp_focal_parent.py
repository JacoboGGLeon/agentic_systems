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


def configure(module, refs):
    global MODULE, SOURCE, NODES, FILE, FORCED
    MODULE = module
    SOURCE = "src/agentic_systems/" + module + ".py"
    NODES = refs[module]["nodes"]
    FILE = NODES[0].split("::")[0]
    FORCED = refs[module]["forced"]


def dispatch_proof(row, marker, origins, generated_sha):
    from mcp_focal_catalogue import PILOT_IDS

    identity = row["current_id"]
    if identity not in PILOT_IDS:
        raise RuntimeError("unapproved native proof")
    name = identity.rpartition(".")[2]
    stem = name.rpartition("_")[0]
    from mcp_focal_catalogue import NODE_BY_ID
    if row["historical_reference_only"] != identity:
        raise RuntimeError("unexpected reference")
    node = NODE_BY_ID[identity]
    family = identity.split(".")[-1].rsplit("_",1)[0]
    if (
        marker != identity
        or identity != "agentic_systems." + MODULE + "." + name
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
        "source": "/opt/project/mutants/" + SOURCE,
        "sha256": generated_sha,
        "trampoline_sha256": hashes["python_files"]["mutation/trampoline.py"],
    }
    if origins == []:
        return node  # XML still validated; no attribution without a verified origin.
    if not isinstance(origins,list) or len(origins)!=1 or not isinstance(origins[0],dict):
        raise RuntimeError("invalid origin array")
    item = origins[0]
    hits = item.get("hits")
    if (type(hits) is not int or hits not in (1, 2)
            or item.get("reached") is not True or item.get("scenario") != '_json_bytes'
            or item.get("operation") != '_json_bytes'):
        raise RuntimeError("unexpected M22 dispatch")
    expected.update({k:item[k] for k in ("operation","scenario","reached")})
    if type(hits) is not int or hits < 1 or origins != [dict(expected,hits=hits)]:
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
    if phase == "clean" and (raw != 0 or sorted(names) != sorted(expected) or failures or sorted(c.get("classname","")+"::"+c.get("name","") for c in cases) != sorted(n[:-3].replace("/",".")+"::"+t for n,t in (v.split("::") for v in NODES))):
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
            "original": FORCED,
            "source": "/opt/project/mutants/" + SOURCE,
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
            or cases[0].get("classname") != node.split("::")[0][:-3].replace("/", ".")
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
        or len(prior) >= 4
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
        if generated and name == SOURCE:
            data = generated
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
        json.dumps({"selected4": selection or [], "tests": NODES, "module": MODULE})
    )
    (project / "pyproject.toml").write_text(
        '[tool.mutmut]\npaths_to_mutate=["src/agentic_systems/_tools.py"]\nmutants_dir="mutants"\nmutate_only_covered_lines=false\npytest_add_cli_args=["--noconftest","--basetemp=/tmp/pytest-native","-p","no:cacheprovider","-o","pythonpath=","--junitxml=/tmp/result.xml"]\n'.replace('src/agentic_systems/_tools.py',SOURCE)
    )
    (own / "Dockerfile").write_text(
        f'FROM {base}\nCOPY project /opt/project\nCOPY policy /opt/policy\nUSER 65532:65532\nENTRYPOINT ["python","-I","-B","/opt/policy/mcp_focal_worker.py"]\n'
    )
    tag = base + "-" + MODULE[1:] + ("-generated" if generated else "-generator")
    subprocess.run(
        ["docker", "build", "--network=none", "-t", tag, str(own)],
        check=True,
        stdout=subprocess.DEVNULL,
        timeout=60,
    )
    return tag, sources, fixture_delta


def sequence(context, base, cfg, label, pilot=False, previous=None):
    from mcp_focal_catalogue import PILOT_IDS, EXPECTED, match_four, json_rows
    name = "mcp-preflight-" + label
    root = Path(os.environ["RUNNER_TEMP"])
    refs = json.loads((ROOT / "quality/mcp-focal4-reference.json").read_bytes())
    bindings = dict(binding_sha256=sha((ROOT/"quality/mcp-isolation-binding.json").read_bytes()),
                    lock_sha256=cfg["requirements_lock_sha256"],OCI=cfg["base_image"],
                    source107=cfg["source107"],helper_files=cfg["focal_helper_files"],
                    test_files=cfg["focal_test_files"])
    if pilot:
        from mcp_focal_approval import preflight_binding
        expected = dict(bindings,binding_sha256=preflight_binding())
        if (not previous or previous["bindings"]!=expected or previous["pilot_ids"]!=list(PILOT_IDS)
                or previous["selected4"]!=EXPECTED or time.time()>=previous["expires_epoch"]):
            raise RuntimeError("approved preflight identity changed")
    created = time.time()
    receipt = dict(status="PREFLIGHT_COMPLETE_NOT_PILOT_APPROVAL", commit=os.environ["GITHUB_SHA"],
                   created_epoch=created,expires_epoch=created+21600,bindings=bindings,
                   pilot_ids=list(PILOT_IDS),selected4=EXPECTED,modules={},attempts=[],offline_profile="urllib3-2.8.1-offline-no-ipv6-probe")
    if pilot:
        receipt["status"]="INCOMPLETE_NOT_RELEASE"
    records=[]
    def retain(phase,result):
        if result.get("offline_profile") != "urllib3-2.8.1-offline-no-ipv6-probe":
            raise RuntimeError("isolated dependency profile mismatch")
        records.append(dict(module=MODULE,phase=phase,offline_profile=result["offline_profile"],**{k:result.get(k) for k in
            ("raw_exit","xml_base64","marker","forced_origin","dispatch_origin","observer_invalid")}))
        (root/"junit-records.json").write_text(json.dumps(records))
    images={}
    for mod in ("_mcp",):
        configure(mod,refs)
        own=context/mod
        own.mkdir()
        gen,_,_=image(own,base,cfg)
        result=run(name,gen,"generate")
        if result["status"]!="GENERATION_ONLY" or result["SDK_imports"]!=0:
            raise RuntimeError("generation proof")
        data=base64.b64decode(result["generated_base64"],validate=True)
        if sha(data)!='e9a08a4178079abcf285055b7a9e8f17ed9ef5ba4b6a5c2ae96387067f133f7e' or len(data)>16*1048576 or sha(data)!=result["generated_sha256"]:
            raise RuntimeError("generation bytes")
        selected=match_four(result["candidate_rows"],refs,cfg["source107"][SOURCE],mod)
        if selected!=result["selected4"] or selected!=json_rows(selected,mod):
            raise RuntimeError("unexpected selection")
        worker,sources,changes=image(own,base,cfg,data,selected)
        if changes or {"src/"+k:v for k,v in sources.items()}!={**cfg["source107"],SOURCE:sha(data)}:
            raise RuntimeError("mutant binding drift")
        images[mod]=worker
        if pilot and previous["modules"][mod]["generated_sha256"]!=sha(data):
            raise RuntimeError("generation differs from preflight")
        controls={}
        for phase in ("clean","forced"):
            result=run(name,worker,phase)
            retain(phase,result)
            if result["marker"]!=("" if phase=="clean" else "fail"):
                raise RuntimeError("control marker drift")
            controls[phase]=junit(result["xml_base64"],result["raw_exit"],phase,
                                  origins=result["forced_origin"],generated_sha=sha(data))
        receipt["modules"][mod]=dict(generated_sha256=sha(data),controls=controls)
    if pilot:
        ledger=root/"mcp-focal-ledger.json"
        with ledger.open("x") as stream:
            json.dump({"attempted":[]},stream)
        for row in EXPECTED:
            if time.time()>=previous["expires_epoch"]:
                raise RuntimeError("expired before native attempt")
            identity=row["current_id"]
            mod=identity.split(".")[1]
            configure(mod,refs)
            claim(ledger,identity)
            result=run(name,images[mod],"mutant",identity)
            retain(identity,result)
            invalid=result["observer_invalid"]
            origins=result["dispatch_origin"]
            if type(invalid) is not bool or (invalid and origins):
                raise RuntimeError("inconsistent observer")
            observed=junit(result["xml_base64"],result["raw_exit"],"mutant",origins=origins,row=row,
                           marker=result["marker"],generated_sha=receipt["modules"][mod]["generated_sha256"])
            receipt["attempts"].append(dict(id=identity,**observed,score="NONE",
                observer_invalid=invalid,attribution="REVIEW" if origins else "INCONCLUSIVE"))
            (root/"partial-receipt.json").write_text(json.dumps(receipt))
        if [a["id"] for a in receipt["attempts"]]!=list(PILOT_IDS):
            raise RuntimeError("incomplete cohort")
        receipt["status"]="M22_RAW_RESULTS_NEED_REVIEW_NOT_RELEASE"
    return receipt
