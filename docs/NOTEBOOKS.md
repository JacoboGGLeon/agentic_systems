# Notebook guide · Agentic Systems 2.3.0rc1

[Prepare the environment](../INSTALL.md) and keep the repository layout intact. Start with a fresh kernel for each lesson. Select **Read** for the generated Markdown view or **Run** for the source notebook. The [short walkthrough](ONBOARDING_FIRST_RUN.md) needs only the base SDK.

For a short [Environment and lineage exercise](INVOICE_AUDIT.md), run the invoice example in a fresh kernel. [Optional Wallet capture](../INSTALL.md#optional-wallet-candidate) lets you recover it after restarting.

The offline validator skips cells tagged `live` or `local-service`. In Jupyter, skip these cells manually. Check the model, credentials, endpoints and budget before using services. The payment and time series lessons also have explicit switches that default to offline execution.

[SDK guide](README.md) · [Example catalog](../examples/README.md) · [Archived notebooks and recorded versions](ARCHIVE.md)

## London bakery

[Read](../examples/bakery/London.md) · [Run](../examples/bakery/London.ipynb) · Compare two offers, simulate inventory and optionally continue in Wallet.

## First operations

| Lesson | Resources and scope | Open |
|---|---|---|
| Your first graph-backed Agent | base SDK | [Read](../tutorials/core/00_start.md) · [Run](../tutorials/core/00_start.ipynb) |
| Tools and Skills | checkout | [Read](../tutorials/core/01_tools_skills.md) · [Run](../tutorials/core/01_tools_skills.ipynb) |
| Agent: sequence, branches and decisions | base SDK | [Read](../tutorials/core/02_agent_flows.md) · [Run](../tutorials/core/02_agent_flows.ipynb) |
| A System coordinates two Agents | base SDK | [Read](../tutorials/core/03_system_flows.md) · [Run](../tutorials/core/03_system_flows.ipynb) |
| Environment: observe and transition | base SDK | [Read](../tutorials/core/04_environment.md) · [Run](../tutorials/core/04_environment.ipynb) |
| Evaluate a Tool and a Skill used by an Agent | local checkout for direct Tool evaluation | [Read](../tutorials/core/05_eval.md) · [Run](../tutorials/core/05_eval.ipynb) |
| Results, limits and lineage | base SDK | [Read](../tutorials/core/06_results.md) · [Run](../tutorials/core/06_results.ipynb) |
| Orders: seven Agents and decisions | checkout, offline guard | [Read](../tutorials/core/07_order_challenge.md) · [Run](../tutorials/core/07_order_challenge.ipynb) |
| Context, Memory and lineage | base SDK | [Read](../tutorials/core/08_context_memory.md) · [Run](../tutorials/core/08_context_memory.ipynb) |

## Controls

| Lesson | Resources and scope | Open |
|---|---|---|
| One runtime, three actor frameworks | openai-agents + strands | [Read](../tutorials/api/01_runtime_framework.md) · [Run](../tutorials/api/01_runtime_framework.ipynb) |
| Contracts and a fixture judge | base SDK | [Read](../tutorials/api/02_contracts_judges.md) · [Run](../tutorials/api/02_contracts_judges.ipynb) |
| Deadlines, retries and concurrency | base SDK | [Read](../tutorials/api/03_execution_controls.md) · [Run](../tutorials/api/03_execution_controls.ipynb) |

## Orchestration and actor frameworks

| Lesson | Resources and scope | Open |
|---|---|---|
| LangGraph: orchestration and pause | base SDK | [Read](../tutorials/frameworks/01_langgraph.md) · [Run](../tutorials/frameworks/01_langgraph.ipynb) |
| OpenAI Agents: actor and handoff | openai-agents | [Read](../tutorials/frameworks/02_openai_agents.md) · [Run](../tutorials/frameworks/02_openai_agents.ipynb) |
| AWS Strands: actor, MCP and A2A | strands, Studio for protocols | [Read](../tutorials/frameworks/03_strands.md) · [Run](../tutorials/frameworks/03_strands.ipynb) |
| Three actors in one System | openai-agents + strands | [Read](../tutorials/frameworks/04_interoperability.md) · [Run](../tutorials/frameworks/04_interoperability.ipynb) |

## Providers

| Lesson | Resources and scope | Open |
|---|---|---|
| One Tool with the Python runtime | base SDK | [Read](../tutorials/providers/00_python.md) · [Run](../tutorials/providers/00_python.ipynb) |
| OpenAI configuration and live execution | openai for live calls | [Read](../tutorials/providers/01_openai.md) · [Run](../tutorials/providers/01_openai.ipynb) |
| Ollama Cloud configuration and live execution | Ollama Cloud for live calls | [Read](../tutorials/providers/02_ollama.md) · [Run](../tutorials/providers/02_ollama.ipynb) |
| Bedrock with a bearer token | bedrock for live calls | [Read](../tutorials/providers/03_bedrock.md) · [Run](../tutorials/providers/03_bedrock.ipynb) |
| Qwen and vLLM: preparation | vllm-client, GPU server for live work | [Read](../tutorials/providers/04_vllm_serving.md) · [Run](../tutorials/providers/04_vllm_serving.ipynb) |
| Local Ollama and GPU checks | local Ollama for live calls | [Read](../tutorials/providers/05_ollama_gpu.md) · [Run](../tutorials/providers/05_ollama_gpu.ipynb) |

## Applied examples

| Lesson | Resources and scope | Open |
|---|---|---|
| Studio: visible conversational grammar | openai-agents + strands, Studio for UI | [Read](../examples/agentic_systems_studio/notebooks/01_studio.md) · [Run](../examples/agentic_systems_studio/notebooks/01_studio.ipynb) |
| Trace an invoice from Tool to Environment | checkout, offline guard | [Read](../examples/api_214/01_api.md) · [Run](../examples/api_214/01_api.ipynb) |
| Invoice reference with a portable Skill | checkout | [Read](../examples/api_walkthrough/01_api_user_guide.md) · [Run](../examples/api_walkthrough/01_api_user_guide.ipynb) |
| Borrow an AWS session offline | bedrock + ADA | [Read](../examples/aws_session/01_aws_session.md) · [Run](../examples/aws_session/01_aws_session.ipynb) |
| Verify a fee across nested units | base SDK | [Read](../examples/checked_composition/01_checked_composition.md) · [Run](../examples/checked_composition/01_checked_composition.ipynb) |
| Compare Agent and System graphs | checkout, openai-agents + strands | [Read](../examples/common_graph/01_common_graph.md) · [Run](../examples/common_graph/01_common_graph.ipynb) |
| Context, Memory and lineage | base SDK | [Read](../examples/context_memory_lineage/01_context_memory_lineage.md) · [Run](../examples/context_memory_lineage/01_context_memory_lineage.ipynb) |

## One payment workflow, three teaching copies

Start with the reference. The mixed copy repeats its code. The native copy changes the optional local actor. All three start in Python mode. See [financial profiles and recorded results](../examples/financial_mixed/README.md) before enabling any service.

| Lesson | Resources and scope | Open |
|---|---|---|
| Payment workflow reference | Python reference | [Read](../examples/financial_mixed/01_financial_system.md) · [Run](../examples/financial_mixed/01_financial_system.ipynb) |
| Payment variant with local Strands verification | mixed configuration | [Read](../examples/financial_mixed/02_financial_system_mixed.executed.md) · [Run](../examples/financial_mixed/02_financial_system_mixed.executed.ipynb) |
| Payment variant with local native verification | native configuration | [Read](../examples/financial_mixed/03_financial_system_native_local.executed.md) · [Run](../examples/financial_mixed/03_financial_system_native_local.executed.ipynb) |
| Lineage and Memory that change decisions | base SDK | [Read](../examples/lineage_memory/01_lineage_memory_decisions.md) · [Run](../examples/lineage_memory/01_lineage_memory_decisions.ipynb) |

## Current application and historical data

Run the application for a new experiment. Use the viewer only to inspect archived results. Its original purpose note mentions 2.1.9, its current target is 2.3.0rc1 and both saved manifests identify SDK 2.1.8.

| Lesson | Resources and scope | Open |
|---|---|---|
| Time series discovery with a frozen dataset | matplotlib, bedrock + openai-agents | [Read](../examples/time_series_discovery_219/ADA_Time_Series_Discovery_219_Core.md) · [Run](../examples/time_series_discovery_219/ADA_Time_Series_Discovery_219_Core.ipynb) |
| Read recorded time series results | historical 2.1.8 JSON files | [Read](../examples/time_series_discovery_219/Recorded_Outputs.md) · [Run](../examples/time_series_discovery_219/Recorded_Outputs.ipynb) |
