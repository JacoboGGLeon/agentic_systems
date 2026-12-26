---
name: agentic-systems
description: Design, implement or audit applications using the Agentic Systems 2.4.0.dev0 API, LangGraph orchestration, deterministic Tools and portable agent actors.
metadata:
  short-description: Build and validate Agentic Systems 2.4.0.dev0 apps
---

# Agentic Systems 2.4.0.dev0

![Agentic Systems](assets/logo_agentic_systems.png)

Use `import agentic_systems as toolkit`. Target version 2.4.0.dev0 and verify installed signatures before writing executable examples.

The SDK bundles this authoring skill. Use `agentic-systems skill install`
to copy it into `.agents/skills/agentic-systems`, or `agentic-systems skill export skill.zip`
for a manual import. These commands do not register a personal ChatGPT skill or install
runtime dependencies. Inspect `agentic-systems skill info` for the installed bundle identity.

## Check the active Python first

Importing this Skill does not install the Python packages. Before writing or
running version-specific code, check the user's actual interpreter or notebook
kernel once. Run this read-only snippet there when available. If you only have
a separate sandbox, ask for the output from the target instead. Do not infer
the user's versions from your sandbox. Skip setup for conceptual questions.

```python
import sys
from importlib.metadata import PackageNotFoundError, version

print(sys.executable, sys.version.split()[0])
if not ((3, 10) <= sys.version_info[:2] <= (3, 14)):
    print("Use a tested Python 3.10 through 3.14 environment.")
for package, target in {'agentic-systems': '2.4.0.dev0'}.items():
    try:
        installed = version(package)
    except PackageNotFoundError:
        installed = "missing"
    status = "OK" if installed == target else "check compatibility"
    print(f"{package}: {installed} (guide {target}) - {status}")
```

Report missing packages or mismatches before suggesting examples. If the
versions match, continue without reinstalling. If Wallet is active, check its version too. Pair this SDK with Wallet 1.5.0 on Python 3.11 through 3.14. Keep Wallet 1.4.1 with Systems 2.1.10 or 2.1.11 in a separate environment.
Respect project pins. Never silently replace or downgrade dependencies.

If setup is needed, explain the difference and offer this command in a fresh
environment only after verifying the versions exist on the chosen index:

```bash
python -m pip install "agentic-systems==2.4.0.dev0"
```

Use the printed interpreter in place of `python`. In a notebook use `%pip install`
with the same pins, then restart the kernel and repeat the check. Before
publication use matching verified local wheels or explain what is unavailable.
Do not install without permission. Check signatures after installation.

## Choose the smallest useful design

1. State the user's input, expected business output and one rejection case.
2. Use a function/Tool for one deterministic operation. Add a Skill for a reusable
   capability group. Use Agent(runtime=...) for actor execution or Agent(graph=...)
   for explicit composition. Add System only for application coordination.
3. Add Environment for records with observation/update/stop; add Eval for acceptance
   cases. They are independent choices, not mandatory layers of every application.
4. Start beginners with [the first Tool](assets/first_tool.py), then explain each
   new declaration through input, operation and output. Use assets/minimal.py only
   for the complete composition lesson; it is not the first five-minute example.
5. For model-selected actions, read [actor recipes](references/actor-recipes.md).
   Preserve the user's provider and actor choice and verify real Tool evidence.
6. Deliver commands from an explicit working directory, prerequisites, expected
   output, a positive and negative check, and the exact verification scope.
   Write repository documentation and notebook narrative in English; explain work
   conversationally in the user's language.

## Construction

Use `import pydantic` and `import agentic_systems as toolkit`. Use an uncompiled `toolkit.Graph(State)` with State declared as `pydantic.BaseModel` for every composed
Agent, System and Environment. Add Tools/functions/Agents/Systems as nodes;
Declare every Tool output channel in the graph state; undeclared channels are
projected away. For parallel Agents, use a per-agent Graph output_schema that
returns only its owned channels, or explicit reducers for shared channels. Then
use edges for sequence, branches plus barriers for parallel work, and
add_conditional_edges with ordinary Python decisions. Do not generate
Sequence, Parallel, flow=, backend= or framework("langgraph").

