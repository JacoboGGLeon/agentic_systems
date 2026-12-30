"""One ledger per serial job. Only the host reserves and adjudicates cases."""

from collections import Counter
import json
import os
from pathlib import Path
import time

from native221_campaign import classify, sha

PARTS = 5
TOTAL = 2493
GENERATED = {
    "_configuration": "031c4c614fc460c908f920f2c88dcdae3564609902aa8a2b285b8ecdd623ef39",
    "_contracts": "aead18e7702e5d20bb5b3292772bcdc254ae2985632df3082836a16ea06a010e",
    "_results": "713b274374455c285a7d0e94705f68d2a1e47f8d1fd30419ba44767c796fcda4",
}
ASSOCIATIONS = "db341db068329b95ed0e5f6a7bceb21a85ab03e1d6f8a0a7294d837075228922"


def partition(diffs, index):
    if len(diffs) != TOTAL or type(index) is not int or index not in range(PARTS):
        raise ValueError("unexpected catalogue or serial partition")
    return {k: diffs[k] for k in sorted(diffs)[index::PARTS]}


def validate_controls(receipt):
    if (
        receipt["generated_hashes"] != GENERATED
        or sha(json.dumps(receipt["associations"], sort_keys=True).encode())
        != ASSOCIATIONS
        or receipt["linked_to_smoke"] != TOTAL
        or receipt["clean"]["status"] != "CLEAN"
        or receipt["forced"]["status"] != "FORCED_CONFIRMED"
        or receipt["baseline_tests"] != 107
    ):
        raise ValueError("preflight mismatch")


def measure_once(selected, nodes, execute, write):
    counts = Counter()
    for number, (identity, digest) in enumerate(selected.items(), 1):
        write(dict(event="reserve", id=identity, diff_sha256=digest))
        start = time.monotonic()
        reply = execute(identity)
        outcome = classify(reply, "mutant", identity, nodes)
        elapsed = round(time.monotonic() - start, 3)
        write(dict(event="result", id=identity, seconds=elapsed, **outcome))
        counts[outcome["status"]] += 1
        if number % 25 == 0 or number == len(selected):
            print(number, "/", len(selected), dict(counts), flush=True)
    return dict(counts)


def run(receipt, index, nodes, execute, cleanup):
    validate_controls(receipt)
    selected = partition(receipt["inventory"], index)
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
                index=index,
                parts=PARTS,
                size=len(selected),
            )
        )
        counts = measure_once(selected, nodes, execute, write)
        cleanup()
        write(dict(event="complete", counts=counts, containers_remaining=0))
