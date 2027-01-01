"""Trusted parent approval/one-use budget reservation. No container token."""

import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import time
import sys

ROOT = Path(__file__).resolve().parents[1]


def api(path):
    connection = http.client.HTTPSConnection("api.github.com", timeout=15)
    try:
        connection.request(
            "GET",
            path,
            headers={
                "Authorization": "Bearer " + os.environ["GH_READ_TOKEN"],
                "Accept": "application/vnd.github+json",
                "User-Agent": "mcp-focal-parent",
            },
        )
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError("GitHub approval metadata unavailable")
        data = response.read(1048577)
        if len(data) > 1048576:
            raise RuntimeError("GitHub metadata limit")
        return json.loads(data)
    finally:
        connection.close()


def previous_receipt():
    expected = os.environ["APPROVED_PREFLIGHT_SHA"]
    if not re.fullmatch("[a-f0-9]{64}", expected):
        raise RuntimeError("receipt SHA required")
    data = (
        Path(os.environ["RUNNER_TEMP"]) / "mcp-approved-preflight/receipt.json"
    ).read_bytes()
    if len(data) > 1048576 or hashlib.sha256(data).hexdigest() != expected:
        raise RuntimeError("receipt bytes drift")
    receipt = json.loads(data)
    if (
        receipt["status"] != "PREFLIGHT_COMPLETE_NOT_PILOT_APPROVAL"
        or receipt["commit"] != os.environ["GITHUB_SHA"]
    ):
        raise RuntimeError("preflight status/commit mismatch")
    now = time.time()
    if (
        not receipt["created_epoch"] <= now + 300
        or not now < receipt["expires_epoch"] <= receipt["created_epoch"] + 21600
    ):
        raise RuntimeError("preflight receipt expired/invalid")
    return receipt


