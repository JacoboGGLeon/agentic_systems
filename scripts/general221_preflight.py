"""Verify the preflight before one fixed partition of the general campaign."""

from collections import Counter
import base64
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import tomllib
import xml.etree.ElementTree as ET

import general221_campaign as campaign
import general221_focal as focal

from general221_worker import CONTROL, STEMS, TESTS
from native221_campaign import bind_image, classify
from native221_preflight import (
    IMAGE,
    LOCK,
    ROOT,
    build,
    cleanup,
    isolated,
    sha,
    unique_object,
    validate_lock,
    verify_member,
)

BASE = "9d5b9eae6f2961e93629cd124aa6e4e1e83e1022"
INPUT = "quality/general221-inputs.json"
PIN = "88cc99fedfd4c14ce3a918c3448cd39b2f59d0c3e054445b4db0694c2d961369"
COUNTS = dict(zip(STEMS, (408, 609, 1476)))
PARENT = "7e1da2d982cdd8d3858ba574e19305367c002c1c"
START = "faf4c0b4a02db2907674c6422c8ae715bc2f186d"
FENCE = "1574ba7506af004fa2f2f7f23613d9b026141328"
PREFLIGHT = "16d209f1d8ee9209df68a607f6e275b60c5031cb"
FIVE = "341c57d033181844fd980f532829b5435ae67eb8"
LINEAGE = "51f5b881945162faa0a03ebc7b2daf35d6b6746c"
DIAGNOSTIC = "fa3ec4bab7ea9a23af7257b46fe7bd6de1d9dbb1"
ACTOR_PARENT = "35f8e7ef8ffbbe51f97349fcaa3696c2e2851018"
CONTRACT_PARENT = "35d13fb00aec294a568c8f674d184cf88ed39975"
OPTIONS_PARENT = "f75b7705ae3637fee46d19e5f0fb6e85e0ff96ed"
ENGINE_PARENT = "a50d5506178fdbd26e06e711954e5426fc143c1d"
TRACE_PARENT = "8ff2ff9942e7a8d688b5f0351c00079d9a5cdecf"
SERVER_PARENT = "3fadb70c56dafabac5ff44aba9b54e76379d1880"
INVARIANTS_PARENT = "5157259540b2dc5daedd46dc12ad0f88d7b7705a"
CONSTRUCTION_PARENT = "09ed12759d879802692db200b21760dade504eda"
COMPOSITE_PARENT = "74784b3e4c662a82ddedc95bf091e2352db9cf74"
RENDER_PARENT = "8e3b8a6f16b919d62fbed43f34a4af2adb8cc80d"
CHILD_PARENT = "ed74364552674fda1a28e9f0b5e9f9ac5117cf00"
REDACT_PARENT = "916f9d96c070765e0b357e5fbda950eecfc35555"
TRANSLATION_PARENT = "cfaf87cab08238255602e58cbc11e51b9ed5604d"
LEASE_PARENT = "4933c1c8c869c1bc242b4ae9c63a5a4b53044083"
RUNTIME_OPTIONS_PARENT = "7f28719293d7ea2a0cd038175c558a5889003a87"
EXPLAIN_PARENT = "f89b409cdca84a4f6170c21f9029420da4bf4ec0"
EXPORT_PARENT = "99935a46282687c28b5f986ab1249d35915b8c5a"
INSPECTION_PARENT = "674f8b6b5ba1f9b2402c6578ed634d815b4d28ad"
ARTIFACT_PARENT = "8e13e6c3eaf5544bb241648aa9f645084c54d82d"
POLICY_PARENT = "d8f8278a36b2bd1557e197e9cfb3a85d097c1e5e"
PROMPT_PARENT = "64000cdfad2c7ac01be23fdabd53b52049a0185a"
AUTH_PARENT = "8e7ef413a669acb591596c127ce2dc6a394d106b"
SERVER_VIEW_PARENT = "aa25d7eb275af34522bbcad5420359183f069e8c"
JSON_DATA_PARENT = "5f0200cf14ff1c1c41b58690c228751925b7a70b"
VALIDATION_EXPORT_PARENT = "51ed6c60757396c6180203f7a4aebc859e1d33fa"
APPROVED = "08e634fa2b8a76567c422c7083be0cd8af25ebcb"
GENERAL = "6884cf6f09737a68f4e53e8affa247171b0de94b"
FIRST = "48a60592045ba1358aa636a00b14b4ebf27710bb"
# Frozen ID -> diff map from preflight 52682797456.
INVENTORY_SHA = "14c5f8c8ed57e6c58a6f595e99172671d4a8df20e7f4c29dc7f5496a9e249f64"
# test_resources imports these helpers at collection time.
PROJECT_TESTS = {t.partition("::")[0] for t in TESTS} | {
    "tests/v214_graph/test_graph_contracts.py"
}
CHANGES = {
    INPUT,
    ".github/workflows/general221-preflight.yml",
    "scripts/general221_preflight.py",
    "scripts/general221_worker.py",
    "scripts/test_general221.py",
}
CAMPAIGN = (CHANGES - {INPUT}) | {
    "scripts/native221_campaign.py",
    "scripts/general221_campaign.py",
}
INITIAL = {
    INPUT,
    ".github/workflows/general221-preflight.yml",
    "scripts/general221_preflight.py",
    "scripts/general221_worker.py",
    "scripts/test_general221.py",
    "scripts/native221_campaign.py",
    "scripts/native221_preflight.py",
    "scripts/native221_worker.py",
    "scripts/native221_os.py",
    "scripts/native221_probe.py",
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, timeout=30)