Agent accepts graph OR runtime, not both. System accepts graph. Environment
accepts graph and records. A graph may contain an Agent(runtime=...).
LangGraph orchestrates; native, openai-agents and strands implement actors;
python-runtime, openai-runtime, bedrock-runtime, ollama-runtime and vllm-runtime
select execution. Preserve these independent responsibilities.

Runtime and scheduler are execution pillars, not orchestration alternatives.
Configure timeout_s, max_retries, backoff_s, max_concurrency, max_turns and
max_tool_calls through runtime. run(timeout_s=...) sets a shared root deadline.
runtime/framework and run options are Pydantic contracts; Agent policy validates too.
Do not introduce Scheduler, Policy or Harness constructors. A System can define
the coordination of a harness; that architecture also includes actors, tools,
context and execution controls. A caller timeout does not kill a running thread.

Keep parsing, arithmetic and policy in deterministic Tools. A Skill declares
Tools/instructions; it does not silently add execution edges. A Python actor
has one Tool; compose multiple operations with Graph. Never describe a
Python fixture as a language-model reasoner or semantic judge.

Graph is the sole public graph name, exposing the original LangGraph StateGraph.
Do not generate toolkit.StateGraph, toolkit.check or a check decorator.
Use toolkit.tool and toolkit.skill factories; toolkit.Tool and toolkit.Skill
constructors are not public API. Constructors
validate local contracts; owner.compile prepares and checks graph structure without
executing business work. Agent organizes a capability; System coordinates the app.
Graph remains a definition: execute through its Agent/System/Environment for RunResult.

Use named functions for teaching nodes. Pydantic Tools with input_schema and one
business parameter receive the model instance; annotate that parameter accordingly.
Use output_schema for validated results. Graph nodes select input_schema fields;
do not add defaults to satisfy missing input. Eval isolates toolkit Memory per case,
including reads/writes through node closures; SDK sessions and external effects
are not isolated. Do not describe Eval as a general sandbox or a side-effect-free run.

## Information and execution

Context holds immutable finite JSON and source identifiers; Memory stores
bounded local episodes. State holds business channels; lineage explains actual
work. Tools request context with `*, context: toolkit.Context`; LangGraph nodes
use the same keyword-only context: toolkit.Context. Pass `context=toolkit.Context({...})` to direct Tool.run or Tool.arun calls in 2.4.0.dev0. Omit it to inherit a graph's context. Keep reference data separate from business input. No clients or credentials in Context or state.

compile prepares without inference. Agent/System run(input); Environment/Eval
run their configured records/cases. arun is the async form. Return RunResult;
check ok/status/errors, invariants and serializable lineage. Pause inside graph
nodes with toolkit.pause; resume on the same compiled object and process.
Completed work is retained, but an interrupted callback restarts. Separate
side effects into nodes or make them idempotent. Do not claim durable recovery.

Environment state, observe(record,state), update(state,record,result) and
stop(state,result) govern episodes. max_steps=None or a positive ceiling;
records/stop/root deadline can terminate earlier. Public reset/step/reward/spaces are
not implemented. Eval targets Agent, System or Environment. This checkout also
accepts a Tool directly. The original PyPI 2.1.11 wheel requires an Agent around
the operation. Check the installation with the [compile probe](references/execution-results.md)
before generating direct Tool evaluations. Use an explicit Agent for a Skill.
Eval stops at the first failure. Run independent negative cases to retain every decision. An optional judge
Agent can consume inference. A fixture only tests the judge protocol.

Borrow an externally prepared AWS session through runtime(session=...) only for
Bedrock. It explicitly selects IAM; API key/endpoint and conflicting region are
rejected. The resource stays out of Context, state, Memory, repr and serialized
configuration. Toolkit invocations sharing it are serialized; unrelated external
use is the caller's responsibility. Do not close it or move it across processes.
The separate agentic-systems-ada package offers read-only configuration diagnostics;
it is not installed by all and does not certify AWS/ADA access or repair variables.

