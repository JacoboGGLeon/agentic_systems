"""Verify one partition against locally pinned inputs. Never run downloaded code."""

import sys
import base64
import io
from collections import Counter
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "quality/campaign-240"
MANIFEST = "7b8a94e0973a8396be339b93e24551edb02d9554db98a11e737e1b2aafb3bf40"
PARTS = (0, 1, 2)
SHA = "a35cd101aa94567d9f9f2fc5fc0409db2de7ae40"
RUN = "53243449606"


def check(ok, label):
    if not ok:
        raise ValueError(label)


def sha(x):
    return hashlib.sha256(x).hexdigest()


def retrieve(name, metadata):
    (info,) = [r for r in metadata if r["name"] == name]
    path = D / (name + ".zip")
    check(
        not info["expired"]
        and not path.is_symlink()
        and info["size_in_bytes"] == path.stat().st_size <= 200_000_000,
        "artifact size",
    )
    raw = path.read_bytes()
    check(info["digest"] == "sha256:" + sha(raw), "artifact digest")
    return zipfile.ZipFile(io.BytesIO(raw))


FOCAL_RUN = "53311017573"
FOCAL_SHA = "dcfd438111320e5780a25cd157abf8a35382ec3d"
FOCAL_CLEAN = "b15099f2e462724094bede4668fb3b9894d3ad77deefd44c8158082d9668d265"


FINAL_RUN = "53316848981"
FINAL_SHA = "0e9e1beb6efee985c9bd8f9ce6ff441b66b338fe"
FINAL_CLEAN = "eef3dd6c1989994060dc166fb103b183ad5ebbf1f3ab2c8e3cd0c4949a5227c6"