def validate_policy(policy, config, info):
    expected = {
        f"src/agentic_systems/{stem}.py": count for stem, count in COUNTS.items()
    }
    require(policy["versions"] == {"mutmut": "3.8.1", "python": "3.14.8"}, "versions")
    require(policy["mutants_by_file"] == expected, "scope counts")
    require(
        policy["source_sha256"] == {k: info["files"][k] for k in expected},
        "scope hashes",
    )
    require(
        sorted(config["only_mutate"]) == sorted(expected)
        and config["mutate_only_covered_lines"] is True
        and config["pytest_add_cli_args_test_selection"]
        == ["tests/v214_graph", "tests/grammar214", "tests/current"],
        "test selection",
    )
    require(set(info["coverage"]) == set(expected), "coverage scope")
    for path, record in info["coverage"].items():
        require(
            set(record) == {"covered", "excluded", "missing"} and record["covered"],
            "coverage",
        )
        for values in record.values():
            require(
                values == sorted(set(values))
                and all(type(v) is int and v > 0 for v in values),
                "invalid lines",
            )
        require(
            not set(record["covered"]).intersection(record["missing"]), "line collision"
        )
    require(
        info["sealed_policy_sha256"] == info["files"]["mutation-equivalents.json"],
        "sealed reference drift",
    )
    pairs = set()
    for row in policy["equivalents"]:
        require(
            row["file"] in expected
            and row["reason"].strip()
            and sha(row["reviewed_diff"].encode()) == row["diff_sha256"],
            "equivalence provenance",
        )
        pairs.add((row["file"], row["diff_sha256"]))
    require(len(pairs) == len(policy["equivalents"]) == 7, "equivalence inventory")
    return pairs


def requirements(original, replacement):
    # Same reviewed dependency closure as native221 except the official tool wheel.
    raw, count = re.subn(
        r"(?m)^mutmut==3[.]10[.]0 [^\n]*\n(?:    --hash=[^\n]*\n)+",
        lambda _: replacement,
        original,
    )
    require(
        count == 1 and len(re.findall(r"(?m)^\S+==", raw)) == 63, "dependency inventory"
    )
    validate_lock(
        raw,
        {
            "mutmut": "3.8.1",
            "pytest": "9.2.0",
            "jsonschema": "4.26.0",
            "urllib3": "2.8.1",
            "libcst": "1.10.0",
        },
    )
    return raw.encode()


