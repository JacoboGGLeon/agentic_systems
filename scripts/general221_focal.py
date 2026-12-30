"""Single-use review of a frozen subset of the general 2.2.1 campaign."""

import json
import os
from pathlib import Path

from native221_campaign import classify, sha
from native221_preflight import unique_object
from general221_campaign import validate_controls

PATH = "quality/general221-focus.json"
PIN = "94f7a9a4db8096d67b43b2c1cf670dfd997f4cff8f9f2aa5cdd9109150242c62"
COUNT = 9


def load(root):
    raw = (root / PATH).read_bytes()
    if sha(raw) != PIN:
        raise ValueError("focus policy drift")
    policy = json.loads(raw, object_pairs_hook=unique_object)
    nodes = policy["nodes"]
    path = Path(policy["tests"])
    inherited = policy["reuse"]
    prefixes = {path.stem}
    for selector in inherited:
        target, _, case = selector.partition("::")
        if (
            target
            not in {
                "tests/current/test_connection_propagation.py",
                "tests/current/test_evidence_view_boundaries.py",
                "tests/current/test_remaining_actor_contracts.py",
            }
            or not case.startswith("test_")
            or not case.isidentifier()
        ):
            raise ValueError("invalid inherited selector")
        prefixes.add(Path(target).stem)
    if (
        len(inherited) != len(set(inherited))
        or path.parent != Path("tests/focal221")
        or not path.name.startswith("test_")
        or path.suffix != ".py"
        or not nodes
        or nodes != sorted(set(nodes))
        or not all(n.partition("::")[0] in prefixes for n in nodes)
    ):
        raise ValueError("invalid focal controls")
    return policy


def selection(policy, inventory):
    selected = policy["selected"]
    if len(selected) != COUNT or not selected.items() <= inventory.items():
        raise ValueError("wrong focal ID or diff")
    return selected


def controls(receipt, policy, old):
    nodes = policy["nodes"]
    assoc = receipt["associations"]
    filtered = {k: [n for n in tests if n in old] for k, tests in assoc.items()}
    # The inherited 107 cases remain a separately pinned subset.
    if (
        receipt["baseline_tests"] != 107 + len(nodes)
        or len(old) != 107
        or set(old) & set(nodes)
    ):
        raise ValueError("control scope drift")
    validate_controls(dict(receipt, associations=filtered, baseline_tests=len(old)))
    for key in selection(policy, receipt["inventory"]):
        if not set(assoc[key.rsplit("__mutmut_", 1)[0]]) & set(nodes):
            raise ValueError("no focal control exercised this function")


def run(receipt, policy, execute, cleanup):
    selected = selection(policy, receipt["inventory"])
    nodes = policy["nodes"]
    dest = Path(os.environ["RUNNER_TEMP"]) / "general221-ledger.jsonl"
    with dest.open("x", encoding="ascii") as stream:

        def write(row):
            stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())

        write(
            dict(
                event="start",
                run=os.environ["GITHUB_RUN_ID"],
                revision=receipt["revision"],
                attempt=1,
                workers=1,
                policy=PIN,
                size=len(selected),
            )
        )
        for index, (key, digest) in enumerate(selected.items(), 1):
            write(dict(event="reserve", id=key, diff_sha256=digest))
            reply = execute(key)
            result = classify(reply, "mutant", key, nodes)
            dispatched = reply["dispatched"]
            if not set(dispatched) <= set(nodes) or len(dispatched) != len(
                set(dispatched)
            ):
                raise ValueError("unexpected witness")
            if not dispatched or (
                result["status"] == "TEST_FAILURE"
                and not set(result["failures"]) & set(dispatched)
            ):
                result["status"] = "INCONCLUSIVE"
            write(dict(event="result", id=key, dispatched=dispatched, **result))
            print(index, len(selected), result["status"], flush=True)
        cleanup()
        write(dict(event="complete", containers_remaining=0))
