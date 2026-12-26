# Unambiguous lm gate · Agentic Systems 2.3.0rc1

Distinguish exact matching from loose textual resemblance.

## Run

Follow the [shared execution guide](../../../docs/EXAMPLES_GUIDE.md). From the repository root:

```bash
python scripts/run_example.py examples/patterns/unambiguous_lm_gate/example.py
```

## Read the implementation

[Open the source](example.py). Start with the Tool body, then its Skill,
state model and Graph. Follow START, node names, conditional routes and END.
The entrypoint runs supplied cases and asserts their outcomes. The assertions
are executable expectations; inspect them before changing the scenario.

## Expected behavior and changes

Distinguish exact matching from loose textual resemblance. The command prints serialized evidence after the
entrypoint assertions pass. An assertion failure exits unsuccessfully; an
intentional business rejection or controlled Tool error can be a passing test
when the example explicitly expects it. Change the supplied input and update
its business assertions together; do not remove checks to obtain PASS.

## Recorded offline result

The following data was observed by the 2026-11-08 review against the pinned
2.1.5 wheel. See the source assertions for the complete checks.

```json
{
  "total": 1,
  "passed": 1,
  "failed": 0,
  "cases": [
    {
      "name": "0",
      "ok": true,
      "input": {
        "answer": "VALID"
      },
      "execution_id": "run-e53eed1b74fb4b8fa262f98a250dd9c6",
      "checks": [
        {
          "ok": true,
          "path": "data"
        }
      ],
      "judge": null
    }
  ]
}
```

## Validation scope

This is a deterministic or configuration-only lesson unless its source explicitly
requires the separate local-service profile. It does not demonstrate a model
reasoning about arbitrary inputs. Current offline review and historical artifact
identities are distinguished in [the review report](../../../docs/NARRATIVE_REVIEW_215.md).
