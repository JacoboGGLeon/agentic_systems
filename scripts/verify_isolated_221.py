"""Read-only replay of isolated 2.2.1 receipts. Never import the SDK or run a mutant."""

import hashlib
import io
import json
import os
import shutil
from collections import Counter
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
INDEX = "c4ceb61fc3b55aae8d08468b7075c92a18067bf6e2f8e17e6ed62494614888e2"
TREES = {
    "src": "7336eae534f156f56983ec67bffda53e5400b5b7",
    "tests": "63374e9eac3738f3aa727c52a53ddc07297a9270",
    "skills": "bc36eeb221eba1f5845c793e0003d9c07e1a6545",
}
TOTALS = {"total": 2493, "killed": 2486, "equivalent": 7, "unresolved": 0}
MODE = "isolated-cumulative-evidence-2.2.1"
OLD_LINEAGE = "a1eb80dda82ec8ecef5da0c144a1126b034dcdd8e7a710289f348a028cb6f798"
NEW_LINEAGE = "68beb4e5e1b464362991b5e502c71285f0adbad631ddf9d38e43bb707e0d48bf"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def current_files(expected):
    head = git("rev-parse", "HEAD").decode().strip()
    require(head == expected, "wrong revision")
    for name, tree in TREES.items():
        require(
            git("rev-parse", "HEAD:" + name).decode().strip() == tree,
            "unreviewed " + name,
        )
    paths = sorted(expected_paths())
    require(
        not git("status", "--porcelain", "--untracked-files=all", "--", *TREES, *paths),
        "dirty inputs",
    )
    raw = io.BytesIO(
        subprocess.run(
            ["git", "cat-file", "--batch"],
            cwd=ROOT,
            input="".join("HEAD:" + p + "\n" for p in paths).encode(),
            stdout=subprocess.PIPE,
            check=True,
        ).stdout
    )
    result = {}
    for p in paths:
        header = raw.readline().split()
        require(len(header) == 3 and header[1] == b"blob", "missing blob")
        result[p] = digest(raw.read(int(header[2])))
        require(raw.read(1) == b"\n", "invalid blob")
    return result


def expected_paths():
    return set(git("ls-files", "src", "tests").decode().splitlines()) | {
        "mutation-equivalents.json",
        "pyproject.toml",
        "tutorials/_offline.py",
        "scripts/test_offline_214.py",
        "scripts/thread_trace.py",
    }


def check_files(files, current, revision):
    seen = set()
    for key, sha in files.items():
        path = key.replace("tests/focal221/", "tests/current/focal221/")
        if key.startswith(("src/", "tests/")) or path in current:
            # First lineage review matched the message prefix. The follow-up
            # requires full equality; no other source or test drift is accepted.
            if (
                revision == "51f5b881945162faa0a03ebc7b2daf35d6b6746c"
                and key == "tests/focal221/test_lineage_contract.py"
            ):
                require(sha == OLD_LINEAGE, "lineage origin")
                sha = NEW_LINEAGE
            require(current.get(path) == sha, "changed input " + path)
            seen.add(path)
    require(sum(p.startswith("src/") for p in seen) == 105, "SDK scope")
    return seen


def validate_result(row, controls, focus):
    name = row["id"].rsplit("__mutmut_", 1)[0]
    status = row["status"]
    failures = set(row["failures"])
    require(row["guard_events"] == 0 and row["hits"] > 0, "guard or missing dispatch")
    if status == "INCONCLUSIVE":
        require(
            not focus and row["pytest_exit"] == 2 and row["errors_or_skips"] == 1,
            "unexpected collection failure",
        )
        return status
    count = controls["baseline_tests"] - (107 if focus else 0)
    require(
        row["errors_or_skips"] == 0
        and len(failures) == len(row["failures"])
        and row["passed"] + len(failures) == count,
        "incomplete test set",
    )
    witnesses = set(controls["associations"][name])
    if focus:
        witnesses.intersection_update(row["dispatched"])
        require(witnesses, "no focal dispatch")
    if status == "TEST_FAILURE":
        require(row["pytest_exit"] == 1 and failures & witnesses, "no matching failure")
    else:
        require(
            status == "SURVIVED" and row["pytest_exit"] == 0 and not failures,
            "invalid verdict",
        )
    return status


def consume(rows, report, entry, inventory, latest, focus):
    start, *events = rows
    require(
        start["event"] == "start"
        and start["attempt"] == start["workers"] == 1
        and start["revision"] == report["revision"] == entry["revision"]
        and start["run"] == entry["member"].split("-")[0],
        "run identity",
    )
    if focus:
        require(
            start["policy"] == report["files"]["quality/general221-focus.json"],
            "focal policy",
        )
    done = events[-1]["event"] == "complete"
    if done:
        require(events.pop()["containers_remaining"] == 0, "cleanup")
    require(done or (not focus and len(events) % 2 == 1), "interrupted run")
    changed = {}
    for i in range(0, len(events), 2):
        req = events[i]
        key = req["id"]
        require(
            req["event"] == "reserve" and inventory[key] == req["diff_sha256"],
            "reservation",
        )
        require(
            key not in changed
            and (
                latest.get(key) in {"SURVIVED", "INCONCLUSIVE"}
                if focus
                else key not in latest
            ),
            "duplicate or ineligible selection",
        )
        if i + 1 == len(events):
            changed[key] = "INCONCLUSIVE"
            continue
        row = events[i + 1]
        require(row["event"] == "result" and row["id"] == key, "result order")
        changed[key] = validate_result(row, report, focus)
    require(
        len(changed) == entry["count"] and (not done or start["size"] == len(changed)),
        "attempts",
    )
    latest.update(changed)
    return changed


