"""Replay the protected reassociations without replacing prior observations."""

from collections import Counter
import json

from campaign_evidence_240 import (
    D,
    FINAL_CLEAN,
    FINAL_RUN,
    FINAL_SHA,
    FOCAL_CLEAN,
    FOCAL_RUN,
    FOCAL_SHA,
    audit,
    check,
    expected_markers,
    retrieve,
    sha,
)

MANIFEST = "8b03ef27a4661eb4444a64627524a5c9344709c974cde572f2be3640603453f5"
CASES = "eb328a2ba6daf11180854c8690a512d860f241da3e7e7269d0b49018fa3d0731"
LINKS = "95529e7e9273c6e3ffa941d75892b2938e6fcae9b0fc36288d100d01d9a5f84d"
CLAIM = "18471486505"


def pinned(name, digest):
    data = (D / name).read_bytes()
    check(sha(data) == digest, name)
    return json.loads(data)


FINAL_MANIFEST = "2f966d801cf4822136b7599053fc84d4f12cd985c81b6a57c4be72125a788a95"
FINAL_CASES = "675debb74f58bf4a7f026db3e7b6194ce17081f44c6676e47eb4249e8f800156"
FINAL_LINKS = "69de42f700f10e233d4705531d388fc08f5edae13859e36eddfdc7a6d38cae59"


def inputs(rows, meta, *, final19=False):
    size = 19 if final19 else 538
    run_id, commit = (FINAL_RUN, FINAL_SHA) if final19 else (FOCAL_RUN, FOCAL_SHA)
    pin, link_pin, cid = (
        (FINAL_CASES, FINAL_LINKS, "18472814051") if final19 else (CASES, LINKS, CLAIM)
    )
    cases = pinned(f"cases{size}.json", pin)
    links = pinned(f"associations{size}.json", link_pin)
    ids = [c["id"] for c in cases]
    check(len(set(ids)) == len(cases) == len(links) == size, "selection")
    run = meta["run"]
    check(
        str(run["id"]) == run_id
        and run["head_sha"] == commit
        and run["head_branch"] == f"tmp/mcp-240-protected-{size}"
        and run["event"] == "push"
        and run["run_attempt"] == 1
        and run["path"] == ".github/workflows/protected-240.yml"
        and any(
            r["reviewer"] is True
            and r["state"] == "approved"
            and r["environment"] == ["mcp-focal-pilot"]
            for r in meta["approval"]
        ),
        "protected run",
    )
    artifacts = meta["artifacts"]
    claim = "claim-240-" + pin
    check([str(a["id"]) for a in artifacts if a["name"] == claim] == [cid], "claim id")
    with retrieve(claim, artifacts) as z:
        check(
            z.namelist() == ["reservation.json"]
            and z.infolist()[0].file_size < 1_000_000,
            "claim shape",
        )
        r = json.loads(z.read("reservation.json"))
    check(
        r["ids"] == ids
        and r["workers"] == 1
        and r["partitions"] == (1 if final19 else 2)
        and r["attempt"] == 1
        and r["run"] == run_id
        and r["commit"] == commit
        and r["manifest"] == pin
        and r["preflight"] == (53316071787 if final19 else 53310497705)
        and r["evidence"] == (FINAL_CLEAN if final19 else FOCAL_CLEAN),
        "claim identity",
    )
    markers = expected_markers(
        cases, {r["id"]: r for r in rows}, links=links, final19=final19
    )
    return cases, markers, artifacts, cid, pin


def combine(rows, cases, results, *, final19=False):
    by_id = {r["id"]: r for r in rows}
    check(
        len(results) == len(cases) == len({x["id"] for x in results})
        and all(x["id"] == cases[x["index"]]["id"] for x in results),
        "missing or repeated attempt",
    )
    for item in results:
        row = by_id[item["id"]]
        case = cases[item["index"]]
        check(
            row["decision"] not in ("KILLED", "EQUIVALENT", "PROFILE_EQUIVALENT")
            and (row.get("run") != FINAL_RUN if final19 else "previous" not in row),
            "resolved or repeated case",
        )
        status = item["technical"]
        verdict = {"FAILURE_OBSERVED": "KILLED", "PASS": "REVIEW_SINGLE_TEST_PASS"}.get(
            status, status
        )
        previous = row.copy()
        row.pop("resume_index", None)
        row.pop("failure_xml", None)
        row.update(
            previous=previous,
            decision=verdict,
            run=FINAL_RUN if final19 else FOCAL_RUN,
            part=0 if final19 else item["index"] % 2,
            index=item["index"],
            marker=item["marker"],
            attempt_xml=item["xml"],
            node=case["node"],
            test_sha256=case["test_sha256"],
            baseline=case["baseline"],
            association="REINFORCED",
            evidence="PROTECTED_19" if final19 else "PROTECTED_538",
        )
        if verdict == "KILLED":
            check(item["xml"] and item["marker"], "missing failure evidence")
            row["failure_xml"] = item["xml"]
    return dict(Counter(x["technical"] for x in results))


def apply(rows):
    meta = pinned("manifest538.json", MANIFEST)
    check(
        meta["run"]["status"] == "completed"
        and meta["run"]["conclusion"] == "success"
        and len(meta["artifacts"]) == 3,
        "incomplete run",
    )
    data = inputs(rows, meta)
    results = [x for part in (0, 1) for x in audit(part, *data, focal=True)]
    return combine(rows, data[0], results)


def apply_final19(rows):
    meta = pinned("manifest19.json", FINAL_MANIFEST)
    check(
        meta["run"]["status"] == "completed"
        and meta["run"]["conclusion"] == "success"
        and len(meta["artifacts"]) == 2,
        "final run incomplete",
    )
    data = inputs(rows, meta, final19=True)
    results = audit(0, *data, final19=True)
    with retrieve("sdk240-focal19-0", meta["artifacts"]) as z:
        for line in z.open("attempts.jsonl"):
            event = json.loads(line)
            if (
                event["mode"] == "variant"
                and event["event"] == "RESULT"
                and event["outcome"] == "FAILURE_OBSERVED"
            ):
                (observation,) = event["result"]["observations"]
                check(
                    set(data[0][event["index"]]["lines"]) <= set(observation["lines"]),
                    "changed line not reached",
                )
    return combine(rows, data[0], results, final19=True)
