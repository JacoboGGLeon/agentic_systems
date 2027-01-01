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
        "reserved_attempts": 294,
        "reserved_ids": ['agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_1', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_2', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_3', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_4', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_5', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_6', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_7', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_8', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_9', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_10', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_11', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_12', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_13', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_14', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_15', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_16', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_17', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_18', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_19', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_20', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_21', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_22', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_23', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_24', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_25', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_26', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_27', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_28', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_29', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_30', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_31', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_32', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_33', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_34', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_35', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_36', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_37', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_38', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_39', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_40', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_41', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_42', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_43', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_44', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_45', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_46', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_47', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_48', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_49', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_50', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_51', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_52', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_53', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_54', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_55', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_56', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_57', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_58', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_59', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_60', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_61', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_62', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_63', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_64', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_65', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_66', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_67', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_68', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_69', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_70', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_71', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_72', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_73', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_74', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_75', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_76', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_77', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_78', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_79', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_80', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_81', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_82', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_83', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_84', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_85', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_86', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_87', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_88', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_89', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_90', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_91', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_92', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_93', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_94', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_95', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_96', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_97', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_98', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_99', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_100', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_101', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_102', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_103', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_104', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_105', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_106', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_107', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_108', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_109', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_110', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_111', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_112', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_113', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_114', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_115', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_116', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_117', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_118', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_119', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_124', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_125', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_126', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_127', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_128', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_129', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_130', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_131', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_132', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_133', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_134', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_135', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_140', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_145', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_146', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_147', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_148', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_149', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_150', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_151', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_152', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_153', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_154', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_159', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_160', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_161', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_162', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_163', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_164', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_165', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_166', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_167', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_168', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_169', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_173', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_174', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_175', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_176', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_177', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_179', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_180', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_181', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_182', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_183', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_184', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_185', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_186', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_187', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_188', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_189', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_190', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_191', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_192', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_193', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_194', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_195', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_196', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_197', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_202', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_203', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_204', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_205', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_206', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_207', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_208', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_209', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_210', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_211', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_212', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_213', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_214', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_215', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_216', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_217', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_218', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_219', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_220', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_221', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_222', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_223', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_224', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_225', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_226', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_227', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_228', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_229', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_230', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_231', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_232', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_233', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_234', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_235', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_236', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_237', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_238', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_239', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_244', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_249', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_250', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_251', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_252', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_253', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_254', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_255', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_256', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_257', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_258', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_259', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_260', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_261', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_262', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_263', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_264', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_265', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_270', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_271', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_272', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_273', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_274', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_275', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_276', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_277', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_278', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_279', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_280', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_281', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_282', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_283', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_284', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_285', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_286', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_287', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_288', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_289', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_290', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_291', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_292', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_293', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_294', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_295', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_296', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_297', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_298', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_299', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_300', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_301', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_302', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_303', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_304', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_305', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_306', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_307', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_308', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_309', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_310', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_311', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_312', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_313', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_314', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_315', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_316', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_317', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_318', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_319', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_320', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_321', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_322', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_323', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_324', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_325', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_326', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_327', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_328', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_329', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_330'],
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