def expected_markers(cases, before, *, links=None, final19=False):
    import ast
    import textwrap

    source = ROOT
    focal = links is not None
    clean = D / (
        "preflight19.zip"
        if final19
        else "preflight538.zip"
        if focal
        else "preflight.zip"
    )
    check(
        sha(clean.read_bytes())
        == (
            FINAL_CLEAN
            if final19
            else FOCAL_CLEAN
            if focal
            else "b85af6406ac963a4ced6531626b463e6ff7cc2ff3aaf5a28b419d62324c00779"
        ),
        "clean archive",
    )
    with zipfile.ZipFile(clean) as z:
        pilot = json.loads(z.read("clean.json"))
    nodes = {r["node"]: r for r in pilot["results"]}
    check(
        pilot["status"] == "CLEAN"
        and len(nodes)
        == len(pilot["results"])
        == (6 if final19 else 80 if focal else 265),
        "clean run",
    )
    functions = {}
    for path in {c["module"] for c in cases}:
        raw = (source / path).read_bytes()
        lines = raw.decode().splitlines()
        for fn in ast.walk(ast.parse(raw)):
            if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                start = min([fn.lineno] + [d.lineno for d in fn.decorator_list]) - 1
                functions[path, sha(ast.dump(fn).encode())] = (
                    sha(raw),
                    lines,
                    start,
                    fn.end_lineno,
                    fn.col_offset,
                )
    markers = []
    for index, c in enumerate(cases):
        prior = before[c["id"]]
        if focal:
            link = links[index]
            check(
                prior["decision"]
                in (
                    {
                        "REVIEW_EQUIVALENCE",
                        "REVIEW_SINGLE_TEST_PASS",
                        "INCONCLUSIVE",
                        "TIMEOUT",
                    }
                    if final19
                    else {
                        "REVIEW_SINGLE_TEST_PASS",
                        "PREFLIGHT_CANDIDATE",
                        "INCONCLUSIVE",
                        "INTERRUPTED",
                        "TIMEOUT",
                        "NO_DISPATCH",
                    }
                )
                and all(
                    prior[k] == c[k] for k in ("module", "diff_sha256", "mutant_ast")
                )
                and prior["node"] != c["node"]
                and prior["test_sha256"] != c["test_sha256"]
                and all(
                    link[k] == v for k, v in c.items() if k not in ("lines", "diff")
                )
                and link["target"] == c["lines"]
                and link["run"] == (53316071787 if final19 else 53310497705),
                "unapproved reassociation",
            )
            trace_lines = (
                link["anchors"] if link["status"] in ("SPAN", "DEFAULT") else c["lines"]
            )
            check(bool(trace_lines), "missing trace anchors")
        else:
            trace_lines = c["lines"]
            check(
                prior["decision"] == "PREFLIGHT_CANDIDATE"
                and all(
                    prior[k] == c[k]
                    for k in (
                        "module",
                        "diff_sha256",
                        "mutant_ast",
                        "node",
                        "test_sha256",
                    )
                ),
                "prior",
            )
        node = nodes[c["node"]]
        group = pilot["groups"][node["group"]]
        check(
            node["status"] == "PASS"
            and set(trace_lines) <= set(node["lines"][c["module"]])
            and c["baseline"]
            == group["xml_sha256"]
            == sha(base64.b64decode(group["xml_base64"], validate=True)),
            "clean trace",
        )
        test = (source / c["node"].split("::")[0]).read_bytes().replace(b"\r\n", b"\n")
        if c["node"].split("::")[0] == "tests/mcp240/test_boundary_gaps.py":
            from verify_mutations_240 import archived_boundary
            check("test_abandoned_waiter_is_skipped" not in c["node"], "changed test")
            test = archived_boundary(test)
        check(sha(test) == c["test_sha256"], "test drift")
        digest, lines, start, end, indent = functions[c["module"], c["original"]]
        check(
            digest == c["source"] and sha(c["diff"].encode()) == c["diff_sha256"],
            "source drift",
        )
        diff = c["diff"].splitlines()
        pos = start + int(diff[2].split()[1].split(",")[0][1:]) - 1
        replacement = []
        changed = []
        cursor = pos
        for entry in diff[3:]:
            sign, body = entry[0], entry[1:]
            aligned = (" " * indent + body) if body else ""
            if sign in " -":
                check(lines[cursor] == aligned, "diff context")
                if sign == "-":
                    changed.append(cursor + 1)
                cursor += 1
            if sign in " +":
                replacement.append(aligned)
        check(changed == c["lines"] and start <= pos < cursor <= end, "diff site")
        text = "\n".join(lines[start:pos] + replacement + lines[cursor:end])
        (fn,) = ast.parse(textwrap.dedent(text)).body
        check(sha(ast.dump(fn).encode()) == c["mutant_ast"], "AST drift")
        markers.append(
            sha(("\n".join(lines[:pos] + replacement + lines[cursor:]) + "\n").encode())
        )
    check(
        len(markers) == (19 if final19 else 538 if focal else 2409),
        "selection coverage",
    )
    return markers


RESUME_RUN = "53249233023"
RESUME_SHA = "5f639b6f2897d32659d845fdc57f31665df6ca3e"
RESUME_MANIFEST = "b25cab0a7d36e858b78c4948571d492379871530a0c8dc1b9a9807a2f9f0d877"
SELECTION = "615f6e442019de460ccf480e023f809a9111a22583877325e956464b5bc3e987"


def inputs(rows):
    # Pre-3.13 ast.dump includes empty fields absent from the archived fingerprints.
    if sys.version_info < (3, 13):
        raise ValueError("Incompatible AST format for 2.4 receipts")

    raw = (D / "cases.json").read_bytes()
    pin = sha(raw)
    check(
        pin == "bebee4a10fa9af309d145b9f538f26a0d48827727c372f5964289c6d373a98d1", "pin"
    )
    cases = json.loads(raw)
    markers = expected_markers(cases, {r["id"]: r for r in rows})
    return bind(cases, markers, pin)


def remaining(data, decisions):
    cases, markers, artifacts, _, original = data
    raw = (D / "remaining.json").read_bytes()
    check(sha(raw) == SELECTION, "selection pin")
    selection = json.loads(raw)
    used = {item["index"] for item in decisions}
    indexes = [i for i in range(len(cases)) if i not in used]
    check(
        len(used) == len(decisions) == 1047
        and len(indexes) == 1362
        and indexes == selection["indexes"]
        and selection["previous_run"] == int(RUN)
        and selection["artifacts"] == {str(a["id"]): a["digest"] for a in artifacts},
        "continuation overlap or changed provenance",
    )
    return indexes, bind(
        [cases[i] for i in indexes], [markers[i] for i in indexes], SELECTION, original
    )