def main(origin_only=False):
    cfg = json.loads((ROOT / "quality/mcp-isolation-binding.json").read_text())
    if (
        not cfg["pilot_enabled"]
        or not cfg["approved_reviewer_ids"]
        or os.environ.get("GITHUB_JOB") != "pilot"
        or os.environ.get("GITHUB_RUN_ATTEMPT") != "1"
    ):
        raise RuntimeError("pilot separately reviewed enablement absent")
    repo = os.environ["GITHUB_REPOSITORY"]
    if not re.fullmatch("[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        raise RuntimeError("repository identity")
    reviews = api(f"/repos/{repo}/actions/runs/{os.environ['GITHUB_RUN_ID']}/approvals")
    approved = [
        r
        for r in reviews
        if r.get("state") == "approved"
        and r.get("user", {}).get("id") in cfg["approved_reviewer_ids"]
        and any(e.get("name") == "mcp-focal-pilot" for e in r.get("environments", []))
    ]
    if not approved:
        raise RuntimeError("actual required human approval history absent")
    previous_run = os.environ["APPROVED_PREFLIGHT_RUN_ID"]
    if not re.fullmatch(r"\d+", previous_run):
        raise RuntimeError("preflight run identity")
    run = api(f"/repos/{repo}/actions/runs/{previous_run}")
    if (
        run["head_sha"] != os.environ["GITHUB_SHA"]
        or run["status"] != "completed"
        or run["conclusion"] != "success"
        or run["event"] != "workflow_dispatch"
        or run["path"] != ".github/workflows/mcp-isolation-preflight.yml"
    ):
        raise RuntimeError("preflight run provenance rejected")
    artifacts = api(f"/repos/{repo}/actions/runs/{previous_run}/artifacts")["artifacts"]
    bound = [
        a for a in artifacts if a["name"] == "mcp-focal-preflight" and not a["expired"]
    ]
    if len(bound) != 1:
        raise RuntimeError("preflight artifact missing/ambiguous")
    if origin_only:
        return
    previous_receipt()
    name = "mcp-focal-claim-" + os.environ["APPROVED_PREFLIGHT_SHA"]
    for page in range(1, 101):
        artifacts = api(f"/repos/{repo}/actions/artifacts?per_page=100&page={page}")[
            "artifacts"
        ]
        if any(a["name"] == name for a in artifacts):
            raise RuntimeError("budget already reserved; no replay")
        if len(artifacts) < 100:
            break
    else:
        raise RuntimeError("cannot establish unused budget")
    claim = {
        "approved_preflight_sha256": os.environ["APPROVED_PREFLIGHT_SHA"],
        "commit": os.environ["GITHUB_SHA"],
        "run_id": os.environ["GITHUB_RUN_ID"],
        "attempt": os.environ["GITHUB_RUN_ATTEMPT"],
        "reserved_attempts": 166,
        "reserved_ids": ['agentic_systems._context.x__encode__mutmut_11', 'agentic_systems._context.x__encode__mutmut_12', 'agentic_systems._context.x__encode__mutmut_3', 'agentic_systems._context.x__encode__mutmut_4', 'agentic_systems._context.x__encode__mutmut_6', 'agentic_systems._context.x__encode__mutmut_7', 'agentic_systems._context.x__encode__mutmut_8', 'agentic_systems._context.x__scope_context__mutmut_13', 'agentic_systems._context.x__scope_context__mutmut_51', 'agentic_systems._context.xǁContextǁ__init____mutmut_14', 'agentic_systems._context.xǁContextǁ__init____mutmut_15', 'agentic_systems._context.xǁContextǁ__init____mutmut_16', 'agentic_systems._context.xǁContextǁ__init____mutmut_17', 'agentic_systems._context.xǁContextǁ__init____mutmut_4', 'agentic_systems._context.xǁContextǁ__init____mutmut_42', 'agentic_systems._context.xǁContextǁ__init____mutmut_43', 'agentic_systems._context.xǁContextǁ__init____mutmut_5', 'agentic_systems._context.xǁContextǁ__init____mutmut_51', 'agentic_systems._context.xǁContextǁ__init____mutmut_52', 'agentic_systems._context.xǁContextǁ__init____mutmut_6', 'agentic_systems._context.xǁContextǁ__init____mutmut_7', 'agentic_systems._context.xǁMemoryǁ__init____mutmut_1', 'agentic_systems._context.xǁMemoryǁ__init____mutmut_10', 'agentic_systems._context.xǁMemoryǁ__init____mutmut_14', 'agentic_systems._context.xǁMemoryǁ__init____mutmut_5', 'agentic_systems._context.xǁMemoryǁ__init____mutmut_6', 'agentic_systems._context.xǁMemoryǁ__init____mutmut_7', 'agentic_systems._context.xǁMemoryǁ__init____mutmut_8', 'agentic_systems._context.xǁMemoryǁ__init____mutmut_9', 'agentic_systems._context.xǁMemoryǁ_snapshot__mutmut_2', 'agentic_systems._context.xǁMemoryǁ_view_in__mutmut_11', 'agentic_systems._context.xǁMemoryǁ_view_in__mutmut_5', 'agentic_systems._context.xǁMemoryǁ_view_in__mutmut_6', 'agentic_systems._context.xǁMemoryǁremember__mutmut_13', 'agentic_systems._context.xǁMemoryǁremember__mutmut_14', 'agentic_systems._context.xǁMemoryǁremember__mutmut_15', 'agentic_systems._context.xǁMemoryǁremember__mutmut_19', 'agentic_systems._context.xǁMemoryǁremember__mutmut_20', 'agentic_systems._context.xǁMemoryǁremember__mutmut_23', 'agentic_systems._context.xǁMemoryǁremember__mutmut_24', 'agentic_systems._context.xǁMemoryǁremember__mutmut_27', 'agentic_systems._context.xǁMemoryǁremember__mutmut_28', 'agentic_systems._context.xǁMemoryǁremember__mutmut_30', 'agentic_systems._context.xǁMemoryǁremember__mutmut_31', 'agentic_systems._context.xǁMemoryǁremember__mutmut_32', 'agentic_systems._context.xǁMemoryǁremember__mutmut_33', 'agentic_systems._context.xǁMemoryǁremember__mutmut_34', 'agentic_systems._context.xǁMemoryǁremember__mutmut_6', 'agentic_systems._context.xǁMemoryǁremember__mutmut_7', 'agentic_systems._context.xǁMemoryǁremember__mutmut_8', 'agentic_systems._context.xǁMemoryǁremember__mutmut_9', 'agentic_systems._doctor.x__probe__mutmut_24', 'agentic_systems._doctor.x__probe__mutmut_68', 'agentic_systems._doctor.x__probe__mutmut_71', 'agentic_systems._doctor.x__probe__mutmut_72', 'agentic_systems._doctor.x__probe__mutmut_76', 'agentic_systems._doctor.x__probe__mutmut_77', 'agentic_systems._doctor.x__probe__mutmut_81', 'agentic_systems._doctor.x__probe__mutmut_83', 'agentic_systems._doctor.x__requirements__mutmut_15', 'agentic_systems._doctor.x__requirements__mutmut_16', 'agentic_systems._doctor.x__requirements__mutmut_20', 'agentic_systems._doctor.x__requirements__mutmut_21', 'agentic_systems._doctor.x__requirements__mutmut_22', 'agentic_systems._doctor.x__requirements__mutmut_23', 'agentic_systems._doctor.x__requirements__mutmut_26', 'agentic_systems._doctor.x__requirements__mutmut_41', 'agentic_systems._doctor.x__requirements__mutmut_42', 'agentic_systems._doctor.x__requirements__mutmut_52', 'agentic_systems._doctor.x__requirements__mutmut_54', 'agentic_systems._doctor.x__requirements__mutmut_63', 'agentic_systems._doctor.x__requirements__mutmut_64', 'agentic_systems._doctor.x__requirements__mutmut_73', 'agentic_systems._doctor.x__requirements__mutmut_8', 'agentic_systems._tools.x_load_skill__mutmut_17', 'agentic_systems._tools.x_load_skill__mutmut_18', 'agentic_systems._tools.x_load_skill__mutmut_19', 'agentic_systems._tools.x_load_skill__mutmut_2', 'agentic_systems._tools.x_load_skill__mutmut_20', 'agentic_systems._tools.x_load_skill__mutmut_3', 'agentic_systems._tools.x_load_skill__mutmut_31', 'agentic_systems._tools.x_load_skill__mutmut_4', 'agentic_systems._tools.x_load_skill__mutmut_70', 'agentic_systems._tools.x_load_skill__mutmut_71', 'agentic_systems._tools.x_load_skill__mutmut_72', 'agentic_systems._tools.x_load_skill__mutmut_75', 'agentic_systems._tools.x_load_skill__mutmut_76', 'agentic_systems._tools.x_load_skill__mutmut_77', 'agentic_systems._tools.x_skill__mutmut_1', 'agentic_systems._tools.x_skill__mutmut_10', 'agentic_systems._tools.x_skill__mutmut_15', 'agentic_systems._tools.x_skill__mutmut_16', 'agentic_systems._tools.x_skill__mutmut_17', 'agentic_systems._tools.x_skill__mutmut_18', 'agentic_systems._tools.x_skill__mutmut_21', 'agentic_systems._tools.x_skill__mutmut_26', 'agentic_systems._tools.x_skill__mutmut_27', 'agentic_systems._tools.x_skill__mutmut_28', 'agentic_systems._tools.x_skill__mutmut_29', 'agentic_systems._tools.x_skill__mutmut_3', 'agentic_systems._tools.x_skill__mutmut_33', 'agentic_systems._tools.x_skill__mutmut_7', 'agentic_systems._tools.x_skill__mutmut_8', 'agentic_systems._tools.x_skill__mutmut_9', 'agentic_systems._tools.x_tool__mutmut_25', 'agentic_systems._tools.x_tool__mutmut_26', 'agentic_systems._tools.x_tool__mutmut_27', 'agentic_systems._tools.x_tool__mutmut_28', 'agentic_systems._tools.x_tool__mutmut_30', 'agentic_systems._tools.x_tool__mutmut_37', 'agentic_systems._tools.x_tool__mutmut_38', 'agentic_systems._tools.x_tool__mutmut_39', 'agentic_systems._tools.x_tool__mutmut_40', 'agentic_systems._tools.x_tool__mutmut_5', 'agentic_systems._tools.x_tool__mutmut_54', 'agentic_systems._tools.x_tool__mutmut_55', 'agentic_systems._tools.x_tool__mutmut_56', 'agentic_systems._tools.x_tool__mutmut_57', 'agentic_systems._tools.x_tool__mutmut_58', 'agentic_systems._tools.x_tool__mutmut_6', 'agentic_systems._tools.x_tool__mutmut_7', 'agentic_systems._tools.x_tool__mutmut_8', 'agentic_systems._tools.xǁ_Skillǁ_to_engine__mutmut_10', 'agentic_systems._tools.xǁ_Skillǁ_to_engine__mutmut_11', 'agentic_systems._tools.xǁ_Skillǁ_to_engine__mutmut_12', 'agentic_systems._tools.xǁ_Skillǁ_to_engine__mutmut_13', 'agentic_systems._tools.xǁ_Skillǁ_to_engine__mutmut_14', 'agentic_systems._tools.xǁ_Skillǁ_to_engine__mutmut_3', 'agentic_systems._tools.xǁ_Skillǁ_to_engine__mutmut_4', 'agentic_systems._tools.xǁ_Skillǁ_to_engine__mutmut_5', 'agentic_systems._tools.xǁ_Skillǁ_to_engine__mutmut_6', 'agentic_systems._tools.xǁ_Skillǁ_to_engine__mutmut_9', 'agentic_systems._tools.xǁ_Skillǁinspect__mutmut_1', 'agentic_systems._tools.xǁ_Skillǁinspect__mutmut_11', 'agentic_systems._tools.xǁ_Skillǁinspect__mutmut_12', 'agentic_systems._tools.xǁ_Skillǁinspect__mutmut_13', 'agentic_systems._tools.xǁ_Skillǁinspect__mutmut_2', 'agentic_systems._tools.xǁ_Skillǁinspect__mutmut_3', 'agentic_systems._tools.xǁ_Skillǁinspect__mutmut_4', 'agentic_systems._tools.xǁ_Toolǁ__call____mutmut_13', 'agentic_systems._tools.xǁ_Toolǁ__call____mutmut_14', 'agentic_systems._tools.xǁ_Toolǁ__call____mutmut_17', 'agentic_systems._tools.xǁ_Toolǁ__call____mutmut_19', 'agentic_systems._tools.xǁ_Toolǁ__call____mutmut_21', 'agentic_systems._tools.xǁ_Toolǁ__call____mutmut_22', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_36', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_43', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_44', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_45', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_46', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_52', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_53', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_54', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_55', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_58', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_59', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_67', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_70', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_73', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_76', 'agentic_systems._tools.xǁ_Toolǁinspect__mutmut_3', 'agentic_systems._tools.xǁ_Toolǁinspect__mutmut_4', 'agentic_systems._tools.xǁ_Toolǁinspect__mutmut_5', 'agentic_systems._tools.xǁ_Toolǁinspect__mutmut_6', 'agentic_systems._tools.xǁ_Toolǁinspect__mutmut_7', 'agentic_systems._tools.xǁ_Toolǁrun__mutmut_5'],
        "expires_epoch": time.time() + 21600,
    }
    with (Path(os.environ["RUNNER_TEMP"]) / "mcp-focal-claim.json").open("x") as stream:
        json.dump(claim, stream)


def confirm_uploaded_claim():
    if os.environ.get("GITHUB_RUN_ATTEMPT") != "1":
        raise RuntimeError("run retry denied")
    repo, run = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_RUN_ID"]
    if not re.fullmatch("[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo) or not run.isdecimal():
        raise RuntimeError("run identity")
    name = "mcp-focal-claim-" + os.environ["APPROVED_PREFLIGHT_SHA"]
    artifacts = api(f"/repos/{repo}/actions/runs/{run}/artifacts")["artifacts"]
    found = [a for a in artifacts if a["name"] == name and not a["expired"]]
    if len(found) != 1 or not found[0].get("digest", "").startswith("sha256:"):
        raise RuntimeError("uploaded reservation not confirmed by server")
    (Path(os.environ["RUNNER_TEMP"]) / "mcp-focal-claim-confirmed.json").write_text(
        json.dumps(
            {
                "artifact_id": found[0]["id"],
                "artifact_digest": found[0]["digest"],
                "run_id": run,
            }
        )
    )


if __name__ == "__main__":
    raise SystemExit("preflight revision cannot issue a budget claim")