## Workflow and evidence

Start with one small declaration and a deterministic input â†’ process â†’ output.
For the 2.4.0.dev0 core lesson, use Tool validation, external Evals, negative controls and a bounded root deadline before external providers. Explicit Agent contracts and policies are advanced choices, not mandatory onboarding steps. Do not imply blanket provider/framework acceptance; the expanded matrix is pending separate validation beyond this retry fix.
Read [the conceptual model](references/conceptual-model.md) for architecture,
[project structure](references/project-contract.md) for application layout,
[provider/framework rules](references/provider-framework.md) for SDK options,
and [testing](references/testing.md) for acceptance. Read
[actor recipes](references/actor-recipes.md) before building required-tool actors.

Keep notebooks readable and executable in order. Show actual Tool/Skill/Agent/
System/Environment/Eval declarations relevant to the lesson and its assertions.
Local functions with visible bodies are appropriate. Do not import another
example's run/build/demonstrate/verify to hide the composition being taught.
Expose connection/protocol infrastructure separately when it is not the lesson.
Use the public signatures, not historical aliases or a wall of runtime flags.
Preserve all failed attempts and bind validation to the installed wheel hash.
A successful shared scenario does not certify every example or SDK feature.

Real inference needs explicit authorization and a persistent money/request cap,
including failures, retries, judges and local Ollama. Freeze models/endpoints
before calls; no silent substitution. Unavailable GPU/service/catalog routes
stay pending. Keep credentials outside source, notebooks, manifests and bundles.

For delivery read [distribution](references/release-distribution.md). A wheel
contains the SDK/CLI and this authoring skill. Application
source, notebooks and Studio remain separate artifacts. Never infer permission to publish, send messages or deploy
from permission to build or test.

## Integration boundaries

Declare endpoint and credentials per actor when mixing Ollama local/cloud; native honors explicit connection settings before environment defaults. Keep credentials out of Context and traces. Bedrock/Qwen may omit a required nullable field even with strict schema; fail closed, retain evidence and never invent defaults. This is a documented known limitation, not a passed compatibility case.

## Execution evidence for 2.4.0.dev0 applications

Use result.evidence() as the primary RunResult export; to_dict() remains a compatible alias. Do not rename Context, Lineage or Validation to_dict(). trace() returns dict, human_results() returns str, lineage() returns an object with to_dict(), walk() yields RunResults, check_invariants() returns an object with ok/issues/to_dict().

Eval can run independently of Environment. Graphs can nest, have no implicit Python provider and may mix deterministic nodes with actor nodes. Agent(graph=...) and Agent(runtime=...) are alternatives. Context can supply domain data and prior observations. Memory retains bounded episodes in-process.

Read [execution and result types](references/execution-results.md) and use [five Eval recipes](assets/eval_recipes.py) for independent acceptance examples.


## Graph retry evidence (2.4.0.dev0)
Graph.set_node_defaults(retry_policy=...) and per-node retry_policy are supported.
Node policy overrides defaults; failed attempts remain children of a graph-retry
result. Recovered failures have retry_attempt metadata and recovered_attempt_ids;
inspect those children even if the root succeeds. Exhausted/nonmatching errors
fail the root. Shared deadlines bound backoff too. Retries can repeat external
effects: use idempotent operations. Cache and error-handler policies remain
unsupported and are rejected, including builder defaults. Do not describe a
caller timeout as killing threads or a process-local resume as durable recovery.

## Failed judge callbacks (2.4.0.dev0)

Eval retains completed target and judge results before acceptance or verdict validation.
If a judge callback calls an actor and strict JSON parsing fails, inspect result.walk()
for the unchanged model response and original parser error. Failed parsing remains a
failed evaluation; it is not a valid negative verdict. Never strip/repair output merely
to make acceptance pass, and do not invent scores. Use a simulated malformed response
to test this path offline before real inference.

## Wallet integration

