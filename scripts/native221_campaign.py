"""Trusted controller. All candidate code and all tests run in offline containers."""

import base64
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from xml.etree import ElementTree as ET

POLICY = Path(__file__).resolve().parents[1] / "quality/native221-selected.json"
POLICY_SHA = "ab44b3f294b2d8812b65479bd7356f39f2ee021a97c988050bfdffa44ea2254f"
FOCUS_SHA = "dfad2edac9a285a03af3c52d1bdcc212576c822064f4d35cd995e64fdffd7f1c"
CONTROL = "test_context_memory_semantic_contracts::test_public_fingerprint_is_canonical_compact_ordered_unicode_json"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def selection(receipt):
    data = POLICY.read_bytes()
    if sha(data) != POLICY_SHA:
        raise RuntimeError("unreviewed campaign input")
    config = json.loads(data)
    selected = config["selected"]
    inv = receipt["inventory"]
    if (
        config["generated"] != receipt["generated_hashes"]
        or sha(json.dumps(inv, sort_keys=True).encode()) != config["inventory_sha256"]
        or len(selected) != 222
        or len(set(selected.values())) != 222
        or any(inv.get(k) != v for k, v in selected.items())
        or receipt["unique_matches"] != 208
        or any(
            x["current_id"] and selected.get(x["current_id"]) != x["diff_sha256"]
            for x in receipt["references"]
        )
    ):
        raise RuntimeError("catalogue drift")
    focus = (POLICY.parent / "native221-context.json").read_bytes()
    if sha(focus) != FOCUS_SHA:
        raise RuntimeError("unreviewed focus")
    cases = json.loads(focus)["selected"]
    if len(cases) != 21 or any(
        not key.startswith("agentic_systems._context.") or selected.get(key) != digest
        for key, digest in cases.items()
    ):
        raise RuntimeError("unexpected scope")
    return cases


def bind_image(
    name,
    receipt,
    payload,
    stems=("_tools", "_context", "_doctor"),
    *,
    selection_ids=None,
):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        folder = root / "policy/project/src/agentic_systems"
        folder.mkdir(parents=True)
        sources = {
            k[4:]: v for k, v in receipt["manifest"].items() if k.startswith("src/")
        }
        for stem in stems:
            data = base64.b64decode(payload[stem], validate=True)
            if sha(data) != receipt["generated_hashes"][stem]:
                raise RuntimeError("instrumented source drift")
            (folder / (stem + ".py")).write_bytes(data)
            sources["agentic_systems/" + stem + ".py"] = sha(data)
        if selection_ids is not None:
            (root / "policy/general221-selection.json").write_text(
                json.dumps(list(selection_ids))
            )
        (root / "policy/execution.json").write_text(
            json.dumps(
                dict(sdk_root="/opt/project/src", sources=sources, generation=False)
            )
        )
        (root / "Dockerfile").write_text(f"FROM {name}:latest\nCOPY policy /opt\n")
        subprocess.run(
            ["docker", "build", "--network=none", "-t", name + "-bound", str(root)],
            check=True,
            timeout=90,
        )


def classify(reply, phase, identity, nodes, control=CONTROL):
    code = reply["pytest_exit"]
    hits = reply["hits"]
    if (
        reply["identity"] != identity
        or reply["phase"] != phase
        or reply["offline_profile"] != "urllib3-2.8.1-offline-no-ipv6-probe"
        or reply["guard_events"] != 0
        or type(code) is not int
        or code not in range(7)
        or any(
            type(reply[k]) is not int or not 0 <= reply[k] <= 10000000
            for k in ("hits", "passed", "failed")
        )
        or type(reply["forced"]) is not bool
    ):
        raise RuntimeError("invalid observation")
    data = base64.b64decode(reply["xml"], validate=True)
    if len(data) > 1048576 or b"<!" in data:
        raise RuntimeError("unsafe test result")
    cases = ET.fromstring(data).findall(".//testcase")
    names = [
        c.get("classname", "").split(".")[-1] + "::" + c.get("name", "") for c in cases
    ]
    failures = [n for n, c in zip(names, cases) if c.find("failure") is not None]
    errors = sum(
        c.find("error") is not None or c.find("skipped") is not None for c in cases
    )
    record = dict(
        status="INCONCLUSIVE",
        pytest_exit=code,
        hits=hits,
        passed=reply["passed"],
        failures=[n for n in failures if n in nodes],
        errors_or_skips=errors,
        xml_sha256=sha(data),
        guard_events=0,
    )
    if phase == "forced":
        if not (
            reply["forced"]
            and code == 1
            and names == failures == [control]
            and not errors
            and hits == 0
        ):
            raise RuntimeError("forced control rejected")
        record["status"] = "FORCED_CONFIRMED"
        return record
    if reply["forced"]:
        raise RuntimeError("unrequested forced control")
    complete = (
        not errors
        and sorted(names) == nodes
        and len(failures) == reply["failed"]
        and len(nodes) == len(failures) + reply["passed"]
        and not reply.get("partial_import")
    )
    if phase == "clean":
        if not (complete and code == 0 and not failures and not hits):
            raise RuntimeError("instrumented clean rejected")
        record["status"] = "CLEAN"
    elif complete and hits and code == 1 and failures:
        record["status"] = "TEST_FAILURE"
    elif complete and hits and code == 0 and not failures:
        record["status"] = "SURVIVED"
    elif not hits:
        record["status"] = "NO_DISPATCH"
    return record


def run_once(state, selected, nodes, execute, save):
    if state["cases"] or len(selected) != 21:
        raise RuntimeError("nonempty ledger or incorrect scope")
    for phase, identity in (("clean", ""), ("forced", "fail")):
        start = time.monotonic()
        response = execute(phase, identity)
        result = classify(response, phase, identity, nodes)
        result["seconds"] = round(time.monotonic() - start, 3)
        state[phase] = result
        save()
        print(phase, result["status"], result["seconds"], flush=True)
    for index, (identity, digest) in enumerate(selected.items(), 1):
        record = dict(id=identity, diff_sha256=digest, status="RESERVED")
        state["cases"].append(record)
        save()
        start = time.monotonic()
        try:
            result = classify(execute("mutant", identity), "mutant", identity, nodes)
            record.update(result)
        finally:
            record["seconds"] = round(time.monotonic() - start, 3)
            save()
        print(
            f"{index}/{len(selected)} {record['status']} {record['seconds']}s",
            flush=True,
        )
    state["complete"] = True
    state["counts"] = dict(Counter(row["status"] for row in state["cases"]))
    save()
    print("Recorded outcomes only", state["counts"], flush=True)


def campaign(name, receipt, payload, nodes, isolated):
    selected = selection(receipt)
    dest = Path(os.environ["RUNNER_TEMP"]) / "native221-ledger.json"
    state = dict(
        commit=receipt["commit"],
        policy_sha256=POLICY_SHA,
        focus_sha256=FOCUS_SHA,
        run=os.environ["GITHUB_RUN_ID"],
        workers=1,
        attempt=1,
        complete=False,
        cases=[],
    )
    with dest.open("x") as f:
        json.dump(state, f)

    def save():
        tmp = dest.with_suffix(".tmp")
        with tmp.open("x") as f:
            json.dump(state, f, sort_keys=True)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(dest)

    bind_image(name, receipt, payload)
    run_once(
        state,
        selected,
        nodes,
        lambda phase, identity: isolated(name, phase, identity=identity),
        save,
    )