def bind(cases, markers, pin, original=None):
    resume = original is not None
    run_id, commit = (RESUME_RUN, RESUME_SHA) if resume else (RUN, SHA)
    filename, digest = (
        ("continuation.json", RESUME_MANIFEST)
        if resume
        else ("manifest.json", MANIFEST)
    )
    raw_meta = (D / filename).read_bytes()
    check(sha(raw_meta) == digest, "campaign metadata")
    meta = json.loads(raw_meta)
    check(
        any(
            r["reviewer"] is True
            and r["state"] == "approved"
            and "mcp-focal-pilot" in r["environment"]
            for r in meta["approval"]
        ),
        "approval",
    )
    run = meta["run"]
    check(
        str(run["id"]) == run_id
        and run["head_sha"] == commit
        and run["run_attempt"] == 1
        and run["head_branch"]
        == ("tmp/mcp-240-resume-1362" if resume else "tmp/mcp-240-campaign-2409")
        and (
            not resume
            or (run["status"] == "completed" and run["conclusion"] == "failure")
        )
        and run["event"] == "push",
        "unexpected campaign",
    )
    artifacts = meta["artifacts"]
    claim = "claim-240-" + pin
    with retrieve(claim, artifacts) as z:
        check(
            z.namelist() == ["reservation.json"]
            and z.infolist()[0].file_size < 1_000_000,
            "reservation shape",
        )
        reservation = json.loads(z.read("reservation.json"))
        check(
            reservation["ids"] == [c["id"] for c in cases]
            and reservation["workers"] == 1
            and reservation["partitions"] == (3 if resume else 5)
            and (
                not resume
                or (
                    reservation["original"] == original
                    and reservation["previous"] == int(RUN)
                )
            )
            and reservation["commit"] == commit
            and reservation["run"] == run_id
            and reservation["attempt"] == 1
            and reservation["manifest"] == pin
            and reservation["preflight"] == 53242184513
            and reservation["evidence"]
            == "b85af6406ac963a4ced6531626b463e6ff7cc2ff3aaf5a28b419d62324c00779",
            "reservation identity",
        )
    (cid,) = [str(r["id"]) for r in artifacts if r["name"] == claim]
    check(
        cid == ("18447075042" if resume else "18443663206")
        and len(artifacts) == 1 + len(PARTS),
        "claim",
    )
    return cases, markers, artifacts, cid, pin


def timeout_row(start, deadline, log, marker):
    check(
        start["mode"] == "variant"
        and deadline["seconds"] == 90
        and start["expected"] == marker,
        "deadline",
    )
    finish = json.loads(next(log))
    identity = {k: start[k] for k in ("index", "mode", "id")}
    check(
        finish == dict(identity, event="TIMEOUT", removed=True)
        and finish["removed"] is True,
        "cleanup",
    )
    return dict(
        id=start["id"], index=start["index"], technical="TIMEOUT", xml="", marker=""
    )