def verify_inputs():
    policy = focal.load(ROOT)
    updates = {
        ".github/workflows/general221-preflight.yml",
        "scripts/general221_preflight.py",
        "scripts/general221_focal.py",
        focal.PATH,
        policy["tests"],
    }
    prior_updates = (updates - {policy["tests"]}) | {
        "tests/focal221/test_lineage_contract.py"
    }
    require(
        sys.version_info[:3] == (3, 14, 8) and sys.implementation.name == "cpython",
        "python",
    )
    require(
        git("rev-parse", "HEAD").decode().strip() == os.environ["GITHUB_SHA"]
        and git("show", "-s", "--format=%P", "HEAD").decode().strip() == APPROVED
        and git("show", "-s", "--format=%P", APPROVED).decode().strip()
        == VALIDATION_EXPORT_PARENT
        and git("show", "-s", "--format=%P", VALIDATION_EXPORT_PARENT).decode().strip()
        == JSON_DATA_PARENT
        and git("show", "-s", "--format=%P", JSON_DATA_PARENT).decode().strip()
        == SERVER_VIEW_PARENT
        and git("show", "-s", "--format=%P", SERVER_VIEW_PARENT).decode().strip()
        == AUTH_PARENT
        and git("show", "-s", "--format=%P", AUTH_PARENT).decode().strip()
        == PROMPT_PARENT
        and git("show", "-s", "--format=%P", PROMPT_PARENT).decode().strip()
        == POLICY_PARENT
        and git("show", "-s", "--format=%P", POLICY_PARENT).decode().strip()
        == ARTIFACT_PARENT
        and git("show", "-s", "--format=%P", ARTIFACT_PARENT).decode().strip()
        == INSPECTION_PARENT
        and git("show", "-s", "--format=%P", INSPECTION_PARENT).decode().strip()
        == EXPORT_PARENT
        and git("show", "-s", "--format=%P", EXPORT_PARENT).decode().strip()
        == EXPLAIN_PARENT
        and git("show", "-s", "--format=%P", EXPLAIN_PARENT).decode().strip()
        == RUNTIME_OPTIONS_PARENT
        and git("show", "-s", "--format=%P", RUNTIME_OPTIONS_PARENT).decode().strip()
        == LEASE_PARENT
        and git("show", "-s", "--format=%P", LEASE_PARENT).decode().strip()
        == TRANSLATION_PARENT
        and git("show", "-s", "--format=%P", TRANSLATION_PARENT).decode().strip()
        == REDACT_PARENT
        and git("show", "-s", "--format=%P", REDACT_PARENT).decode().strip()
        == CHILD_PARENT
        and git("show", "-s", "--format=%P", CHILD_PARENT).decode().strip()
        == RENDER_PARENT
        and git("show", "-s", "--format=%P", RENDER_PARENT).decode().strip()
        == COMPOSITE_PARENT
        and git("show", "-s", "--format=%P", COMPOSITE_PARENT).decode().strip()
        == CONSTRUCTION_PARENT
        and git("show", "-s", "--format=%P", CONSTRUCTION_PARENT).decode().strip()
        == INVARIANTS_PARENT
        and git("show", "-s", "--format=%P", INVARIANTS_PARENT).decode().strip()
        == SERVER_PARENT
        and git("show", "-s", "--format=%P", SERVER_PARENT).decode().strip()
        == TRACE_PARENT
        and git("show", "-s", "--format=%P", TRACE_PARENT).decode().strip()
        == ENGINE_PARENT
        and git("show", "-s", "--format=%P", ENGINE_PARENT).decode().strip()
        == OPTIONS_PARENT
        and git("show", "-s", "--format=%P", OPTIONS_PARENT).decode().strip()
        == CONTRACT_PARENT
        and git("show", "-s", "--format=%P", CONTRACT_PARENT).decode().strip()
        == ACTOR_PARENT
        and git("show", "-s", "--format=%P", ACTOR_PARENT).decode().strip()
        == DIAGNOSTIC
        and git("show", "-s", "--format=%P", DIAGNOSTIC).decode().strip() == LINEAGE
        and git("show", "-s", "--format=%P", LINEAGE).decode().strip() == FIVE
        and git("show", "-s", "--format=%P", FIVE).decode().strip() == GENERAL
        and git("show", "-s", "--format=%P", GENERAL).decode().strip() == FENCE
        and git("show", "-s", "--format=%P", FENCE).decode().strip() == PARENT
        and git("show", "-s", "--format=%P", PARENT).decode().strip() == START
        and git("show", "-s", "--format=%P", START).decode().strip() == PREFLIGHT
        and git("show", "-s", "--format=%P", PREFLIGHT).decode().strip() == FIRST
        and git("show", "-s", "--format=%P", FIRST).decode().strip() == BASE
        and set(git("diff", "--name-only", BASE, FIRST).decode().splitlines())
        == INITIAL
        and set(git("diff", "--name-only", FIRST, PREFLIGHT).decode().splitlines())
        == CHANGES
        and set(git("diff", "--name-only", PREFLIGHT, START).decode().splitlines())
        == CAMPAIGN
        and set(git("diff", "--name-only", START, PARENT).decode().splitlines())
        == CAMPAIGN - {"scripts/general221_worker.py", "scripts/native221_campaign.py"}
        and set(git("diff", "--name-only", PARENT, FENCE).decode().splitlines())
        == CAMPAIGN - {"scripts/general221_worker.py", "scripts/native221_campaign.py"}
        and set(git("diff", "--name-only", FENCE, GENERAL).decode().splitlines())
        == CAMPAIGN - {"scripts/general221_worker.py", "scripts/native221_campaign.py"}
        and set(git("diff", "--name-only", GENERAL, FIVE).decode().splitlines())
        == (updates - {policy["tests"]})
        | {
            "tests/focal221/test_declarations_and_json.py",
            "scripts/general221_worker.py",
            "scripts/test_general221_focal.py",
        }
        and set(git("diff", "--name-only", FIVE, LINEAGE).decode().splitlines())
        == prior_updates
        | {"scripts/general221_worker.py", "scripts/native221_worker.py"}
        and set(git("diff", "--name-only", LINEAGE, DIAGNOSTIC).decode().splitlines())
        == prior_updates
        and set(git("diff", "--name-only", APPROVED, "HEAD").decode().splitlines())
        == updates
        and set(
            git("diff", "--name-only", VALIDATION_EXPORT_PARENT, APPROVED)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]}) | {"tests/focal221/test_validation_export.py"}
        and set(
            git("diff", "--name-only", JSON_DATA_PARENT, VALIDATION_EXPORT_PARENT)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]}) | {"tests/focal221/test_result_json.py"}
        and set(
            git("diff", "--name-only", SERVER_VIEW_PARENT, JSON_DATA_PARENT)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]}) | {"tests/focal221/test_server_inspection.py"}
        and set(
            git("diff", "--name-only", AUTH_PARENT, SERVER_VIEW_PARENT)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]}) | {"tests/focal221/test_runtime_inspection.py"}
        and set(
            git("diff", "--name-only", PROMPT_PARENT, AUTH_PARENT).decode().splitlines()
        )
        == (updates - {policy["tests"]}) | {"tests/focal221/test_prompt_budget.py"}
        and set(
            git("diff", "--name-only", POLICY_PARENT, PROMPT_PARENT)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]}) | {"tests/focal221/test_policy_validation.py"}
        and set(
            git("diff", "--name-only", ARTIFACT_PARENT, POLICY_PARENT)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]})
        | {"tests/focal221/test_model_artifact_options.py"}
        and set(
            git("diff", "--name-only", INSPECTION_PARENT, ARTIFACT_PARENT)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]})
        | {"tests/focal221/test_framework_inspection.py"}
        and set(
            git("diff", "--name-only", EXPORT_PARENT, INSPECTION_PARENT)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]}) | {"tests/focal221/test_run_evidence.py"}
        and set(
            git("diff", "--name-only", EXPLAIN_PARENT, EXPORT_PARENT)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]})
        | {"tests/focal221/test_lineage_explanation.py"}
        and set(
            git("diff", "--name-only", RUNTIME_OPTIONS_PARENT, EXPLAIN_PARENT)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]}) | {"tests/focal221/test_runtime_options.py"}
        and set(
            git("diff", "--name-only", LEASE_PARENT, RUNTIME_OPTIONS_PARENT)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]})
        | {"tests/focal221/test_actor_session_budget.py"}
        and set(
            git("diff", "--name-only", TRANSLATION_PARENT, LEASE_PARENT)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]})
        | {"tests/focal221/test_runtime_translation.py"}
        and set(
            git("diff", "--name-only", REDACT_PARENT, TRANSLATION_PARENT)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]}) | {"tests/focal221/test_evidence_redaction.py"}
        and set(
            git("diff", "--name-only", CHILD_PARENT, REDACT_PARENT)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]}) | {"tests/focal221/test_child_recording.py"}
        and set(
            git("diff", "--name-only", RENDER_PARENT, CHILD_PARENT)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]}) | {"tests/focal221/test_lineage_render.py"}
        and set(
            git("diff", "--name-only", COMPOSITE_PARENT, RENDER_PARENT)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]}) | {"tests/focal221/test_composite_result.py"}
        and set(
            git("diff", "--name-only", CONSTRUCTION_PARENT, COMPOSITE_PARENT)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]})
        | {"tests/focal221/test_result_construction.py"}
        and set(
            git("diff", "--name-only", INVARIANTS_PARENT, CONSTRUCTION_PARENT)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]}) | {"tests/focal221/test_run_invariants.py"}
        and set(
            git("diff", "--name-only", SERVER_PARENT, INVARIANTS_PARENT)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]}) | {"tests/focal221/test_server_declaration.py"}
        and set(
            git("diff", "--name-only", TRACE_PARENT, SERVER_PARENT)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]}) | {"tests/focal221/test_trace_selection.py"}
        and set(
            git("diff", "--name-only", ENGINE_PARENT, TRACE_PARENT)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]}) | {"tests/focal221/test_engine_conversion.py"}
        and set(
            git("diff", "--name-only", OPTIONS_PARENT, ENGINE_PARENT)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]})
        | {"tests/focal221/test_framework_option_boundaries.py"}
        and set(
            git("diff", "--name-only", CONTRACT_PARENT, OPTIONS_PARENT)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]}) | {"tests/focal221/test_contract_selection.py"}
        and set(
            git("diff", "--name-only", ACTOR_PARENT, CONTRACT_PARENT)
            .decode()
            .splitlines()
        )
        == (updates - {policy["tests"]})
        | {"tests/focal221/test_actor_bridge_contract.py"}
        and set(
            git("diff", "--name-only", DIAGNOSTIC, ACTOR_PARENT).decode().splitlines()
        )
        == (updates - {policy["tests"]})
        | {
            "scripts/general221_worker.py",
            "tests/focal221/test_human_results_contract.py",
        }
        and not git("diff", "--name-only", "HEAD"),
        "unexpected revision",
    )
    verify_member(ROOT, INPUT, PIN)
    info = json.loads((ROOT / INPUT).read_bytes(), object_pairs_hook=unique_object)
    require(info["parent"] == BASE, "wrong candidate")
    files = info["files"].copy()
    for path in INITIAL | CHANGES | CAMPAIGN | updates:
        files[path] = sha(git("show", "HEAD:" + path))
    for path, digest in files.items():
        verify_member(ROOT, path, digest)
    require(files[policy["tests"]] == policy["source"], "wrong focal test")
    for prefix in ("src/", "tests/current/", "tests/grammar214/", "tests/v214_graph/"):
        expected = {p for p in files if p.startswith(prefix) and p.endswith(".py")}
        require(
            expected == set(git("ls-files", prefix + "*.py").decode().splitlines()),
            "file list",
        )
    policy = json.loads(
        (ROOT / "mutation-equivalents.json").read_bytes(),
        object_pairs_hook=unique_object,
    )
    config = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["mutmut"]
    pairs = validate_policy(policy, config, info)
    lock = requirements((ROOT / LOCK).read_text(), info["tool_lock"])
    return files, info, pairs, lock


