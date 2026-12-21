"""Validate current catalog declarations, paths and truthful acceptance scope."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def check():
    catalog = json.loads((ROOT / "examples/catalog.json").read_text(encoding="utf-8"))
    entries = catalog["entries"]
    ids = [entry["id"] for entry in entries]
    assert len(ids) == len(set(ids)), "Duplicate catalog ID"
    primary_by_source = {}
    for entry in entries:
        assert entry["purpose"] and entry["sources"], entry["id"]
        primary = entry["primary_source"]
        variants = entry["variants"]
        assert entry["profile"] in catalog["execution_profiles"], entry["id"]
        assert set(entry["related_examples"]) <= set(ids) - {entry["id"]}, entry["id"]
        assert primary not in variants and len(set(variants)) == len(variants), entry["id"]
        for path in [primary, *variants]:
            assert (ROOT / path).is_file(), path
        executable = entry.get("entrypoint")
        if executable:
            assert executable in [primary, *variants], entry["id"]
            source = (ROOT / executable).read_text(encoding="utf-8")
            assert primary_by_source.setdefault(source, primary) == primary, entry["id"]
        command = entry["command"]
        if entry["profile"] == "notebook":
            assert primary.endswith(".ipynb") and command is None, entry["id"]
        elif entry["profile"] == "protocols":
            assert executable.replace("/", ".").removesuffix(".py") in command, entry["id"]
        else:
            prefix = "python scripts/run_example.py "
            assert command.startswith(prefix) and command[len(prefix):] in [primary, *variants], entry["id"]
        for source in entry["sources"]:
            target = source["target"]
            if not target.startswith(("https://", "http://")):
                assert (ROOT / target.split("#")[0]).exists(), (entry["id"], target)
        validation = entry.get("validation", {})
        if validation.get("entrypoint"):
            assert (ROOT / validation["entrypoint"]).is_file(), entry["id"]
        # Historical acceptance has its own version/hash. This check never
        # promotes it to a new wheel or claims an external service is usable.
    return {"entries": len(entries), "inference_executed": False}


if __name__ == "__main__":
    print(json.dumps(check()))