def audit(
    part,
    cases,
    markers,
    artifacts,
    cid,
    pin,
    *,
    resume=False,
    focal=False,
    final19=False,
):
    partial = part == 2
    limit, interrupted, error, target = (
        (428, 1283, "KeyError", "agentic_systems._tools.x__remove_modules__mutmut_3")
        if resume
        else (
            83,
            412,
            "RuntimeError",
            "agentic_systems._mcp.x__cancel_abandoned__mutmut_3",
        )
    )
    prefix = "sdk240-resume-" if resume else "sdk240-evidence-"
    controls = (0, 58, 674, 1150, 1157) if resume else (0, 148, 1263, 2056, 2068)
    if final19:
        check(part == 0 and not resume and not focal, "invalid final partition")
        prefix = "sdk240-focal19-"
        controls = (0, 1, 2, 15, 17, 18)
    elif focal:
        check(part in (0, 1) and not resume, "invalid focal partition")
        prefix = "sdk240-focal538-"
        controls = (0, 26, 74, 95, 431)
    with retrieve(prefix + str(part), artifacts) as z:
        check(
            sorted(z.namelist())
            == (
                ["attempts.jsonl", "receipt.json"]
                if partial
                else ["attempts.jsonl", "counts.json", "receipt.json"]
            )
            and sum(t.file_size for t in z.infolist()) < 350_000_000,
            "incomplete partition",
        )
        receipt = json.loads(z.read("receipt.json"))
        indexes = list(
            range(
                part, len(cases), 1 if final19 else 2 if focal else 3 if resume else 5
            )
        )
        check(
            receipt["run"]
            == (
                FINAL_RUN
                if final19
                else FOCAL_RUN
                if focal
                else RESUME_RUN
                if resume
                else RUN
            )
            and receipt["commit"]
            == (
                FINAL_SHA
                if final19
                else FOCAL_SHA
                if focal
                else RESUME_SHA
                if resume
                else SHA
            )
            and receipt["indexes"] == indexes
            and receipt["part"] == part
            and receipt["manifest"] == pin
            and receipt["claim"] == cid
            and receipt["lock"]
            == "a384f03bac8ec3e85cd132d628c1639cf150dacb4f0e1f8bcf0b4de248963f72"
            and receipt["image"].endswith(
                "ddec44f5ab04dd68aaee83d7dc9831c964a4bb9e950c89960e60760373fbf54f"
            ),
            "receipt",
        )
        order = [(i, m) for i in controls for m in ("clean", "forced")]
        if partial:
            # Only the recorded prefix ran. Both interrupted attempts consumed a start.
            indexes = indexes[:limit]
            check(indexes[-1] == interrupted, "interruption index")
        order += [(i, "variant") for i in indexes]
        rows = []
        recorded = Counter()
        with z.open("attempts.jsonl") as log:
            for index, mode in order:
                c = cases[index]
                start, end = json.loads(next(log)), json.loads(next(log))
                check(
                    all(
                        x["index"] == index and x["mode"] == mode and x["id"] == c["id"]
                        for x in (start, end)
                    )
                    and start["event"] == "START",
                    "sequence",
                )
                req = json.dumps(dict(case=c, mode=mode), sort_keys=True).encode()
                check(sha(req) == start["request"], "attempt binding")
                if (
                    (resume or focal or final19)
                    and end["event"] == "DEADLINE"
                    and not (partial and index == interrupted)
                ):
                    recorded["TIMEOUT"] += 1
                    rows.append(timeout_row(start, end, log, markers[index]))
                    continue
                check(
                    end["event"]
                    == (
                        "ERROR"
                        if partial and index == interrupted and mode == "variant"
                        else "RESULT"
                    ),
                    "attempt event",
                )
                if end["event"] == "ERROR":
                    check(
                        part == 2
                        and end["error"] == error
                        and start["expected"] == markers[index]
                        and c["id"] == target,
                        "unverified timeout",
                    )
                    rows.append(
                        dict(
                            id=c["id"],
                            index=index,
                            technical="INTERRUPTED",
                            xml="",
                            marker="",
                        )
                    )
                    continue
                r = end["result"]
                check(
                    r["node"] == c["node"]
                    and r["id"] == c["id"]
                    and r["mode"] == mode
                    and r["marker"] == start["expected"],
                    "identity",
                )
                check(
                    r["marker"]
                    == (markers[index] if mode == "variant" else c["source"]),
                    "module marker mismatch",
                )
                xml = base64.b64decode(r["xml_base64"], validate=True)
                check(
                    sha(xml) == r["xml_sha256"]
                    and b"<!DOCTYPE" not in xml
                    and b"<!ENTITY" not in xml,
                    "xml",
                )
                status = (
                    "NO_DISPATCH"
                    if r["observations"] and not r["observations"][0]["hits"]
                    else "INCONCLUSIVE"
                )
                if xml and len(r["observations"]) == 1 and r["loaded"] == [r["marker"]]:
                    (obs,) = r["observations"]
                    root = ET.fromstring(xml)
                    tests = list(root.iter("testcase"))
                    if (
                        len(tests) == 1
                        and obs["node"] == c["node"]
                        and obs["intact"]
                        and obs["hits"] > 0
                    ):
                        (test,) = tests
                        check(
                            test.get("classname").replace(".", "/")
                            + ".py::"
                            + test.get("name")
                            == c["node"],
                            "wrong test",
                        )
                        if test.find("error") is None and test.find("skipped") is None:
                            if r["raw_exit"] == 0 and test.find("failure") is None:
                                status = "PASS"
                            elif (
                                r["raw_exit"] == 1 and len(test.findall("failure")) == 1
                            ):
                                status = "FAILURE_OBSERVED"
                if mode == "clean":
                    check(status == "PASS", "clean control")
                elif mode == "forced":
                    check(
                        status == "FAILURE_OBSERVED"
                        and ("FORCED_DISPATCH_240_" + c["mutant_ast"]).encode() in xml,
                        "forced control",
                    )
                else:
                    recorded[end["outcome"]] += 1
                    check(
                        status == end["outcome"]
                        or {status, end["outcome"]} <= {"NO_DISPATCH", "INCONCLUSIVE"},
                        "observation mismatch",
                    )
                    if status == "FAILURE_OBSERVED":
                        failure = test.find("failure")
                        path, name = c["node"].split("::", 1)
                        (suite,) = root.iter("testsuite")
                        check(
                            suite.get("tests") == "1"
                            and suite.get("errors") == suite.get("skipped") == "0"
                            and suite.get("failures") == "1",
                            "malformed failure",
                        )
                        trace = failure.text or ""
                        if (
                            path not in trace
                            or name.split("[")[0] not in trace
                            or any(
                                x in trace
                                for x in (
                                    "FORCED_DISPATCH_240_",
                                    "network disabled",
                                    "pytest.PytestUnraisableExceptionWarning:",
                                    "pytest.PytestUnhandledThreadExceptionWarning:",
                                    "PermissionError:",
                                    "MemoryError:",
                                    "TimeoutExpired:",
                                    "trial.py:",
                                )
                            )
                        ):
                            status = "REVIEW_CAUSE"
                    rows.append(
                        dict(
                            id=c["id"],
                            index=index,
                            technical=status,
                            xml=r["xml_sha256"],
                            marker=r["marker"],
                        )
                    )
            check(not log.read(1), "additional attempt")
        check(
            (
                len(rows) == limit
                if partial
                else json.loads(z.read("counts.json")) == dict(recorded)
                and sum(recorded.values()) == len(rows)
            ),
            "partition count",
        )
    return rows


