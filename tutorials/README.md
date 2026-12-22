# Tutorials · Agentic Systems 2.2.0

[Install the SDK](../INSTALL.md#run-this-checkout) and open [your first notebook](core/00_start.ipynb) with a fresh kernel. Run cells in order. The [notebook index](../docs/NOTEBOOKS.md) pairs every executable notebook with its generated reading view.

[Advanced tutorial: investigate a disputed invoice](../docs/INVOICE_AUDIT.md)

| Goal | Start here |
| --- | --- |
| Build a deterministic application | [Tools and Skills](core/01_tools_skills.md) → [Agents](core/02_agent_flows.md) → [Systems](core/03_system_flows.md) |
| Check a Tool directly and inspect failures | [Eval](core/05_eval.md) → [Results](core/06_results.md) |
| Process successive records | [Environment](core/04_environment.md) → [Context and Memory](core/08_context_memory.md) |
| Add a model or change frameworks | [Providers](providers/00_python.md) · [Orchestration](frameworks/01_langgraph.md) · [Execution controls](api/03_execution_controls.md) |

Keep the repository layout intact. The wheel contains the SDK and authoring Skill. Notebooks and their local data live in this repository. Skip cells marked `live` or `local-service` unless you have configured the required service and budget. Jupyter's **Run All** executes these cells too.

[API signatures](../docs/API_214_SURFACE.md) · [Examples](../examples/README.md) · [Documentation](../docs/README.md)
