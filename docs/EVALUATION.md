# Independent evaluation · 2.3.0rc1

The [local checkout](../INSTALL.md#run-this-checkout) accepts a Tool, Agent, System or Environment. The original PyPI 2.1.11 wheel supports the last three. To follow this page on that wheel, run the setup and skip to the Skill example.

## Set up one operation

```python
import agentic_systems as toolkit

@toolkit.tool
def increment(value: int) -> dict:
    return {"value": value + 1}

cases = ({"input": {"value": 3}, "expected": {"data": {"value": 4}}},)
```

## Test the Tool directly

Use this checkout for this section. Compilation prepares the cases. Each executed case calls the public `Tool.run` once. The Tool inherits the active Context and deadline. A deadline cannot interrupt a running Python function or undo external effects.

```python
direct = toolkit.Eval("operation", unit=increment, cases=cases).compile()
report = direct.run()
assert report.ok and report.usage["tool_calls"] == 1
assert report.usage["inference_requests"] == 0
```

The operation can succeed while a check rejects it. Follow the case's execution ID to inspect the original value and event.

```python
def require_five(result, case):
    return {"ok": result.data["value"] == 5, "issues": ["Expected 5"]}

rejected = toolkit.Eval("review", unit=increment, cases=cases, checks=(require_five,)).run()
row = rejected.data["cases"][0]
actual = next(node for node in rejected.walk() if node.execution_id == row["execution_id"])
assert not rejected.ok and row["checks"][-1]["issues"] == ["Expected 5"]
assert actual.ok and actual.data == {"value": 4}
assert actual.tool_events[0].name == "increment" and actual.tool_events[0].ok
assert rejected.check_invariants().ok
assert toolkit.RunResult(**rejected.evidence()).evidence() == rejected.evidence()
```

If a check raises, prior decisions remain in `row["checks"]` and the exception appears in `rejected.errors`. A failed judge parser leaves the original response in the judge subtree. A missing verdict means the judge supplied no usable decision.

## Evaluate a Skill through an Agent

A Skill groups operations and instructions. An Agent supplies execution. This deterministic actor uses one Tool. To check a multi-Tool Skill, evaluate its operations separately or configure an Agent that can select among them. A model-backed actor or judge can incur inference costs.

```python
arithmetic = toolkit.skill(name="arithmetic", tools=(increment,))
actor = toolkit.Agent("counter", runtime=toolkit.runtime(provider="python-runtime"), skills=(arithmetic,))
capability = toolkit.Eval("capability", unit=actor, cases=cases).run()
assert capability.ok and capability.usage["tool_calls"] == 1
assert capability.check_invariants().ok
```

## Acceptance rules

Declare cases as dictionaries with `input` and optional `expected`. Use `ok` for status and `data` for equality with the complete business dictionary. Checks receive `(result, case)` and return a dictionary with boolean `ok` and optional `issues` or `metrics`. For a negative scenario use `expected={"ok": False}` and a check for the specific error. Checking status alone accepts any failure.

Eval is fail-fast: later cases may not run after a failure. Use independent evaluations when you need every negative scenario reported. Check/judge evaluation gets an isolated view of toolkit Memory; files, services and SDK sessions are not sandboxed.

## Five executable cases

From the repository root, after [installing the SDK](../INSTALL.md), run the following command.

```bash
python examples/eval_recipes.py
```

| Evaluation | Target | Acceptance |
|---|---|---|
| correct_result | Agent | Exact fee output |
| required_tool | Agent | Correct sum and a successful add event with exact arguments |
| conditional_route | System | Correct high/low-risk branch and no forbidden Tool event |
| expected_failure | System | Failed inventory recorded; confirmation not executed |
| episodes_and_stop | Environment | Totals 2 then 5; stop before record 100 |

[Complete visible source](../examples/eval_recipes.py) declares all graphs and checks. It also reruns each evaluation with a deliberately rejecting check and requires unsuccessful acceptance. Expected output has five PASS lines and five NEGATIVE CONTROL PASS lines. No model requests are involved.

## Result versus trajectory

Checks inspect result.data for output, and result.walk()/tool_events/lineage for observed execution. Correct text alone does not prove a required Tool ran. Event membership proves recorded execution, not time ordering or actual overlap. To test concurrency, record intervals or synchronization explicitly.

For LM actors, use [actor contracts](ACTOR_CONTRACTS.md) to constrain required Tools, then independently inspect evidence. An optional judge Agent can consume model requests; deterministic fixture judges only test the protocol. Evaluating saved evidence is a different workflow from rerunning a unit: see [saved execution example](../examples/patterns/saved_execution_eval/README.md).
