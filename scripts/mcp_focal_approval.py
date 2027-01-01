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


BASE = "99d5c4c77eea10c874fa65dffb9cab015f9b9907"
PREFLIGHT = "53192641797"
RECEIPT = "9fe6550bfec8d66f3c5db50994707427bdf0737ab5cc0cfe94c5745bc2a7c85c"
BRANCH = "tmp/mcp-memory21-240"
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
        or receipt.get("pilot_ids") != ['agentic_systems._context.xǁMemoryǁremember__mutmut_1', 'agentic_systems._context.xǁMemoryǁremember__mutmut_2', 'agentic_systems._context.xǁMemoryǁremember__mutmut_3', 'agentic_systems._context.xǁMemoryǁremember__mutmut_4', 'agentic_systems._context.xǁMemoryǁremember__mutmut_5', 'agentic_systems._context.xǁMemoryǁremember__mutmut_10', 'agentic_systems._context.xǁMemoryǁremember__mutmut_11', 'agentic_systems._context.xǁMemoryǁremember__mutmut_12', 'agentic_systems._context.xǁMemoryǁremember__mutmut_16', 'agentic_systems._context.xǁMemoryǁremember__mutmut_17', 'agentic_systems._context.xǁMemoryǁremember__mutmut_18', 'agentic_systems._context.xǁMemoryǁremember__mutmut_21', 'agentic_systems._context.xǁMemoryǁremember__mutmut_22', 'agentic_systems._context.xǁMemoryǁremember__mutmut_25', 'agentic_systems._context.xǁMemoryǁremember__mutmut_26', 'agentic_systems._context.xǁMemoryǁremember__mutmut_29', 'agentic_systems._context.xǁMemoryǁremember__mutmut_35', 'agentic_systems._context.xǁMemoryǁremember__mutmut_36', 'agentic_systems._context.xǁMemoryǁremember__mutmut_37', 'agentic_systems._context.xǁMemoryǁremember__mutmut_38', 'agentic_systems._context.xǁMemoryǁremember__mutmut_39']
        or receipt["selected4"] != [{'current_id': 'agentic_systems._context.xǁMemoryǁremember__mutmut_1', 'historical_reference_only': 'agentic_systems._context.xǁMemoryǁremember__mutmut_1', 'diff_sha256': '39e2cd46b4d136a6b8bae22dfdee84f799874b146e689d3665c31b29a964e23d'}, {'current_id': 'agentic_systems._context.xǁMemoryǁremember__mutmut_2', 'historical_reference_only': 'agentic_systems._context.xǁMemoryǁremember__mutmut_2', 'diff_sha256': 'dbea799982e4f89cf85443dc55bfc1eb119f0c3e7d2e9a058866a388c22cb98f'}, {'current_id': 'agentic_systems._context.xǁMemoryǁremember__mutmut_3', 'historical_reference_only': 'agentic_systems._context.xǁMemoryǁremember__mutmut_3', 'diff_sha256': '179bf63c37407c6b4a3a464b8257a5c26133cc550a38be702da450a8f8e94ea5'}, {'current_id': 'agentic_systems._context.xǁMemoryǁremember__mutmut_4', 'historical_reference_only': 'agentic_systems._context.xǁMemoryǁremember__mutmut_4', 'diff_sha256': '84ae3d70c113360811360569b23e55482e23f33c2a6fd2b01cbc2463dd9bc386'}, {'current_id': 'agentic_systems._context.xǁMemoryǁremember__mutmut_5', 'historical_reference_only': 'agentic_systems._context.xǁMemoryǁremember__mutmut_5', 'diff_sha256': '82e993f3f4322f1b8bdddfa7ab7c0d489d18ab2cdf4e2371e46ea5b2e16a5398'}, {'current_id': 'agentic_systems._context.xǁMemoryǁremember__mutmut_10', 'historical_reference_only': 'agentic_systems._context.xǁMemoryǁremember__mutmut_10', 'diff_sha256': 'bff68937e23717293267010ebe0bc3a483dcd12727bd6970b4627894cebba588'}, {'current_id': 'agentic_systems._context.xǁMemoryǁremember__mutmut_11', 'historical_reference_only': 'agentic_systems._context.xǁMemoryǁremember__mutmut_11', 'diff_sha256': 'fc1f859131c7c5192bf0484cfb1e2299950d92b476a3f7f05d5de34cc9d72342'}, {'current_id': 'agentic_systems._context.xǁMemoryǁremember__mutmut_12', 'historical_reference_only': 'agentic_systems._context.xǁMemoryǁremember__mutmut_12', 'diff_sha256': 'd07e6b8ef41f9b9d6a048514cea12109f91e15662dbc040c04b58fcba9b1bf22'}, {'current_id': 'agentic_systems._context.xǁMemoryǁremember__mutmut_16', 'historical_reference_only': 'agentic_systems._context.xǁMemoryǁremember__mutmut_16', 'diff_sha256': 'bb2b07533fdbb691a9491b3e14c281bb166ea2a787c58399162843ff3ad33cb7'}, {'current_id': 'agentic_systems._context.xǁMemoryǁremember__mutmut_17', 'historical_reference_only': 'agentic_systems._context.xǁMemoryǁremember__mutmut_17', 'diff_sha256': '614c955a22539ccd83ef5820a0d2266885b0f00fd20fc3b288921688c27e83d7'}, {'current_id': 'agentic_systems._context.xǁMemoryǁremember__mutmut_18', 'historical_reference_only': 'agentic_systems._context.xǁMemoryǁremember__mutmut_18', 'diff_sha256': 'e059b65ec4905e26d06922e164fa0190aae178ebc316165d2d3c3d504ead5651'}, {'current_id': 'agentic_systems._context.xǁMemoryǁremember__mutmut_21', 'historical_reference_only': 'agentic_systems._context.xǁMemoryǁremember__mutmut_21', 'diff_sha256': '7bea8394702261fa680218c34542b27533da114e9e4960935018df6b0aa39e39'}, {'current_id': 'agentic_systems._context.xǁMemoryǁremember__mutmut_22', 'historical_reference_only': 'agentic_systems._context.xǁMemoryǁremember__mutmut_22', 'diff_sha256': '9d9b82ca327e614f1eeeaa492c066d53bae223dc8ce868d4f263149aa4d9f9bc'}, {'current_id': 'agentic_systems._context.xǁMemoryǁremember__mutmut_25', 'historical_reference_only': 'agentic_systems._context.xǁMemoryǁremember__mutmut_25', 'diff_sha256': 'a629391c22f6c5be479c9d46272136d241b0c4d20ff1ccf4055840e6603f30db'}, {'current_id': 'agentic_systems._context.xǁMemoryǁremember__mutmut_26', 'historical_reference_only': 'agentic_systems._context.xǁMemoryǁremember__mutmut_26', 'diff_sha256': '06c7e055f55daf43ebdd14a5d5bb44a5ecb4d8f61b8ab961e0fa519c9b1cf769'}, {'current_id': 'agentic_systems._context.xǁMemoryǁremember__mutmut_29', 'historical_reference_only': 'agentic_systems._context.xǁMemoryǁremember__mutmut_29', 'diff_sha256': 'b80310b17afa349bb55de04d72c55798c25212a0384d8fe2ac77af702449bbf9'}, {'current_id': 'agentic_systems._context.xǁMemoryǁremember__mutmut_35', 'historical_reference_only': 'agentic_systems._context.xǁMemoryǁremember__mutmut_35', 'diff_sha256': '29caa344844ce32ca0400be5b7d1d0248819514e3961f0537d5577c79148cf32'}, {'current_id': 'agentic_systems._context.xǁMemoryǁremember__mutmut_36', 'historical_reference_only': 'agentic_systems._context.xǁMemoryǁremember__mutmut_36', 'diff_sha256': 'acd317913b19dc7ebde6ab7232fe284c4b2a811ffd7405ce23ca2167175d2203'}, {'current_id': 'agentic_systems._context.xǁMemoryǁremember__mutmut_37', 'historical_reference_only': 'agentic_systems._context.xǁMemoryǁremember__mutmut_37', 'diff_sha256': 'b2a02c00a83caa6b00e968a29ed2fe16abc9ff10af7756a5e72aee0dcb58dddd'}, {'current_id': 'agentic_systems._context.xǁMemoryǁremember__mutmut_38', 'historical_reference_only': 'agentic_systems._context.xǁMemoryǁremember__mutmut_38', 'diff_sha256': '41b806e12bc335d41731d953dced32ffcba935760d366798016746281a1d17af'}, {'current_id': 'agentic_systems._context.xǁMemoryǁremember__mutmut_39', 'historical_reference_only': 'agentic_systems._context.xǁMemoryǁremember__mutmut_39', 'diff_sha256': '724116a81a55278ff874171fa2631a4c393028c6c2cc349c0d0586474e7e566f'}]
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
        or bound[0]["id"] != 18421928271
        or bound[0]["digest"]
        != "sha256:a26f1d82133af21b24388c09b568ea5aaf0007ffce2f981ce13d13c1edc5829b"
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
        "reserved_attempts": 21,
        "reserved_ids": ['agentic_systems._context.xǁMemoryǁremember__mutmut_1', 'agentic_systems._context.xǁMemoryǁremember__mutmut_2', 'agentic_systems._context.xǁMemoryǁremember__mutmut_3', 'agentic_systems._context.xǁMemoryǁremember__mutmut_4', 'agentic_systems._context.xǁMemoryǁremember__mutmut_5', 'agentic_systems._context.xǁMemoryǁremember__mutmut_10', 'agentic_systems._context.xǁMemoryǁremember__mutmut_11', 'agentic_systems._context.xǁMemoryǁremember__mutmut_12', 'agentic_systems._context.xǁMemoryǁremember__mutmut_16', 'agentic_systems._context.xǁMemoryǁremember__mutmut_17', 'agentic_systems._context.xǁMemoryǁremember__mutmut_18', 'agentic_systems._context.xǁMemoryǁremember__mutmut_21', 'agentic_systems._context.xǁMemoryǁremember__mutmut_22', 'agentic_systems._context.xǁMemoryǁremember__mutmut_25', 'agentic_systems._context.xǁMemoryǁremember__mutmut_26', 'agentic_systems._context.xǁMemoryǁremember__mutmut_29', 'agentic_systems._context.xǁMemoryǁremember__mutmut_35', 'agentic_systems._context.xǁMemoryǁremember__mutmut_36', 'agentic_systems._context.xǁMemoryǁremember__mutmut_37', 'agentic_systems._context.xǁMemoryǁremember__mutmut_38', 'agentic_systems._context.xǁMemoryǁremember__mutmut_39'],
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
