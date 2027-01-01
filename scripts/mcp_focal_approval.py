"""Trusted parent approval/one-use budget reservation. No container token."""

import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import time
import sys

ROOT = Path(__file__).resolve().parents[1]


BASE = "e6ca4e57cd650d04a8be123312c775c933e2b816"
PREFLIGHT = "53184422149"
RECEIPT = "27a531f4a26a31b8f27fa2a081d3269c62e6b3043fc6328f386ae7c4bf65ea22"
BRANCH = "tmp/mcp-native6-240"
WORKFLOW = ".github/workflows/mcp-preflight-only.yml"
BINDING = "quality/mcp-isolation-binding.json"
PARENTS = ("scripts/mcp_focal_approval.py", "scripts/mcp_focal_parent.py")


def preflight_binding():
    """Only this reviewed direct child may consume the parent preflight."""

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, timeout=10)

    parent = git("rev-parse", "HEAD^").decode().strip()
    if (
        parent != BASE
        or git("rev-parse", "HEAD").decode().strip() != os.environ["GITHUB_SHA"]
        or git("show", "-s", "--format=%P", "HEAD").decode().strip() != BASE
        or set(
            git("diff", "--no-renames", "--name-only", BASE, "HEAD")
            .decode()
            .splitlines()
        )
        != {WORKFLOW, BINDING, *PARENTS}
    ):
        raise RuntimeError("unexpected pilot ancestry or changes")
    original = git("show", BASE + ":" + BINDING)
    expected = original
    for path in PARENTS:
        old = hashlib.sha256(git("show", BASE + ":" + path)).hexdigest().encode()
        new = hashlib.sha256((ROOT / path).read_bytes()).hexdigest().encode()
        if expected.count(old) != 1 or new == old:
            raise RuntimeError("unexpected helper change")
        expected = expected.replace(old, new)
    if expected != (ROOT / BINDING).read_bytes():
        raise RuntimeError("pilot binding delta denied")
    return hashlib.sha256(original).hexdigest()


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
        or expected != RECEIPT
        or receipt["commit"] != BASE
        or receipt["attempts"] != []
        or receipt.get("pilot_ids") != ['agentic_systems._tools.x_load_skill__mutmut_58', 'agentic_systems._tools.x_load_skill__mutmut_7', 'agentic_systems._tools.x_tool__mutmut_17', 'agentic_systems._tools.x_tool__mutmut_20', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_15', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_16']
        or receipt["selected4"] != [{'current_id': 'agentic_systems._tools.x_load_skill__mutmut_58', 'historical_reference_only': 'agentic_systems._tools.x_load_skill__mutmut_58', 'diff_sha256': 'da24d622d579f116c00a899bab8d916f0e5bf14109fbf511f9a757d6b41ea223'}, {'current_id': 'agentic_systems._tools.x_load_skill__mutmut_7', 'historical_reference_only': 'agentic_systems._tools.x_load_skill__mutmut_7', 'diff_sha256': '14fcb5294585acbcb2afb0aa4998255e576bbdaff621400b7d006f56c1f13fb8'}, {'current_id': 'agentic_systems._tools.x_tool__mutmut_17', 'historical_reference_only': 'agentic_systems._tools.x_tool__mutmut_17', 'diff_sha256': '18451a8ce884e939b6a85f81930a5b8a9d27900ce98178970f9ac99f86e29d5a'}, {'current_id': 'agentic_systems._tools.x_tool__mutmut_20', 'historical_reference_only': 'agentic_systems._tools.x_tool__mutmut_20', 'diff_sha256': '7f3f4177ec4a2b9dc0fe35331852b3dafc329701fb00a5acdb2b78de8a760c65'}, {'current_id': 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_15', 'historical_reference_only': 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_15', 'diff_sha256': 'b292f564267d39670248d4845f4876c5d26f1f8105b65e91e190e83340c4c517'}, {'current_id': 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_16', 'historical_reference_only': 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_16', 'diff_sha256': '29a5459bf3b76c3eb7b8df72fb5caebd56ff8f53f582b46e0022de21f6bd6bc9'}]
        or receipt["bindings"]["binding_sha256"] != preflight_binding()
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
    if (
        repo != "JacoboGGLeon/agentic_systems"
        or os.environ["GITHUB_EVENT_NAME"] != "push"
        or os.environ["GITHUB_REF"] != "refs/heads/" + BRANCH
        or os.environ["APPROVED_PREFLIGHT_SHA"] != RECEIPT
        or os.environ["APPROVED_PREFLIGHT_RUN_ID"] != PREFLIGHT
    ):
        raise RuntimeError("unexpected pilot origin")
    preflight_binding()
    previous_run = os.environ["APPROVED_PREFLIGHT_RUN_ID"]
    if not re.fullmatch(r"\d+", previous_run):
        raise RuntimeError("preflight run identity")
    run = api(f"/repos/{repo}/actions/runs/{previous_run}")
    if (
        run["head_sha"] != BASE
        or run["head_branch"] != BRANCH
        or run["run_attempt"] != 1
        or run["status"] != "completed"
        or run["conclusion"] != "success"
        or run["event"] != "push"
        or run["path"] != WORKFLOW
    ):
        raise RuntimeError("preflight run provenance rejected")
    artifacts = api(f"/repos/{repo}/actions/runs/{previous_run}/artifacts")["artifacts"]
    bound = [
        a for a in artifacts if a["name"] == "mcp-focal-preflight" and not a["expired"]
    ]
    if (
        len(bound) != 1
        or bound[0]["id"] != 18419876232
        or bound[0]["digest"]
        != "sha256:f91e8051e57c4918a592004664aca74251ec1dfa39a9cdedd7ecabcd8f7b4a43"
    ):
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
        "reserved_attempts": 6,
        "reserved_ids": ['agentic_systems._tools.x_load_skill__mutmut_58', 'agentic_systems._tools.x_load_skill__mutmut_7', 'agentic_systems._tools.x_tool__mutmut_17', 'agentic_systems._tools.x_tool__mutmut_20', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_15', 'agentic_systems._tools.xǁ_Toolǁ_to_engine__mutmut_16'],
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
    main(origin_only="--verify-origin" in sys.argv)
