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


# Union of runs 52687937800 and 52694680127, including timeout and denial.
# Partitions 0 through 2, plus the first 43 reservations in partition 3.
RESERVED = "5d903a0e81f80c8cac6c95bcd01bd2ae14ba046fcb39b31e813a033a74cabb95"
UNTOUCHED = "198a6a9148a189b2b288c465afe1da52b798198e894ec261349f8992e88a299c"


# Removing the simulated served name can exhaust the attempt deadline.
# Keep its original partition and all controls, but reserve it last.
DEADLINE_CASE = "agentic_systems._configuration.x_model_server__mutmut_74"


def deadline_last(selected):
    return dict(sorted(selected.items(), key=lambda pair: pair[0] == DEADLINE_CASE))


def remaining(diffs, index):
    if type(index) is not int or index not in range(3, PARTS):
        raise ValueError("invalid continuation partition")
    prior = set().union(*(partition(diffs, i) for i in range(3))) | set(
        list(partition(diffs, 3))[:43]
    )
    if (
        len(prior) != 1540
        or sha(json.dumps(sorted(prior)).encode()) != RESERVED
        or sha(json.dumps(sorted(set(diffs) - prior)).encode()) != UNTOUCHED
    ):
        raise ValueError("reservation boundary drift")
    return deadline_last(
        {k: v for k, v in partition(diffs, index).items() if k not in prior}
    )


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
    selected = remaining(receipt["inventory"], index)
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
                prior_runs=["52687937800", "52694680127"],
                reserved_sha256=RESERVED,
                index=index,
                parts=PARTS,
                size=len(selected),
            )
        )
        counts = measure_once(selected, nodes, execute, write)
        cleanup()
        write(dict(event="complete", counts=counts, containers_remaining=0))
