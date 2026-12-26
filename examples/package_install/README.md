# Package install · Agentic Systems 2.3.0rc1

Inspect the installed SDK version and public API identity.

## Run

Follow the [shared execution guide](../../docs/EXAMPLES_GUIDE.md). From the repository root:

```bash
python scripts/run_example.py examples/package_install/example.py
```

## Read the implementation

[Open the source](example.py). Start with the Tool body, then its Skill,
state model and Graph. Follow START, node names, conditional routes and END.
The entrypoint runs supplied cases and asserts their outcomes. The assertions
are executable expectations; inspect them before changing the scenario.

## Expected behavior and changes

Inspect the installed SDK version and public API identity. The command prints serialized evidence after the
entrypoint assertions pass. An assertion failure exits unsuccessfully; an
intentional business rejection or controlled Tool error can be a passing test
when the example explicitly expects it. Change the supplied input and update
its business assertions together; do not remove checks to obtain PASS.

## Recorded offline result

The following data was observed by the 2026-11-08 review against the pinned
2.1.8 wheel. See the source assertions for the complete checks.

```json
{
  "input": "installed distribution",
  "process": "Compare metadata, version and public names",
  "output": {
    "version": "2.1.8",
    "public_api": [
      "tool",
      "skill",
      "load_skill",
      "Agent",
      "System",
      "Environment",
      "Eval",
      "RunResult",
      "Context",
      "Memory",
      "pause",
      "runtime",
      "framework",
      "model_artifact",
      "model_server",
      "Graph",
      "START",
      "END",
      "Command",
      "Send",
      "__version__"
    ]
  }
}
```

## Validation scope

This is a deterministic or configuration-only lesson unless its source explicitly
requires the separate local-service profile. It does not demonstrate a model
reasoning about arbitrary inputs. Current offline review and historical artifact
identities are distinguished in [the review report](../../docs/NARRATIVE_REVIEW_215.md).