def inventory(rows, pairs):
    counts, diffs, found = Counter(), {}, Counter()
    for row in rows:
        name, digest = row["id"], row["diff_sha256"]
        match = re.fullmatch(
            r"agentic_systems[.](_[a-z]+)[.]x[\w\u01c1]+__mutmut_[1-9][0-9]*", name
        )
        require(
            match
            and match[1] in COUNTS
            and name not in diffs
            and re.fullmatch("[a-f0-9]{64}", digest),
            "catalogue row",
        )
        stem = match[1]
        counts[stem] += 1
        diffs[name] = digest
        key = (f"src/agentic_systems/{stem}.py", digest)
        if key in pairs:
            found[key] += 1
    require(
        counts == COUNTS and found == Counter(pairs), "count or reviewed diff drift"
    )
    require(
        sha(json.dumps(diffs, sort_keys=True).encode()) == INVENTORY_SHA,
        "ID or diff changed since original preflight",
    )
    return diffs


def original(reply, nodes, *, additional=0):
    data = base64.b64decode(reply["xml"], validate=True)
    require(
        reply["offline_profile"] == "urllib3-2.8.1-offline-no-ipv6-probe"
        and len(data) <= 1048576
        and b"<!" not in data,
        "baseline envelope",
    )
    cases = ET.fromstring(data).findall(".//testcase")
    actual = sorted(
        c.get("classname", "").split(".")[-1] + "::" + c.get("name", "") for c in cases
    )
    require(
        actual == nodes
        and len(set(actual)) == 107 + additional
        and all(
            c.find(x) is None for c in cases for x in ("failure", "error", "skipped")
        ),
        "baseline nodes",
    )
    return sha(data)