def adjudicate(latest, inventory, policy):
    require(latest.keys() == inventory.keys() and len(latest) == 2493, "inventory")
    pairs = {(v["file"], v["diff_sha256"]) for v in policy["equivalents"]}
    require(
        len(pairs) == len(policy["equivalents"]) == 7
        and all(
            digest(v["reviewed_diff"].encode()) == v["diff_sha256"]
            for v in policy["equivalents"]
        ),
        "policy",
    )

    def module(key):
        return "src/agentic_systems/" + key.split(".")[1] + ".py"

    require(
        Counter(map(module, inventory)) == policy["mutants_by_file"], "module counts"
    )
    require(
        Counter(latest.values()) == {"TEST_FAILURE": 2486, "SURVIVED": 7}, "unresolved"
    )
    require(
        {(module(k), inventory[k]) for k, v in latest.items() if v == "SURVIVED"}
        == pairs,
        "equivalence mismatch",
    )


def verify(commit, folder):
    current = current_files(commit)
    index = (folder / "index.json").read_bytes()
    require(digest(index) == INDEX, "index digest")
    manifest = json.loads(index)
    raw = (folder / "receipts.zip").read_bytes()
    require(digest(raw) == manifest["archive_sha256"], "archive digest")
    policy = git("show", "HEAD:mutation-equivalents.json")
    latest = {}
    tested = set()
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = manifest["receipts"]
        require(
            len(entries) == 37 and archive.namelist() == [e["member"] for e in entries],
            "receipt set",
        )
        for i, entry in enumerate(entries):
            data = archive.read(entry["member"])
            require(digest(data) == entry["sha256"], "receipt hash")
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                report = json.loads(z.read("general221-report.json"))
                rows = [
                    json.loads(line)
                    for line in z.read("general221-ledger.jsonl").splitlines()
                ]
            if i == 0:
                inventory = report["inventory"]
            require(
                report["inventory"] == inventory
                and report["linked_to_smoke"] == 2493
                and report["guard_events"] == report["containers_remaining"] == 0
                and report["clean"]["status"] == "CLEAN"
                and report["clean"]["passed"] == report["baseline_tests"]
                and report["forced"]["status"] == "FORCED_CONFIRMED",
                "preflight controls",
            )
            tested.update(check_files(report["files"], current, report["revision"]))
            if i == 7:
                require(
                    Counter(latest.values())
                    == {"TEST_FAILURE": 1625, "SURVIVED": 863, "INCONCLUSIVE": 5},
                    "initial campaign",
                )
                unresolved = {k for k, v in latest.items() if v == "INCONCLUSIVE"}
            changed = consume(rows, report, entry, inventory, latest, i >= 7)
            if i == 7:
                require(
                    changed.keys() == unresolved
                    and set(changed.values()) == {"TEST_FAILURE"},
                    "five follow-ups",
                )
    require(
        sum(f.startswith("tests/current/focal221/") for f in tested) == 29,
        "focal coverage",
    )
    adjudicate(latest, inventory, json.loads(policy))
    return dict(
        mode=MODE,
        commit=commit,
        index_sha256=INDEX,
        totals=TOTALS,
        receipts=len(entries),
        new_mutations=0,
    )


def check_policy(policy):
    require(
        policy["release"] == "2.2.1"
        and policy["mutation_evidence"]
        == {
            "mode": MODE,
            "index_sha256": INDEX,
            "verifier_sha256": digest(Path(__file__).read_bytes()),
        },
        "unreviewed mutation policy",
    )


def verify_delivery(folder, commit, policy):
    check_policy(policy)
    expected = {
        "index.json",
        "receipts.zip",
        "verified.json",
        "mutation-equivalents.json",
    }
    require(
        {f.name for f in folder.iterdir()} == expected
        and all(f.is_file() and not f.is_symlink() for f in folder.iterdir()),
        "artifact scope",
    )
    require(
        (folder / "mutation-equivalents.json").read_bytes()
        == git("show", "HEAD:mutation-equivalents.json"),
        "approvals",
    )
    report = verify(commit, folder)
    require(
        (folder / "verified.json").read_bytes() == encode(report),
        "wrong verification receipt",
    )
    return report


def encode(report):
    return (json.dumps(report, sort_keys=True, indent=2) + "\n").encode()


def write_receipt(folder, commit):
    source = ROOT / "quality/isolated-221"
    policy = json.loads((ROOT / "release/policy-2.2.1.json").read_bytes())
    check_policy(policy)
    report = verify(commit, source)
    folder.mkdir()
    for name in ("index.json", "receipts.zip"):
        shutil.copyfile(source / name, folder / name)
    (folder / "mutation-equivalents.json").write_bytes(
        git("show", "HEAD:mutation-equivalents.json")
    )
    (folder / "verified.json").write_bytes(encode(report))
    return verify_delivery(folder, commit, policy)


if __name__ == "__main__":
    result = write_receipt(
        Path(os.environ["RUNNER_TEMP"]) / "verified-221", os.environ["GITHUB_SHA"]
    )
    print(json.dumps(result, sort_keys=True))
