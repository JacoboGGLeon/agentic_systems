# Agentic Systems

<p align="center">
  <img src="https://raw.githubusercontent.com/JacoboGGLeon/agentic_systems/main/docs/assets/logo_agentic_systems.png" alt="Agentic Systems" width="360">
</p>

<p align="center">
  <a href="https://pypi.org/project/agentic-systems/"><img src="https://img.shields.io/pypi/v/agentic-systems" alt="Latest version on PyPI"></a>
  <a href="https://github.com/JacoboGGLeon/agentic_systems/blob/main/INSTALL.md"><img src="https://img.shields.io/badge/Python-3.10%20%E2%80%93%203.14-blue" alt="Python 3.10 through 3.14"></a>
  <a href="https://github.com/JacoboGGLeon/agentic_systems/actions/workflows/quality.yml"><img src="https://github.com/JacoboGGLeon/agentic_systems/actions/workflows/quality.yml/badge.svg?branch=main" alt="Quality on main"></a>
  <a href="https://github.com/JacoboGGLeon/agentic_systems/actions/workflows/mutation.yml"><img src="https://github.com/JacoboGGLeon/agentic_systems/actions/workflows/mutation.yml/badge.svg?branch=main" alt="Mutation tests on main"></a>
</p>

**Build intelligent systems in Python and inspect how each decision was made.** Agentic Systems gives you a small computational grammar for combining functions, graphs and language models. You decide which steps follow rules, which call a model and which need independent evaluation.

Imagine a receiving dock. A scanner counts pairs of items. An operator adds one missed pair. A rule converts pairs to units. A model might help interpret a handwritten note, but the arithmetic and the acceptance rule belong in Python. You can give each step its own execution strategy and keep a record of the whole run.

