"""Check the active learning contract without rewriting notebooks or captures."""
import argparse
import ast
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def inventory():
    with (ROOT / "docs/inventory/active-notebooks.csv").open(encoding="utf-8", newline="") as stream:
        lessons = list(csv.DictReader(stream))
    # Keep the original validated inventory byte-for-byte intact.
    with (ROOT / "docs/inventory/additional-notebooks.csv").open(encoding="utf-8", newline="") as stream:
        lessons.extend(csv.DictReader(stream))
    return lessons


def validate_code(tree, public, *, tutorial, allow_async_client=False):
    attributes = set()
    calls = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id == "toolkit" and isinstance(node.ctx, ast.Store):
            raise ValueError("shadowed toolkit")
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "toolkit":
            if node.attr not in public:
                raise ValueError(f"unknown public name toolkit.{node.attr}")
            attributes.add(node.attr)
        if not tutorial:
            continue
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if (allow_async_client and isinstance(node, ast.ImportFrom) and node.module == "openai"
                    and [a.name for a in node.names] == ["AsyncOpenAI"]):
                continue
            modules = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            if any(m.split(".")[0] in {"openai", "boto3", "requests", "httpx", "subprocess"} for m in modules):
                raise ValueError("direct provider or process access")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            calls.add(node.func.attr)
            if node.func.attr in {"invoke", "ainvoke"}:
                raise ValueError("manual graph execution")
            if node.func.attr == "RunResult" and (
                node.args or len(node.keywords) != 1 or node.keywords[0].arg is not None
            ):
                raise ValueError("expected RunResult reconstruction from evidence")
    return attributes, calls


def check_lesson(row, public):
    path = ROOT / row["path"]
    if row["id"] == "NB34":  # The time-series lesson locates its installed package.
        public = public | {"__file__"}
    tutorial = path.is_relative_to(ROOT / "tutorials")
    cells = json.loads(path.read_text(encoding="utf-8"))["cells"]
    ids = {cell["id"] for cell in cells}
    if not all(ids) or len(ids) != len(cells) or not all("".join(c["source"]).strip() for c in cells):
        raise ValueError("missing content or duplicate cell id")
    skipped = []
    executed = assertions = 0
    used, calls = set(), set()
    for index, cell in enumerate(cells):
        if cell["cell_type"] != "code":
            continue
        tree = ast.parse("".join(cell["source"]), filename=f"{path}:{index}")
        tags = cell.get("metadata", {}).get("tags", [])
        names, methods = validate_code(
            tree, public, tutorial=tutorial, allow_async_client=row["id"] == "NB14" and "live" in tags,
        )
        used.update(names)
        calls.update(methods)
        excluded = next((t for t in tags if t in {"live", "local-service", "target-required"}), None)
        if excluded:
            skipped.append(f"{index}={excluded}")
        else:
            executed += 1
            assertions += sum(isinstance(node, ast.Assert) for node in ast.walk(tree))
    if " ".join(skipped) != row["skipped_zero_based"] or executed != int(row["executed_cells"]):
        raise ValueError(f"{path}: offline execution boundary changed")
    if assertions < int(row["offline_assertions"]):
        raise ValueError(f"{path}: lost offline assertions")
    if tutorial and not calls.intersection({"run", "arun"}):
        raise ValueError(f"{path}: missing public execution route")
    if path.parent.name == "providers" and not {"Agent", "runtime", "framework", "tool", "skill"} <= used:
        raise ValueError(f"{path}: incomplete provider route")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Validate only (the default)")
    parser.parse_args()
    import agentic_systems as toolkit

    for row in inventory():
        check_lesson(row, set(toolkit.__all__))


if __name__ == "__main__":
    main()