def links(associations, diffs, nodes):
    functions = {k.rsplit("__mutmut_", 1)[0] for k in diffs}
    require(
        set(associations) == functions
        and all(
            v and v == sorted(set(v)) and set(v) <= set(nodes)
            for v in associations.values()
        ),
        "unexpected association",
    )
    require(
        {k.split(".")[1] for k in associations} == set(STEMS), "missing module evidence"
    )
    return sum(k.rsplit("__mutmut_", 1)[0] in associations for k in diffs)


def collect_inventory(name, pairs, *, review=None):
    """Keep each syntax response below its own hard envelope. Never retry a module."""
    hashes, payload, rows = {}, {}, []
    for stem in STEMS:
        part = isolated(name, "catalogue", module=stem)
        require(
            part["module"] == stem
            and set(part["generated_hashes"]) == set(part["payload"]) == {stem}
            and re.fullmatch("[a-f0-9]{64}", part["generated_hashes"][stem])
            and len(part["rows"]) == COUNTS[stem]
            and all(
                row["id"].startswith(f"agentic_systems.{stem}.") for row in part["rows"]
            ),
            f"catalogue drift in {stem}",
        )
        hashes.update(part["generated_hashes"])
        payload.update(part["payload"])
        rows.extend(part["rows"])
    diffs = inventory(rows, pairs)
    if review is not None:
        for row in rows:
            if "review_diff" in row:
                diff = row["review_diff"]
                require(
                    isinstance(diff, str)
                    and len(diff) <= 16384
                    and sha(diff.encode()) == diffs[row["id"]],
                    "unverified review diff",
                )
                review[row["id"]] = diff
    return hashes, payload, diffs


