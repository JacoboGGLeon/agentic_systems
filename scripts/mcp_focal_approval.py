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


BASE = "9a549ec388792da7c34b9e7e9d870ac2874a35be"
PREFLIGHT = "53231373579"
RECEIPT = "32e09e889ce81c4a8fedff59ea54088df22a7489e695c0ee4e7d97f4e04e9b1e"
BRANCH = "tmp/mcp-240-m22-json"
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
        or receipt.get("pilot_ids") != ['agentic_systems._mcp.x__json_bytes__mutmut_50', 'agentic_systems._mcp.x__json_bytes__mutmut_55', 'agentic_systems._mcp.x__json_bytes__mutmut_57', 'agentic_systems._mcp.x__json_bytes__mutmut_59']
        or receipt["selected4"] != [{'current_id': 'agentic_systems._mcp.x__json_bytes__mutmut_50', 'historical_reference_only': 'agentic_systems._mcp.x__json_bytes__mutmut_50', 'diff_sha256': '2b3e537f32a951b0c7c3ad0d20ce4a0312a981e43e1056c8c6b9f170a186a338'}, {'current_id': 'agentic_systems._mcp.x__json_bytes__mutmut_55', 'historical_reference_only': 'agentic_systems._mcp.x__json_bytes__mutmut_55', 'diff_sha256': '8d42fbf7d9ee5ef779e0f5a5a9cbd665dab0bec38691e9632717abb92a9f1d17'}, {'current_id': 'agentic_systems._mcp.x__json_bytes__mutmut_57', 'historical_reference_only': 'agentic_systems._mcp.x__json_bytes__mutmut_57', 'diff_sha256': '1753da0710246bcf515649adc8019117189f168c4a30533ebc2b79e828f89832'}, {'current_id': 'agentic_systems._mcp.x__json_bytes__mutmut_59', 'historical_reference_only': 'agentic_systems._mcp.x__json_bytes__mutmut_59', 'diff_sha256': '020f201ded70535917d75b664bf7fbd89eb9a5cd8c6862135270abf3591ac7e3'}]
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
        or bound[0]["id"] != 18438690903
        or bound[0]["digest"]
        != "sha256:a41023ab6c75e685f2cd439c917d5ddece510a30d85a161758236c6ce0aab372"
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
        "reserved_attempts": 4,
        "reserved_ids": ['agentic_systems._mcp.x__json_bytes__mutmut_50', 'agentic_systems._mcp.x__json_bytes__mutmut_55', 'agentic_systems._mcp.x__json_bytes__mutmut_57', 'agentic_systems._mcp.x__json_bytes__mutmut_59'],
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
