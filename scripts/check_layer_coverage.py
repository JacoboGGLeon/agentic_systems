"""Report public and engine coverage separately from a source pytest-cov JSON file."""

import json
from pathlib import Path
import sys

BOUNDARIES = {"_engine/integrations/config.py", "_engine/schemas/execution.py"}


def summarize(files):
    layers = {"sdk": [], "engine": [], "engine_boundaries": []}
    found = set()
    for path, report in files.items():
        name = path.replace("\\", "/").split("agentic_systems/", 1)[-1]
        summary = report["summary"]
        layers["engine" if name.startswith("_engine/") else "sdk"].append(summary)
        if name in BOUNDARIES:
            layers["engine_boundaries"].append(summary)
            found.add(name)
    if found != BOUNDARIES or not layers["sdk"]:
        raise ValueError("Expected SDK and both engine boundaries. Use quality/coverage-layers.ini.")
    return {
        layer: {
            "files": len(records),
            "covered": sum(record["covered_lines"] for record in records),
            "statements": sum(record["num_statements"] for record in records),
        }
        for layer, records in layers.items()
    }


if __name__ == "__main__":
    layers = summarize(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["files"])
    print(json.dumps(layers, indent=2))
    boundaries = layers["engine_boundaries"]
    if boundaries["covered"] != boundaries["statements"]:
        raise SystemExit("Uncovered engine validation code. See missing_lines in the coverage report.")