def preflight(name, policy):
    files, info, pairs, lock = verify_inputs()
    nodes = sorted(info["baseline_nodes"] + policy["nodes"])
    extra = {
        "focal.json": json.dumps(
            {
                "targets": [policy["tests"], *policy["reuse"]],
                "review_ids": sorted(policy["selected"]),
            }
        ).encode(),
        "general221_worker.py": (ROOT / "scripts/general221_worker.py").read_bytes(),
        "native221-mutmut.json": json.dumps(
            {"python_files": info["python_files"]}
        ).encode(),
        "coverage.json": json.dumps(info["coverage"]).encode(),
    }
    require(
        sha(extra["general221_worker.py"]) == files["scripts/general221_worker.py"],
        "entry drift",
    )
    with tempfile.TemporaryDirectory() as tmp:
        build(
            Path(tmp),
            name,
            files,
            requirements=lock,
            project_tests=PROJECT_TESTS
            | {policy["tests"]}
            | {s.partition("::")[0] for s in policy["reuse"]},
            extra_files=extra,
        )
    baseline = original(
        isolated(name, "baseline"), nodes, additional=len(policy["nodes"])
    )
    print("Original control passed", len(nodes), flush=True)
    review = {}
    hashes, payload, diffs = collect_inventory(name, pairs, review=review)
    require(set(review) == set(policy["selected"]), "wrong review set")
    require(hashes == campaign.GENERATED, "generated code drift")
    print(
        "Syntax inventory matched", len(diffs), "reviewed pairs", len(pairs), flush=True
    )
    bind_image(
        name,
        {"manifest": files, "generated_hashes": hashes},
        payload,
        STEMS,
        selection_ids=focal.selection(policy, diffs),
    )
    clean = isolated(name, "clean", identity="")
    checked = classify(clean, "clean", "", nodes)
    associations = clean["associations"]
    linked = links(associations, diffs, nodes)
    control = Path(TESTS[0]).stem + "::" + CONTROL
    forced = isolated(name, "forced", identity="fail")
    sentinel = classify(forced, "forced", "fail", nodes, control=control)
    require(forced["failed"] == 1 and forced["passed"] == 0, "forced outcome")
    return dict(
        scope="GENERAL221_PREFLIGHT_ONLY",
        candidate=BASE,
        revision=os.environ["GITHUB_SHA"],
        input_sha256=PIN,
        lock_sha256=sha(lock),
        image=IMAGE,
        files=files,
        baseline_tests=len(nodes),
        baseline_xml_sha256=baseline,
        clean=checked,
        forced=sentinel,
        guard_events=0,
        generated_hashes=hashes,
        inventory=diffs,
        reviewed_diffs=review,
        historical_pairs_matched=len(pairs),
        coverage_origin=info["coverage_run"],
        associations=associations,
        linked_to_smoke=linked,
        outside_smoke=len(diffs) - linked,
        execution_authorized=False,
        mutants_executed=0,
    )