Pair Systems 2.4.0.dev0 with Wallet 1.5.0 on Python 3.11 through 3.14. Import
`agentic_wallet as walletkit`. Use `walletkit.activate(path="./my-wallet")`
before the first run and `wallet.deactivate()` on the returned handle in
`finally`. Direct Tool and Environment runs are roots. Inspect nested Tools
through `reader.execution(execution_id).result().lineage().to_dict()` after
reopening the same destination with `walletkit.open`. A notebook restart
requires a new activation to capture additional runs.

Wallet 1.4.0 pins Systems 2.1.10;
Wallet 1.4.1 requires Systems 2.1.10 or 2.1.11. Use an isolated environment for that pair.
Do not bypass dependency constraints to combine it with 2.4.0.dev0. Its original logo and
public capture, readback, budget and monitor guidance ship in the Wallet skill ZIP.

Keep Tools independently callable and evaluable. Group related Tools and instructions in a Skill. Express order, branching and retries with Graph edges. A Graph can run Tools directly. Assign a graph to an Agent for a reusable responsibility or use a runtime Agent for model-driven choices. Coordinate participants in a System. A nested Tool.run() call does not create a separate node in the enclosing graph.

## Native MCP and Skill Tools · 2.4.0.dev0

Native Skills still use `toolkit.skill(name=..., tools=(quote, check_budget),
instructions=...)`. `pricing.tools[0]` and `pricing.tools['quote']` select the
same object. The immutable sequence remains a tuple subclass; slices return
ordinary tuples. Duplicate names stay invalid; missing names raise KeyError.

MCP is optional through `[mcp]`, independent of Strands, OpenAI Agents and models.
Use `toolkit.mcp_server(name=..., tools=(...))` and `toolkit.mcp_client(url=...)`
only in the declared local profile. Discovery grants nothing: caller selection
and explicit Pydantic input/output schemas bind remote Tools to native Skills.
Read [the MCP boundaries](references/mcp-native.md) before writing a transport
example. Do not imply external/SSE/credential support or introduce SkillPackage.

The London walkthrough and companion Studio/ADA 2.2 packages below are historical
profiles. Their original SDK pins remain in force; a source control against a
new SDK does not establish compatible installation.

## London bakery walkthrough

[Run the London bakery notebook](https://github.com/JacoboGGLeon/agentic_systems/blob/main/examples/bakery/London.ipynb). Use the Systems checkout. Run `python -m examples.bakery.checks` for prices and consent. With the paired packages, run `python -m examples.bakery.saturday NEW_DIRECTORY` for the offline journey. The Python receptionist replays fixtures. A graph planner tries regular then miniature pastries. A request for clarification cannot authorize preparation. Use a fresh destination each time.

Six regular pastries and a loaf exceed 300 MXN. Three vanilla minis, three chocolate minis and one traditional loaf cost GBP 10.50 or 264.60 MXN at the example rate including the fee. A new rate of 25 gives 275.63 MXN. Treat the two live model examples as historical measurements. Reopening a receipt requires no inference.

## Published ADA validation · 2026-12-17

The published Systems 2.1.11 / Wallet 1.4.1 pair passed focused Bedrock IAM, S3
capture, strict positive/negative judges, persistent parent/subbudget accounting
and fresh-kernel readback in enterprise ADA. The user-run report verified 22 new
roots and 26 historical anchors; readback used zero inference or S3 writes.

Read [the validation guidance](references/ada-validation.md) before asserting scope,
repeating judge tests or diagnosing readback. Preserve every failed attempt and use
the latest outcome per check for the current summary; a failed live case still
blocks acceptance. Allow two Tool turns, compare full Eval snapshots and validate
Bedrock ToolEnvelope data explicitly. A new kernel requires nonce and PID checks.

This closes the focused published-wheel validation. The full API/framework/model
matrix, full Tool/judge retest with the refreshed Bedrock API key and live enterprise
monitor browser/proxy access remain outside its scope. The historical skill ZIP was revision
`ada-20261217` for runtime 2.1.11; original sealed artifacts are preserved.
