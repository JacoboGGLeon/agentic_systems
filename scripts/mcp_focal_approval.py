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


BASE = "09c908e63ae40db8d3fb89881c144cf0f855d0ce"
PREFLIGHT = "53196217416"
RECEIPT = "9bd7c38d254c799c990a6504cc753c69e55a25f959f3c4bf9c7ef6474101a132"
BRANCH = "tmp/mcp-async29-240"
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
        or receipt.get("pilot_ids") != ['agentic_systems._mcp.x__profile_session__mutmut_2', 'agentic_systems._mcp.x__profile_session__mutmut_3', 'agentic_systems._mcp.x__profile_session__mutmut_4', 'agentic_systems._mcp.x__profile_session__mutmut_5', 'agentic_systems._mcp.x__profile_session__mutmut_6', 'agentic_systems._mcp.x__profile_session__mutmut_7', 'agentic_systems._mcp.x__profile_session__mutmut_8', 'agentic_systems._mcp.x__profile_session__mutmut_9', 'agentic_systems._mcp.x__profile_session__mutmut_10', 'agentic_systems._mcp.x__profile_session__mutmut_11', 'agentic_systems._mcp.x__profile_session__mutmut_12', 'agentic_systems._mcp.x__profile_session__mutmut_13', 'agentic_systems._mcp.x__profile_session__mutmut_14', 'agentic_systems._mcp.x__profile_session__mutmut_15', 'agentic_systems._mcp.x__profile_session__mutmut_16', 'agentic_systems._mcp.x__profile_session__mutmut_17', 'agentic_systems._mcp.x__profile_session__mutmut_18', 'agentic_systems._mcp.x__profile_session__mutmut_19', 'agentic_systems._mcp.x__profile_session__mutmut_20', 'agentic_systems._mcp.x__profile_session__mutmut_21', 'agentic_systems._mcp.x__profile_session__mutmut_22', 'agentic_systems._mcp.x__profile_session__mutmut_23', 'agentic_systems._mcp.x__profile_session__mutmut_24', 'agentic_systems._mcp.x__profile_session__mutmut_25', 'agentic_systems._mcp.x__profile_session__mutmut_26', 'agentic_systems._mcp.x__profile_session__mutmut_27', 'agentic_systems._mcp.x__profile_session__mutmut_28', 'agentic_systems._mcp.x__profile_session__mutmut_29', 'agentic_systems._mcp.x__profile_session__mutmut_30']
        or receipt["selected4"] != [{'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_2', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_2', 'diff_sha256': 'ecec3c669bc30399e2f6207611ca4001834a51197b1dd8370ca63cfec412b767'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_3', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_3', 'diff_sha256': 'e663926d7431359116cef2b8e78903fbd05e51cab65c90746f5b3f3b93c920bc'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_4', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_4', 'diff_sha256': '6e8123ba7225cff7747adb19901932e93dcf348907ae79cf721e944872360ea8'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_5', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_5', 'diff_sha256': '8b2ef1d06f5658da1f7dec0fc5adebcb3dd12e79043046522c27180fc6cd694d'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_6', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_6', 'diff_sha256': '83987d32555d1b47ef71ed5f62abedce121012e3aaf66d7ab3af5e8243acf898'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_7', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_7', 'diff_sha256': '63acf4653cb586e1cae4a0e2c3bddc52343a0fa56a52974a9b771c35d5f32495'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_8', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_8', 'diff_sha256': '3cc3d290798d170b2140037599060fd3d4c1b5bf29da24f6c076cabb9be54b6c'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_9', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_9', 'diff_sha256': 'f54f43324df15176379084712822211713d566d3b770099cf6f0e4813e7558f5'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_10', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_10', 'diff_sha256': 'b5aba6f270ea1d621d39906f4f50ce16bc18df46d56e9c2caeeee8a6175970e4'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_11', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_11', 'diff_sha256': 'f9abe2afb990d539ae62c1d6c63fdfc748c9a786296073d44339788447dd84b3'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_12', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_12', 'diff_sha256': 'a0443c6013b197c171beee98d6f82bdc2ad32c40211b9893e65d1b42a7b7571a'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_13', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_13', 'diff_sha256': 'af6baad619100c52e193412d5881c33902b94e18cedd27d5ea5c4a6248cc8c85'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_14', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_14', 'diff_sha256': '768a592d60ea14b8a4015931be2ba41e4252a3a15ce4040786e4139596a4fab5'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_15', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_15', 'diff_sha256': '267dd02eee194b2a3e35911dac183d22f23df4371d81c560d21dfe6c077b3aad'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_16', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_16', 'diff_sha256': 'e4451888e7748f26146b075377366a90df89338b1c98f87b96e84d1e63a64f3d'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_17', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_17', 'diff_sha256': 'b6bb430fefb27ed5dff6e7354162216c259e39e0574a06bf2335000206f5f887'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_18', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_18', 'diff_sha256': '3ae4ea697cc9d4733bac890e5534c23cd65200b3141e350eb926d7e9290aeb44'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_19', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_19', 'diff_sha256': '13255356e4d2fbffef40edadafd5a57c7648ac20bf24149c743a320483eccff4'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_20', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_20', 'diff_sha256': '913677474444cabc30e6a61639f325134612d80b924d2febe51f9075456b1454'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_21', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_21', 'diff_sha256': '05fb0d0775b89232884bd73249e1db1c544fb99d145695adfb99a46047a65f39'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_22', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_22', 'diff_sha256': '54e8c78676c36062e923fd4aa3267f3b01a4e00d0c32ab0979f5c5598d460aa0'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_23', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_23', 'diff_sha256': 'f2946e0da3cf28d3dd42b02b88f4a514f9a4161e7d19432e45fcd39b9b93bac8'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_24', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_24', 'diff_sha256': '36d6cf63ee3d5bce3ed3170921f73a894e5bb476e777669ce2505ba597e4bc9a'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_25', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_25', 'diff_sha256': '5bfd4235b9cf04bcbe59a3d60974bd711caffa008915af39c782a732f531dfe5'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_26', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_26', 'diff_sha256': '7ab433d8155269b5a7ae3a1d026efc2471c49d107699fc9a8baed87b4a0534a7'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_27', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_27', 'diff_sha256': '2d8b1dd6522f3c35d840302a6066846c3c83c37d00b80a3476906cde5b2b4b53'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_28', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_28', 'diff_sha256': '56a110be302f945ce70e59b62beea19b38fc0820bc39f7e3ae6f95287130bbdd'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_29', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_29', 'diff_sha256': 'a70d4e244ee056170690c381c988ffe9e83308ce89eb7389acf4c50882040fb5'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_30', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_30', 'diff_sha256': '837dec9dc2e6fe4becbb47363148a041068621523d5a547ac26e42602d46a25f'}]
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
        or bound[0]["id"] != 18423884479
        or bound[0]["digest"]
        != "sha256:cde057aca1afadfe6e09fdecc826539a5b49756751d422af8c1819ce1988e4c5"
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
        "reserved_attempts": 29,
        "reserved_ids": ['agentic_systems._mcp.x__profile_session__mutmut_2', 'agentic_systems._mcp.x__profile_session__mutmut_3', 'agentic_systems._mcp.x__profile_session__mutmut_4', 'agentic_systems._mcp.x__profile_session__mutmut_5', 'agentic_systems._mcp.x__profile_session__mutmut_6', 'agentic_systems._mcp.x__profile_session__mutmut_7', 'agentic_systems._mcp.x__profile_session__mutmut_8', 'agentic_systems._mcp.x__profile_session__mutmut_9', 'agentic_systems._mcp.x__profile_session__mutmut_10', 'agentic_systems._mcp.x__profile_session__mutmut_11', 'agentic_systems._mcp.x__profile_session__mutmut_12', 'agentic_systems._mcp.x__profile_session__mutmut_13', 'agentic_systems._mcp.x__profile_session__mutmut_14', 'agentic_systems._mcp.x__profile_session__mutmut_15', 'agentic_systems._mcp.x__profile_session__mutmut_16', 'agentic_systems._mcp.x__profile_session__mutmut_17', 'agentic_systems._mcp.x__profile_session__mutmut_18', 'agentic_systems._mcp.x__profile_session__mutmut_19', 'agentic_systems._mcp.x__profile_session__mutmut_20', 'agentic_systems._mcp.x__profile_session__mutmut_21', 'agentic_systems._mcp.x__profile_session__mutmut_22', 'agentic_systems._mcp.x__profile_session__mutmut_23', 'agentic_systems._mcp.x__profile_session__mutmut_24', 'agentic_systems._mcp.x__profile_session__mutmut_25', 'agentic_systems._mcp.x__profile_session__mutmut_26', 'agentic_systems._mcp.x__profile_session__mutmut_27', 'agentic_systems._mcp.x__profile_session__mutmut_28', 'agentic_systems._mcp.x__profile_session__mutmut_29', 'agentic_systems._mcp.x__profile_session__mutmut_30'],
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
