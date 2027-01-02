"""Verify the single owner echo experiment from pinned data, without executing the SDK."""

import base64
import json
import xml.etree.ElementTree as ET
import zipfile

from campaign_evidence_240 import D, ROOT, check, retrieve, sha
from reinforced_240 import pinned

MANIFEST = "40d801fc8b75b3d3a2acc484ff3ac3e7e5db638f5582ec6ad7577767725c08fd"
CASES = "4b169844d577f56b601d3ce30768bdde8bb8183ef4f19be8b9ddd99feabdefea"
CLEAN = "662897e52b04a6deff3496d82fbd92629a68258e7888c3ef59e72b9341f13aa3"
RUN = "53319950345"
COMMIT = "18b768a9bbf96be542550e4c49dfd4c688b9fac7"
CLAIM = "18475060843"
KEY = "agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_45"


def xml_trace(r, node, fail):
    xml = base64.b64decode(r["xml_base64"], validate=True)
    check(
        sha(xml) == r["xml_sha256"] and b"<!" not in xml and r["raw_exit"] == int(fail),
        "owner XML",
    )
    root = ET.fromstring(xml)
    (suite,) = root.iter("testsuite")
    (test,) = root.iter("testcase")
    check(
        suite.get("tests") == "1"
        and suite.get("failures") == str(int(fail))
        and suite.get("errors") == suite.get("skipped") == "0"
        and test.get("classname").replace(".", "/") + ".py::" + test.get("name") == node
        and [x.tag for x in test] == (["failure"] if fail else []),
        "owner test",
    )
    return test[0].text if fail else ""


def verify_events(events, c, variant):
    check(len(events) == 6, "unexpected owner attempts")
    for i, (mode, outcome) in enumerate(
        (("clean", "PASS"), ("forced", "FORCED"), ("variant", "FAILURE_OBSERVED"))
    ):
        start, end = events[2 * i : 2 * i + 2]
        marker = variant if mode == "variant" else c["source"]
        req = sha(json.dumps(dict(case=c, mode=mode), sort_keys=True).encode())
        check(
            start
            == dict(
                event="START", id=KEY, index=0, mode=mode, request=req, expected=marker
            )
            and end["event"] == "RESULT"
            and end["id"] == KEY
            and end["mode"] == mode
            and end["index"] == 0
            and end["outcome"] == outcome,
            "owner sequence",
        )
        r = end["result"]
        (obs,) = r["observations"]
        check(
            r["id"] == KEY
            and r["mode"] == mode
            and r["node"] == c["node"] == obs["node"]
            and r["loaded"] == [marker]
            and r["marker"] == marker
            and obs["intact"] is True
            and obs["hits"] > 0
            and 675 in obs["lines"],
            "owner dispatch",
        )
        expected = (
            ["FORCED_DISPATCH_240_" + c["mutant_ast"]] if mode == "forced" else []
        )
        check(obs["injections"] == expected, "owner injection")
        trace = xml_trace(r, c["node"], mode != "clean")
        if mode == "forced":
            check(
                obs["hits"] == 1
                and "_ProtocolError: MCP initialization failed" in trace,
                "owner forced",
            )
        if mode == "variant":
            path, name = c["node"].split("::")
            check(
                trace.startswith(f"{path}:42: in {name}")
                and "AssertionError: assert {'accepted': 'IDENTITY'} == {'accepted': 'identity'}"
                in trace,
                "echo cause",
            )
    return events[-1]["result"]["xml_sha256"]


def apply(rows):
    (c,) = pinned("owner45.json", CASES)
    (row,) = [x for x in rows if x["id"] == KEY]
    check(
        c["id"] == KEY
        and row["decision"] == "REVIEW_SINGLE_TEST_PASS"
        and row["node"] != c["node"]
        and all(row[k] == c[k] for k in ("module", "mutant_ast", "diff_sha256")),
        "owner eligibility",
    )
    src = (ROOT / c["module"]).read_bytes()
    test = (ROOT / c["node"].split("::")[0]).read_bytes().replace(b"\r\n", b"\n")
    check(
        sha(src) == c["source"]
        and sha(test) == c["test_sha256"]
        and c["lines"] == [675]
        and sha(c["diff"].encode()) == c["diff_sha256"],
        "owner source",
    )
    lines = src.decode().splitlines()
    check(lines[674].count('"identity"') == 1, "owner site")
    lines[674] = lines[674].replace('"identity"', '"IDENTITY"')
    variant = sha(("\n".join(lines) + "\n").encode())
    clean = D / "preflight-owner45.zip"
    check(sha(clean.read_bytes()) == CLEAN, "owner preflight digest")
    with zipfile.ZipFile(clean) as z:
        pre = json.loads(z.read("clean.json"))
    (t,) = pre["results"]
    (group,) = pre["groups"]
    check(
        pre["status"] == "CLEAN"
        and t["status"] == "PASS"
        and t["node"] == c["node"]
        and 675 in t["lines"][c["module"]]
        and group["xml_sha256"] == c["baseline"],
        "owner preflight",
    )
    xml_trace(group, c["node"], False)
    meta = pinned("manifest-owner45.json", MANIFEST)
    run = meta["run"]
    check(
        str(run["id"]) == RUN
        and run["head_sha"] == COMMIT
        and run["head_branch"] == "tmp/mcp-240-owner-45"
        and run["event"] == "push"
        and run["run_attempt"] == 1
        and run["status"] == "completed"
        and run["conclusion"] == "success"
        and any(
            x["state"] == "approved"
            and x["reviewer"] is True
            and x["environment"] == ["mcp-focal-pilot"]
            for x in meta["approval"]
        ),
        "owner authorization",
    )
    items = meta["artifacts"]
    name = "claim-240-" + CASES
    check(
        len(items) == 2
        and [str(x["id"]) for x in items if x["name"] == name] == [CLAIM],
        "owner claim",
    )
    with retrieve(name, items) as z:
        reservation = json.loads(z.read("reservation.json"))
    check(
        reservation["ids"] == [KEY]
        and reservation["workers"]
        == reservation["partitions"]
        == reservation["attempt"]
        == 1
        and reservation["preflight"] == 53319703980
        and reservation["evidence"] == CLEAN,
        "owner reservation",
    )
    with retrieve("sdk240-owner45-0", items) as z:
        receipt = json.loads(z.read("receipt.json"))
        check(
            all(
                x["run"] == RUN and x["commit"] == COMMIT and x["manifest"] == CASES
                for x in (receipt, reservation)
            )
            and receipt["indexes"] == [0]
            and receipt["claim"] == CLAIM
            and receipt["part"] == 0
            and receipt["lock"]
            == "a384f03bac8ec3e85cd132d628c1639cf150dacb4f0e1f8bcf0b4de248963f72"
            and receipt["image"]
            == "python:3.14.8-slim-bookworm@sha256:ddec44f5ab04dd68aaee83d7dc9831c964a4bb9e950c89960e60760373fbf54f"
            and json.loads(z.read("counts.json")) == {"FAILURE_OBSERVED": 1},
            "owner isolation",
        )
        failure = verify_events(
            list(map(json.loads, z.open("attempts.jsonl"))), c, variant
        )
    row.update(
        previous=row.copy(),
        decision="KILLED",
        run=RUN,
        index=0,
        part=0,
        node=c["node"],
        test_sha256=c["test_sha256"],
        marker=variant,
        baseline=c["baseline"],
        attempt_xml=failure,
        failure_xml=failure,
        association="REINFORCED",
        evidence="PROTECTED_OWNER45",
    )
    return MANIFEST