def apply(rows, *, include_continuation=False):
    before = {r["id"]: r for r in rows}
    data = inputs(rows)
    cases = data[0]
    decisions = []
    for part in PARTS:
        decisions.extend(audit(part, *data))
    if include_continuation:
        indexes, continuation = remaining(data, decisions)
        for part in PARTS:
            for item in audit(part, *continuation, resume=True):
                item["resume_index"] = item["index"]
                item["index"] = indexes[item["resume_index"]]
                decisions.append(item)
        # Only the 26 scheduled entries after the terminal error lack starts.
        check(
            len(decisions) == 2383
            and set(range(len(cases))) - {item["index"] for item in decisions}
            == set(indexes[1286::3]),
            "campaign coverage",
        )
    check(len({r["id"] for r in decisions}) == len(decisions), "reused attempt")
    counts = Counter(x["technical"] for x in decisions)
    for item in decisions:
        r = before[item["id"]]
        case = cases[item["index"]]
        status = item["technical"]
        verdict = {"FAILURE_OBSERVED": "KILLED", "PASS": "REVIEW_SINGLE_TEST_PASS"}.get(
            status, status
        )
        r.update(
            decision=verdict,
            run=RUN,
            index=item["index"],
            part=item["index"] % 5,
            marker=item["marker"],
            baseline=case["baseline"],
            attempt_xml=item["xml"],
        )
        if "resume_index" in item:
            r.update(
                run=RESUME_RUN,
                resume_index=item["resume_index"],
                part=item["resume_index"] % 3,
            )
        if verdict == "KILLED":
            r["failure_xml"] = item["xml"]
    return dict(counts)
