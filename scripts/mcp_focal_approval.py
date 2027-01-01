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


BASE = "fbabcc046b544db335ae0c397636e7e955167958"
PREFLIGHT = "53107465627"
RECEIPT = "0a5da4dc41ee70d415580912dfb4e474918033a873c5c1bdeac35052a95c5987"
BRANCH = "tmp/mcp-json-240"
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
        or receipt.get("pilot_ids") != ['agentic_systems._mcp.xǁ_Clientǁtool__mutmut_87', 'agentic_systems._mcp.xǁ_Clientǁtool__mutmut_88', 'agentic_systems._mcp.xǁ_Clientǁtool__mutmut_89']
        or receipt["selected4"] != [{'current_id': 'agentic_systems._mcp.x__validate__mutmut_21', 'historical_reference_only': 'agentic_systems._mcp.x__validate__mutmut_21', 'diff_sha256': '4b62b5ef982d361e87f0d2168db9c48128151493e6f91cf873b3e87c2ec4b43e'}, {'current_id': 'agentic_systems._mcp.xǁ_Clientǁtool__mutmut_87', 'historical_reference_only': 'agentic_systems._mcp.xǁ_Clientǁtool__mutmut_87', 'diff_sha256': 'eb5007abe0f5d22d7bc53884933c618b2871fd3697e87fc141e76fceca95bd4f'}, {'current_id': 'agentic_systems._mcp.xǁ_Clientǁtool__mutmut_88', 'historical_reference_only': 'agentic_systems._mcp.xǁ_Clientǁtool__mutmut_88', 'diff_sha256': '42889e5457ac6ea8dc43e2ddf43bd60d8bfe1d6ec4ec12cd5e82a68e478510c6'}, {'current_id': 'agentic_systems._mcp.xǁ_Clientǁtool__mutmut_89', 'historical_reference_only': 'agentic_systems._mcp.xǁ_Clientǁtool__mutmut_89', 'diff_sha256': 'a528bc27bc40a358a0643d40154559cdc2c0999d4522b9a5945923aec8651244'}]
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
        or bound[0]["id"] != 18388243400
        or bound[0]["digest"]
        != "sha256:6a26a2d0a1d84fc334756e1e66bb1e81ca765e4bc6bcb6d7898b5bc2d1af003d"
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
        "reserved_attempts": 3,
        "reserved_ids": ['agentic_systems._mcp.xǁ_Clientǁtool__mutmut_87', 'agentic_systems._mcp.xǁ_Clientǁtool__mutmut_88', 'agentic_systems._mcp.xǁ_Clientǁtool__mutmut_89'],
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