def main():
    run = os.environ["GITHUB_RUN_ID"]
    require(
        re.fullmatch("[0-9]+", run) and os.environ["GITHUB_RUN_ATTEMPT"] == "1",
        "one attempt only",
    )
    name = f"native221-preflight-{run}-1"
    if sys.argv[1:] == ["--cleanup"]:
        cleanup(name)
        return
    require(
        sys.argv[1:] == ["--focal"]
        and os.environ.get("APPROVED_PARENT") == APPROVED
        and os.environ["GITHUB_EVENT_NAME"] == "push"
        and os.environ["GITHUB_REF"] == "refs/heads/tmp/native221-catalogue"
        and os.environ["GITHUB_REPOSITORY"] == "JacoboGGLeon/agentic_systems",
        "wrong invocation",
    )
    policy = focal.load(ROOT)
    receipt = preflight(name, policy)
    cleanup(name)
    receipt["containers_remaining"] = 0
    with (Path(os.environ["RUNNER_TEMP"]) / "general221-report.json").open("x") as f:
        json.dump(receipt, f, sort_keys=True)
    print(
        "PASS preflight only; zero executed. Linked to smoke:",
        receipt["linked_to_smoke"],
        flush=True,
    )
    nodes = json.loads((ROOT / INPUT).read_bytes())["baseline_nodes"]
    focal.controls(receipt, policy, nodes)
    focal.run(
        receipt,
        policy,
        lambda identity: isolated(name, "mutant", identity=identity),
        lambda: cleanup(name),
    )


if __name__ == "__main__":
    main()