[Install](https://github.com/JacoboGGLeon/agentic_systems/blob/main/INSTALL.md) · [Build the example](#from-zero-to-hero) · [Choose a runtime](#runtime-and-providers) · [Tutorials](#tutorials) · [API](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/API_214_SURFACE.md) · [CLI](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/CLI.md)

## Installation

This guide covers **2.2.0** on Python 3.10–3.14. Activate a clean virtual environment. If your [package index](https://pypi.org/project/agentic-systems/) lists this version, install it directly.

```bash
python -m pip install "agentic-systems==2.2.0"
```

Alternatively, install a matching wheel with `python -m pip install ./agentic_systems-2.2.0-py3-none-any.whl` or run this command from the **2.2.0 repository root**.

```bash
python -m pip install .
```

Check your installation before running the examples.

```bash
python -m pip check
agentic-systems version
agentic-systems doctor --text
```

Check the reported interpreter and SDK version before continuing. The walkthrough runs offline without API keys. See [installation and optional dependencies](https://github.com/JacoboGGLeon/agentic_systems/blob/main/INSTALL.md) for notebook kernels and provider extras.

## Why Agentic Systems

When the receiving report says seven items, where did the eighth go? Follow the input to each Tool, inspect the order of operations, then check the rule that accepted or rejected the result.

Every example below produces a run you can inspect. You can start with one function, reuse it inside an Agent and put the Agent in a System. The same operation can be tested on its own. When a case fails, you can follow its execution record back to the step that produced the value.

## A grammar you can execute

```text
Tool                 one operation with structured input
Skill                a group of operations an actor can use

Agent
  graph   ───► nodes and edges choose the path through a capability
  runtime ───► Python or a model executes the capability

System    ───► coordinates capabilities in an application graph
Environment ► supplies records and controls when a round stops
Eval      ───► checks a Tool, Agent, System or Environment
RunResult ───► carries data, errors, usage and execution evidence
```

These pieces can be used independently. You can run a Tool directly, compose Agents without a provider account, or evaluate a System without introducing an Environment.

## Two operating patterns

| Question | Agent with a graph | Agent with a runtime |
| --- | --- | --- |
| Who chooses the next step? | The graph follows edges and conditions you define. | A Python runtime can run one operation. A model can choose among available Tools. |
| Where does a model belong? | Inside any node that needs one. Other nodes can stay deterministic. | In the runtime of the actor that needs it. |
| What can another workflow reuse? | A capability with its own internal steps. | An actor with its own instructions, Skills and execution limits. |

A **composed Agent** owns a capability such as correcting a count. A **System** owns the application workflow, such as receiving a shipment. Both can use graphs. The distinction is the responsibility you want to expose. A warehouse can reuse the same counter in receiving, inventory and returns.

## What you can build

| Application | What to inspect | Working material |
| --- | --- | --- |
| Order processing | Validation failures and the sequence of operations | [Order challenge](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/core/07_order_challenge.md) |
| Change detection | How repeated observations trigger a review | [Compare two windows](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/WINDOW_COMPARISON.md) |
| A workflow with several frameworks | Where control moves between actors | [Interoperability](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/frameworks/04_interoperability.md) |
| A notebook that keeps an audit trail | Which run can be read after a kernel restart | [Agentic Wallet](https://github.com/JacoboGGLeon/agentic_wallet) |

## From zero to hero

Save the Python blocks in order in `receiving.py`. Run `python receiving.py` after each section. The input is three scanned pairs. The correction rule adds one missed pair. The expected total is eight individual items.

### 1. Start with one Tool

```python
import agentic_systems as toolkit

@toolkit.tool
def increment(value: int) -> dict:
    """Include one missed pair in the count."""
    return {"value": value + 1}

result = increment.run({"value": 3})
assert result.ok and result.data == {"value": 4}
print(result.data)
```

**User input** is `{"value": 3}`. **Agentic Systems output** is `{"value": 4}`. The count is still in pairs. If a Tool fails, inspect `result.errors` before reading its data.

### 2. Let a graph control an Agent

```python
from pydantic import BaseModel

class Count(BaseModel):
    value: int

steps = toolkit.Graph(Count)
steps.add_node("add_missed_pair", increment)
steps.add_edge(toolkit.START, "add_missed_pair")
steps.add_edge("add_missed_pair", toolkit.END)

counter = toolkit.Agent("counter", graph=steps)
assert counter.run({"value": 3}).data == {"value": 4}
```

The graph currently has one path. If a later version needs a second scan, the routing decision belongs inside this capability. See [conditional Agent flows](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/core/02_agent_flows.md).

### 3. Give a second Agent a Skill and a runtime

```python
@toolkit.tool
def unpack_pairs(value: int) -> dict:
    """Convert pairs to individual items."""
    return {"value": value * 2}

packing = toolkit.skill(name="packing", tools=(unpack_pairs,))
unpacker = toolkit.Agent(
    "unpacker",
    runtime=toolkit.runtime(provider="python-runtime"),
    skills=(packing,),
)
assert unpacker.run({"value": 4}).data == {"value": 8}
```

This Agent has one operation. The Python runtime applies it directly. An Agent takes exactly one of `graph` and `runtime`. Different Agents can make different choices in the same application.

### 4. Connect both Agents in a System

```text
                 System · receiving
    ┌───────────────────────────────────────────────┐
    │   Agent · counter          Agent · unpacker   │
3 ──┼─► graph ───► increment ─4─► runtime ─► Skill ─┼─► 8
    │               +1 pair                 ×2      │
    └───────────────────────────────────────────────┘
         pairs in                       items out
```

```python
workflow = toolkit.Graph(Count)
workflow.add_node("correct", counter)
workflow.add_node("unpack", unpacker)
workflow.add_edge(toolkit.START, "correct")
workflow.add_edge("correct", "unpack")
workflow.add_edge("unpack", toolkit.END)

receiving = toolkit.System("receiving", graph=workflow)
answer = receiving.run({"value": 3})
assert answer.ok and answer.data == {"value": 8}
print(answer.data)
```

Order matters here. Adding the missed pair after unpacking would give seven. A test of the individual Tools alone would miss that composition error.

### 5. Inspect a run and recover its evidence

```python
assert answer.check_invariants().ok
snapshot = answer.evidence()
recovered = toolkit.RunResult(**snapshot)
assert recovered.evidence() == snapshot
assert recovered.usage["inference_requests"] == 0
print(recovered.execution_id)
```

Use `answer.walk()` to inspect the nested executions. Restoring the saved record lets you inspect what happened without invoking either Agent again. Keep sensitive inputs and outputs in an appropriate storage location.

### 6. Evaluate the Tool, the Skill in use and the whole workflow

```python
def check_quantity(name, target, start, expected):
    cases = ({"input": {"value": start}, "expected": {"data": {"value": expected}}},)
    return toolkit.Eval(name, unit=target, cases=cases).run()

operation = check_quantity("check_increment", increment, 3, 4)
capability = check_quantity("check_packing", unpacker, 4, 8)
application = check_quantity("check_receiving", receiving, 3, 8)
assert operation.ok and capability.ok and application.ok
assert operation.usage["tool_calls"] == 1

wrong_order = check_quantity("reject_seven", receiving, 3, 7)
assert not wrong_order.ok
assert wrong_order.check_invariants().ok
```

```text
Tool             3 pairs ──► 4 pairs     PASS
Agent            4 pairs ──► 8 items     PASS
System           3 pairs ──► 8 items     PASS
Negative check   expected 7, received 8  REJECTED
```

Version 2.2.0 adds direct Tool evaluation. A Skill groups Tools and instructions. Evaluate it through an explicit Agent so the test includes the runtime that uses it. The last case deliberately expects seven. The System still returns eight and Eval rejects the expectation. [Inspect failed cases and judge evidence](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/EVALUATION.md).

### 7. Process a sequence of deliveries

```python
batch = toolkit.Graph(Count)
batch.add_node("receive", receiving)
batch.add_edge(toolkit.START, "receive")
batch.add_edge("receive", toolkit.END)

def update(state, record, result):
    return {"items": state["items"] + result.data["value"]}

def stop(state, result):
    return state["items"] >= 12

deliveries = toolkit.Environment(
    "deliveries", graph=batch,
    records=({"value": 3}, {"value": 1}, {"value": 5}),
    state={"items": 0}, update=update, stop=stop, max_steps=3,
)
round_result = deliveries.run()
assert round_result.ok
assert len(round_result.data["outputs"]) == 2
assert round_result.data["summary"]["state"]["items"] == 12
```

```text
Record       Pairs    Corrected    Items    Running total
   1           3          4          8            8
   2           1          2          4           12  ◄ stop
   3           5          ·          ·            ·
```

The first two deliveries yield eight and four items. The stop rule fires at twelve, so the third record stays unprocessed. [Environment walkthrough](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/core/04_environment.md).

## Core model

| What changes over time? | Where it belongs |
| --- | --- |
| The value moving between nodes | Typed graph state |
| A shared rule or reference for a run | Context |
| Earlier episodes available to the next step | Bounded, process-local Memory |
| A decision you want to audit | RunResult and its nested evidence |
| A record you need after restarting Python | Exported evidence or a Wallet capture |

Work through [Context and Memory](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/core/08_context_memory.md) to apply a rule to a sequence of records. The [results guide](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/RESULTS.md) covers interpretation and recovery.

## Runtime and providers

Provider selection determines where inference runs. Framework selection determines how the actor loop runs. A graph can contain two actors with different providers and deterministic checks between them.

| Runtime | Prepare | Example |
| --- | --- | --- |
| `python-runtime` | Base SDK and one operation | [Python](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/providers/00_python.md) |
| `openai-runtime` | OpenAI extra, model and credentials | [OpenAI](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/providers/01_openai.md) |
| `ollama-runtime` | Local server or a separate cloud profile | [Ollama](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/providers/02_ollama.md) |
| `bedrock-runtime` | Bedrock extra, region and either IAM session or API key | [Bedrock](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/providers/03_bedrock.md) |
| `vllm-runtime` | Client and a separately running compatible endpoint | [vLLM](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/providers/04_vllm_serving.md) |

For example, to give a model a choice of operations, construct an actor and leave execution to a separately budgeted run. This block defines a **factory**. Running the file does not invoke it or send a request.

```python
def make_assistant(model):
    operations = toolkit.skill(name="warehouse", tools=(increment, unpack_pairs))
    return toolkit.Agent(
        "warehouse_assistant",
        runtime=toolkit.runtime(
            provider="openai-runtime", model=model,
            max_turns=2, max_tool_calls=1, max_tokens=256, max_retries=0,
        ),
        framework=toolkit.framework("native"),
        instructions="Use one operation requested by the operator. Preserve the count.",
        skills=(operations,),
    )
```

```text
Operator request ──► Agent ──► runtime ──► model
                      ▲                     │
                      └── Tool result ◄── chosen operation
```

With Bedrock, supplying `session=` alone selects IAM. An explicit `api_key=` selects the actor's own bearer credential. Combining both raises an error. Keep credentials outside notebooks and source files. Review [provider boundaries](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/INTEGRATIONS.md) before enabling real calls.

## Integrations

Use [LangGraph](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/frameworks/01_langgraph.md) to study orchestration. Compare the native loop with [OpenAI Agents](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/frameworks/02_openai_agents.md) and [Strands](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/frameworks/03_strands.md). Review supported operations for each provider and framework before switching a production workflow.

### Wallet and persistent request budgets

For Systems 2.2.0, pair [Wallet 1.5.0](https://github.com/JacoboGGLeon/agentic_wallet) with Python 3.11–3.14. The earlier Wallet 1.4.1 does not accept Systems 2.2.0. Follow the [two-wheel installation](https://github.com/JacoboGGLeon/agentic_systems/blob/main/INSTALL.md#optional-wallet-candidate) to check a local pair.

Wallet can capture runs on disk or in S3. Inference credentials and storage access are configured separately. A persistent request budget counts failed attempts and retries. Review [storage identity and portability](https://github.com/JacoboGGLeon/agentic_wallet/blob/main/PORTABILITY.md) before moving evidence between environments.

### Studio reference application

Explore the [Studio example](https://github.com/JacoboGGLeon/agentic_systems/blob/main/examples/agentic_systems_studio/README.md) to see how an application presents runs and results. Its dependencies and setup are documented separately.

## CLI and authoring Skill

```bash
agentic-systems api
agentic-systems doctor --text
agentic-systems doctor --json --provider openai
agentic-systems skill info
```

Doctor reports local configuration and installed dependencies. A detected credential still needs a separate service check. [CLI reference](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/CLI.md) explains which options make network requests.

To give a coding assistant the version-matched authoring guide, choose a new folder or export the bundled material.

```bash
agentic-systems skill install
agentic-systems skill export agentic-systems-skill-2.2.0.zip
```

The authoring Skill helps a person build software with ChatGPT or Codex. The runtime Skill in the receiving example gives an Agent its operations. [Authoring guide](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/AUTHORING_SKILL.md).

## Tutorials

1. [Start offline](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/core/00_start.md) and build [Tools and Skills](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/core/01_tools_skills.md).
2. Compose [Agents](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/core/02_agent_flows.md) and [Systems](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/core/03_system_flows.md).
3. Inspect [results](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/core/06_results.md) and [evaluate behavior](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/core/05_eval.md).
4. Add [execution controls](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/api/03_execution_controls.md) or [contracts and judges](https://github.com/JacoboGGLeon/agentic_systems/blob/main/tutorials/api/02_contracts_judges.md).
5. Choose a provider and read the cost and credential requirements before running live cells.

The [notebook index](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/NOTEBOOKS.md) links the readable lessons and runnable notebooks. Browse [examples by task](https://github.com/JacoboGGLeon/agentic_systems/blob/main/examples/README.md) for larger projects.

## Documentation

[Documentation home](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/README.md) · [Public API](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/API_214_SURFACE.md) · [Architecture](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/ARCHITECTURE.md) · [Release notes](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/RELEASE_NOTES_220.md) · [Roadmap](https://github.com/JacoboGGLeon/agentic_systems/blob/main/ROADMAP.md)

## Quality gate

Review [validation scope](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/VALIDATION_220.md), [quality runs](https://github.com/JacoboGGLeon/agentic_systems/actions/workflows/quality.yml) and [mutation results](https://github.com/JacoboGGLeon/agentic_systems/actions/workflows/mutation.yml). The badges describe the current branch. Use the release manifest to identify exact distribution bytes. A successful offline test does not establish access to an external service.

## Design principles

- Put each decision where it can be tested. Keep deterministic rules explicit.
- Give each Agent a capability and each System a workflow.
- Keep failed executions and successful ones inspectable.
- Distinguish a provider configuration from a measured live result.

## Contact

[Report a reproducible issue](https://github.com/JacoboGGLeon/agentic_systems/issues) · [Project repository](https://github.com/JacoboGGLeon/agentic_systems) · [Author](https://www.linkedin.com/in/jacoboggleon/)

## Historical ADA validation

The [dated ADA report](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/VALIDATION_ADA_2026-12-17.md) covers Systems 2.1.11 and Wallet 1.4.1. Corporate acceptance for a later pair requires its own execution and evidence.
