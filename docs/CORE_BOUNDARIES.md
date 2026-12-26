# SDK boundaries · 2.3.0rc1

This map describes the local checkout. Measurements below refer to the phase 5 baseline on 2.1.11. The public [API](API.md) is the contract. Private modules can change independently. Codebase Memory identified the entry points below. Imports inside methods and string-based adapter lookup also required source inspection and execution.

| Public path | Internal path | Responsibility and consumers |
|---|---|---|
| [RunResult](../src/agentic_systems/_results.py) | [_engine.results.RunResult](../src/agentic_systems/_engine/results.py) | The engine produces provider records. Tool.run and the actor call in _contracts enter through _from_engine. The SDK owns parenting, public usage, redaction and evidence export. Saved public records use RunResult directly. |
| [tool and skill](../src/agentic_systems/_tools.py) | [Tool](../src/agentic_systems/_engine/tools/tool.py) and [Skill](../src/agentic_systems/_engine/skills/skill.py) | The SDK binds input models and injects Context. The engine invokes the operation. Skill converts its members for actors. Direct Tool evaluation calls the public runner once. |
| [runtime](../src/agentic_systems/_configuration.py) | [RuntimeConfig](../src/agentic_systems/_engine/core/runtime.py) and SchedulerConfig | Runtime validates connection and generation options. Session scope borrows the caller resource. The scheduler controls actor attempts and time. |
| framework | [FrameworkConfig](../src/agentic_systems/_engine/integrations/config.py) | The public adapter guards owned settings, including nested overrides. The internal registry loads the selected SDK adapter lazily. |
| [Agent](../src/agentic_systems/_grammar.py) | [factories.agent](../src/agentic_systems/_engine/factories.py) and [Agent](../src/agentic_systems/_engine/agents.py) | A graph Agent compiles through the SDK graph path. A runtime Agent uses [_contracts](../src/agentic_systems/_contracts.py) to translate policy, invoke the actor and project its output. System composes units in a graph. |

## Internal routes retained

- [Evaluator](../src/agentic_systems/_engine/evals.py) is instantiated by factories.eval. The internal [system](../src/agentic_systems/_engine/system.py) also consumes run_eval. Public Eval owns cases and Memory isolation separately.
- [AgenticEnvironment](../src/agentic_systems/_engine/environments.py) is referenced by factories.environment, AgenticSystem.environment and the internal evaluator. PlannedAgentGraph is consumed by integrations.langgraph. Public Environment owns the record loop.
- AgenticSystem.graph constructs AgenticGraph. The [adapter registry](../src/agentic_systems/_engine/integrations/adapters/__init__.py) resolves LangGraphFrameworkAdapter by string. The public Graph uses StateGraph through [_langgraph](../src/agentic_systems/_langgraph.py). The public framework selector continues to reject langgraph.

A missing static call edge alone does not establish dead code. The comparison exercises the lazy adapter lookup, the evaluator factory and fourteen positive and negative evaluations. It fixes generated IDs for comparison, normalizes only client duration, duration and latency in milliseconds, checks invariants and reconstructs the evidence tree.

## After the split

- The graph compiler builds the state channels and connects nodes and branches. Its function body went from 230 lines including nested functions to 36. The extracted code remains in the graph module. Node defaults and version-specific node attributes are read in `_register_nodes`. The grammar discovers nested owners through `_node_functions`.
- `_adapt_node` binds the runnable. `_record_attempt` attaches its evidence. `_run_with_retry` handles recovery and pause. The actor scheduler still records its own attempts. Two node attempts can each dispatch an actor twice. Only the individual adapter responses determine reported usage.
- The grammar and graph integration both use the result builder in `_results`. Neither results nor graph integration imports the grammar. The [import contracts](../.importlinter) also prevent the engine from depending on public execution modules.
- Live engine conversion serializes the local fields of each engine result once. It links children directly by execution ID. Saved public evidence keeps its existing format and bypasses engine conversion. Environment and Eval share their configured execution methods. See [cancellation and effects](EXECUTION.md#cancellation-and-effects).

## Local comparison with B3

Windows, Python 3.14.2, original commit `3483529d1410` and local phase 5. The same six canonical test paths were used in both source runs. The expanded [coverage profile](../quality/coverage-layers.ini) includes engine files and keeps the original line exclusion patterns. The installed-wheel job still requires 100% for the SDK outside the engine and templates.

| Measure | B3 | Phase 5 |
|---|---:|---:|
| Offline suite, passed per source or wheel | 927 | 993 |
| Skipped Windows symlink tests per run | 2 | 2 |
| SDK statements covered outside the engine | 2,136 / 2,136 | 2,252 / 2,252 |
| Engine statements covered | 4,835 / 10,549 (45.83%) | 4,854 / 10,550 (46.01%) |
| Framework config and execution schema, counted within engine | 105 / 121 | 123 / 123 |
| Ruff findings, SDK / engine | 0 / 1 | 0 / 0 |
| Pyright basic errors, SDK / engine | 299 / 175 | 139 / 175 |
| Pyright strict errors in selected files | 0 in 9 files | 0 in 10 files |

All original test IDs remain. Phases 1–4 added 53 cases and phase 5 added 13. The two Windows symlink skips require permissions unavailable in the test shell. Both runs emitted the previously observed runpy warning. No live providers were called. The [new coverage gate](../scripts/check_layer_coverage.py) requires complete statement coverage of the two engine validation files. It reports the rest of the engine separately.

Ruff 0.15.22 used the project rules for the SDK and an isolated pass over the full engine. Pyright 1.1.414 used Python 3.10 as its target. The strict profile now includes the framework configuration. For the wider diagnostic, both trees used basic mode with missing stub reports disabled and their respective src directories as import roots. Both have one additional engine warning. Diagnostic totals depend on inferred types, package versions and selected files. The 314 remaining basic errors are outside the strict gate. The local checks cover five import contracts. The remote CI matrix was not run.

Local wheel SHA-256 is `da6dd5f58990e49bc0ed7303d07ae4ff6615781455c3c974bc43d0eef8c8cc8f`. This build is a validation artifact. The original release and previous records retain their own identities.
