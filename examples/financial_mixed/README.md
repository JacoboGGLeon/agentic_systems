# Financial System, step by step · 2.3.0rc1

[Python notebook](01_financial_system.ipynb) · [English reading view](01_financial_system.md) · [Mixed configuration](02_financial_system_mixed.executed.ipynb) · [Native local configuration](03_financial_system_native_local.executed.ipynb).

The first notebook is the reference source. The second repeats its code to preserve a shareable profile. The third selects native instead of Strands for local Ollama in mixed mode. All three default to Python. The two .executed filenames are historical. Their current copies contain no saved cell outputs. Follow the campaign reports below to inspect prior results.

The notebooks expose Pydantic, runtimes, Tools, Skills, Context, Memory, Agents, Graph, a System decision, Environment reward and isolated Eval. No application constructor is hidden in another example.

| Stage | Python | Mixed profile |
|---|---|---|
| Fee | Python/native | OpenAI gpt-4.1-mini/native |
| Audit | Python/native | Bedrock Qwen3-32B/Strands |
| Local verification | Python/native | Ollama local Qwen3 4B with Strands in 01 and 02, native in 03 |
| Final verification | Python/native | Ollama Cloud `gemma4:31b-cloud` with OpenAI Agents |

The local runtime allows 240 seconds for a cold start. Each of the other three actors gets 90 seconds. A single payment has a 600-second deadline. Environment and Eval each get 1200 seconds for two payments.

Before enabling `mixed`, configure the four routes and activate a persistent request budget in the runner. Setting `AGENTIC_BUDGET_FILE` alone does not enforce a limit. Count failed requests and retries against the budget.

All graphs use LangGraph. Amounts are MXN cents; no funds are transferred. Models select Tools; Python computes and applies rules. A 5000-cent payment is approved once and reviewed when repeated.

The first local/native campaign failed because endpoint selection used global Ollama configuration. That failed attempt remains evidence, not PASS. A historical workaround used explicit local/Strands configuration. A later corrected-wheel campaign restored local/native alongside OpenAI/native, Bedrock/Strands and Cloud/OpenAI Agents; sync/arun local/cloud checks are recorded in its own report. These campaigns do not automatically certify newly built artifacts.

[Original campaign](../../revisions/2.1.4/financial-mixed/01/REPORT.md) · [Connection correction and budget](../../revisions/2.1.4/ollama-connection-fix/01/live/REPORT.md).

The default execution profile is Python. Mixed requires environment credentials and an authorized active budget, not merely a profile change. Reading saved outputs consumes no inference. Complete RunResult, Context, Memory and lineage captures are retained with campaign evidence.

This notebook does not validate Bedrock amount:null, IAM/ADA, GPU vLLM, handoffs, MCP/A2A or Studio UI.
