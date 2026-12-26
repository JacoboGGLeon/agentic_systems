# Execution lifecycle · 2.3.0rc1

Definitions describe work. compile() prepares and validates integrated structure, without business execution or model inference. The compiled program executes work and returns RunResult. Direct owner.run() compiles internally.

| Object | compile | run | arun | inspect |
|---|---|---|---|---|
| Agent / System | compile() | run(input=None, *, timeout_s=None) | arun(input=None, *, timeout_s=None) | inspect() |
| Environment / Eval | compile() | run(*, timeout_s=None) | arun(*, timeout_s=None) | inspect() |
| Tool | Not exposed | run(input=None, *, context=None) | arun(input=None, *, context=None) | inspect() |

For a Tool declaring `*, context: toolkit.Context`, pass a Context separately from business input. Both `check.run({"quantity": 4}, context=morning)` and `await check.arun({"quantity": 4}, context=morning)` use the supplied snapshot for that invocation. A dictionary passed as context raises TypeError. Omitting it or passing None preserves the surrounding graph context, or an empty Context outside a run. An explicit override leaves the surrounding scope unchanged. The result records its fingerprint and sources in `meta["context"]`. Data returned by the Tool still appears in evidence. Keep secrets out of Context and source identifiers.

Environment uses configured records; Eval uses configured cases. Skills and Context are not executable owners.

```python
program = agent.compile()  # agent must already be declared
result = program.run({"value": 3})
print(result.status, result.ok, result.data)
print(result.evidence())
```

This fragment continues a declared Agent. For a standalone program use [first result](ONBOARDING_FIRST_RUN.md). Graph edges govern parallel branches.

### Cancellation and effects

The public `arun` methods delegate their synchronous counterparts to a worker thread with the current Python context. Compiled `aresume` delegates to `resume` in the same way. Cancelling the waiting task can raise `asyncio.CancelledError` while the worker continues. A Tool that has already started can still commit a write. Check the external operation before retrying it and use idempotency keys where appropriate.

Pass `timeout_s` to the outer owner for a shared deadline. Nested owners inherit it. A standalone Tool accepts only its input and needs its own timeouts for external I/O. Cancelling a wait does not produce a paused result or a continuation. See [execution boundaries](CORE_BOUNDARIES.md).

Constructor/compilation errors identify invalid declarations and can raise exceptions. Operational failures are represented by unsuccessful RunResults. Inspect status, errors and children; ok=True is not universal truth. A paused result is not completed even when ok=True.

## Pause and resource lifetime

Use toolkit.pause inside a graph callback. Resume through program.resume(paused_result, value), or await program.aresume(...), on the **same compiled object in the same process**. Eval does not allow pause. Completed work is retained; the interrupted callback can restart, so isolate external effects or make them idempotent. [Executable pause lesson](../tutorials/frameworks/01_langgraph.md).

run(timeout_s=...) sets a shared root deadline; children inherit remaining time. Actor runtime supplies local timeout/retry/backoff/concurrency/turn/tool/token controls. Timeouts do not forcibly stop threads, undo effects or provide durable recovery. [Detailed controls](RUNTIME_SCHEDULER_214.md).

[Results](RESULTS.md) · [Evaluation](EVALUATION.md)
