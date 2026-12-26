# Execution and evidence · 2.4.0.dev0

Agent/System: compile(), run(input=None, *, timeout_s=None), arun(input=None, *, timeout_s=None), inspect(). Environment/Eval have the same methods but run/arun use configured records/cases, not a supplied input. Tool has run/arun(input=None, *, context=None), inspect(), no public compile.

compile prepares without inference. owner.run compiles internally. The compiled object also exposes resume(paused,value) and aresume, requiring the same program/process. Eval does not allow pause. arun is an asynchronous interface, not a declaration of graph parallelism.

| RunResult method | Return |
|---|---|
| evidence() | dict, primary JSON-compatible export including children |
| to_dict() | dict, compatibility alias with unchanged schema/redaction |
| trace() | dict |
| human_results() | str |
| lineage() | Object with explain/render/to_dict/to_prompt_context |
| walk() | Generator of root and descendant RunResults |
| check_invariants() | Object with ok/issues/to_dict |

Use data/text/final for recorded outputs; status/ok/errors/validation for outcome; execution_id/parent_execution_id/children for hierarchy; messages/tool_events/raw_responses for interactions; usage/engine/model/mode for execution metadata; interrupts/continuation for local pauses; meta/trace_schema_version for schema metadata. Invariants are not business acceptance; event membership is not a concurrency timeline.

Eval targets an Agent, System or Environment. This checkout additionally accepts a Tool. Cases support expected={"ok": bool, "data": exact_dict}. Custom checks receive (result, case) and return {"ok": bool} with optional issues/metrics. For an expected failure use expected={"ok": False} and check the specific error. Eval stops on failure. Memory is isolated per case. External services and sessions remain shared.

### Compile probe for direct Tool evaluation

The original PyPI 2.1.11 wheel rejects the direct target at compile time. On that wheel use the explicit actor below. The checkout supports both. Compilation does not invoke the Tool.

```python
import agentic_systems as toolkit

@toolkit.tool
def increment(value: int) -> dict:
    return {"value": value + 1}

cases = ({"input": {"value": 3}, "expected": {"data": {"value": 4}}},)
direct = toolkit.Eval("operation", unit=increment, cases=cases).compile()
assert direct.run().ok
```

A Skill groups Tools. Evaluate an individual operation or give the Skill to an explicit Agent. This Python actor uses one Tool.

```python
skill = toolkit.skill(name="arithmetic", tools=(increment,))
actor = toolkit.Agent("counter", runtime=toolkit.runtime(provider="python-runtime"), skills=(skill,))
assert toolkit.Eval("capability", unit=actor, cases=cases).run().ok
```

Run assets/eval_recipes.py for five complete deterministic cases with positive and rejecting controls: output, required Tool, branch selection, expected failure and episodic stopping. No LM requests are involved.
