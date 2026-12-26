# Examples by task · Agentic Systems 2.3.0rc1

[Start with one Tool](../docs/ONBOARDING_FIRST_RUN.md) · [Install the checkout](../INSTALL.md#run-this-checkout) · [Run a lesson](../docs/EXAMPLES_GUIDE.md) · [Notebooks](../docs/NOTEBOOKS.md)

Choose a source in the table. For a Python example, run `python scripts/run_example.py examples/patterns/text_analysis/example.py` from the repository root and replace the path with your chosen source. Open notebooks in a fresh kernel. The [local protocol lab](patterns/strands_protocol_graph/README.md) has a separate command.

## Requirements

- **base** — Installed SDK and repository files. No model calls.
- **actors** — Install the openai-agents and strands extras. The actors use deterministic Python.
- **ada** — Install the bedrock extra and the ADA package from integrations/ada. Uses a fixture session.
- **protocols** — Install strands and Studio with its frameworks extra. Starts two loopback transports with a fixture model.
- **notebook** — Use a fresh Jupyter kernel with the base SDK and the repository checkout.

[Payment profiles](financial_mixed/README.md) · [Shared graph lesson](common_graph/README.md) · [Checked composition](checked_composition/README.md) · [Time series](time_series_discovery_219/ADA_Time_Series_Discovery_219_Core.md)

## Applications

| Task and primary source | Profile | Variants and related examples |
|---|---|---|
| [Agentic systems creator](applications/agentic_systems_creator/example.py) — Inspect, install and export the bundled authoring skill. | base | [Guide](applications/agentic_systems_creator/README.md) · [Package install](package_install/example.py) |
| [Research synthesis](applications/research_synthesis/example.py) — Distinguish structured claims with declared references from claims without them. | base | [Guide](applications/research_synthesis/README.md) · [Claim review](patterns/claim_review/example.py) · [Typed claim review](patterns/typed_claim_review/example.py) |
| [Decision intelligence](applications/decision_intelligence/example.py) — Apply an explicit scoring rule to supplied facts. | base | [Guide](applications/decision_intelligence/README.md) |
| [Incident response](applications/incident_response/example.py) — Map supplied events to a reproducible incident decision. | base | [Guide](applications/incident_response/README.md) |
| [Code review](applications/code_review/example.py) — Inspect Python syntax and return annotations with the AST. | base | [Guide](applications/code_review/README.md) |
| [Data quality](applications/data_quality/example.py) — Count duplicate identifiers and missing amounts in supplied records. | base | [Guide](applications/data_quality/README.md) |
| [Prompt security](applications/prompt_security/example.py) — Flag suspicious instructions using visible deterministic rules. | base | [Guide](applications/prompt_security/README.md) |
| [Meeting action center](applications/meeting_action_center/example.py) — Parse notes in a known format into action items. | base | [Guide](applications/meeting_action_center/README.md) |
| [Quantitative analysis](applications/quantitative_analysis/example.py) — Sum decimal amounts without binary floating-point arithmetic. | base | [Guide](applications/quantitative_analysis/README.md) |
| [Customer support](applications/customer_support/example.py) — Route a supplied support request using an explicit team-selection rule. | base | [Guide](applications/customer_support/README.md) |
| [Refund resolution](applications/refund_resolution/example.py) — Decide refund eligibility from amount, currency and account age. | base | [Guide](applications/refund_resolution/README.md) · [Order fulfillment](order_fulfillment/example.py) |
| [Unified grammar](flow_semantics/example.py) — Compose sequence, branches and decisions with the public Graph API. | base | [Guide](applications/unified_grammar/README.md) · [02_agent_flows](../tutorials/core/02_agent_flows.ipynb) · [example](grammar_tour/example.py) · [example](unified_grammar/example.py) · [example](applications/unified_grammar/example.py) |
| [Order fulfillment](order_fulfillment/example.py) — Coordinate order validation, price/stock checks, policy and decisions. | base | [Guide](order_fulfillment/README.md) · [07_order_challenge](../tutorials/core/07_order_challenge.ipynb) · [Refund resolution](applications/refund_resolution/example.py) |
| [Retired accountability otc](applications/retired_accountability_otc/example.py) — Examine the synthetic replacement for a retired accountability experiment. | base | [Guide](applications/retired_accountability_otc/README.md) |
| [Framework interop](framework_interop/example.py) — Coordinate native, OpenAI Agents and Strands actors through one Graph. | actors | [Guide](framework_interop/README.md) · [04_interoperability](../tutorials/frameworks/04_interoperability.ipynb) · [Provider framework conformance](validation/provider_framework_conformance/example.py) · [Studio](agentic_systems_studio/example.py) |
| [Studio](agentic_systems_studio/example.py) — Exercise the offline conversation fixture and its calculator/context behavior. | actors | [Guide](agentic_systems_studio/README.md) · [01_studio](agentic_systems_studio/notebooks/01_studio.ipynb) · [Strands protocol graph](patterns/strands_protocol_graph/example.py) · [Bounded conversation](patterns/bounded_conversation/example.py) · [Framework interop](framework_interop/example.py) |
| [Invoice walkthrough](api_walkthrough/example.py) — Compute invoice tax, route approval and evaluate two subtotals. | base | [Guide](api_walkthrough/README.md) · [01_api_user_guide](api_walkthrough/01_api_user_guide.ipynb) · [01_api](api_214/01_api.ipynb) · [Core notebook sequence](../tutorials/core/00_start.ipynb) |

## Patterns and controls

| Task and primary source | Profile | Variants and related examples |
|---|---|---|
| [Semantic calculation](patterns/semantic_calculation/example.py) — Separate verified multiplication from presentation of its result. | base | [Guide](patterns/semantic_calculation/README.md) · [Two phase poem](patterns/two_phase_poem/example.py) |
| [Text analysis](patterns/text_analysis/example.py) — Count words, unique words and exact evidence mentions in supplied text. | base | [Guide](patterns/text_analysis/README.md) |
| [Scope clarification](patterns/scope_clarification/example.py) — Return an explicit outside-scope decision for an undeclared operation. | base | [Guide](patterns/scope_clarification/README.md) |
| [Evidence grounded poem](patterns/evidence_grounded_poem/example.py) — Check supplied candidate poems for format and a verified number. | base | [Guide](patterns/evidence_grounded_poem/README.md) · [Two phase poem](patterns/two_phase_poem/example.py) |
| [Controlled failure](patterns/controlled_failure/example.py) — Inspect the structured error and evidence from an intentionally failed operation. | base | [Guide](patterns/controlled_failure/README.md) · [Execution lifecycle](execution_lifecycle/example.py) |
| [Strands protocol graph](patterns/strands_protocol_graph/example.py) — Use real local MCP/A2A services through Strands in a separate service profile. | protocols | [Guide](patterns/strands_protocol_graph/README.md) · [03_strands](../tutorials/frameworks/03_strands.ipynb) · [Studio](agentic_systems_studio/example.py) |
| [Bounded conversation](patterns/bounded_conversation/example.py) — Retain an explicit bounded conversation window. | base | [Guide](patterns/bounded_conversation/README.md) · [Studio](agentic_systems_studio/example.py) |
| [Two phase poem](patterns/two_phase_poem/example.py) — Preserve Tool evidence while formatting a supplied response. | base | [Guide](patterns/two_phase_poem/README.md) · [Semantic calculation](patterns/semantic_calculation/example.py) · [Evidence grounded poem](patterns/evidence_grounded_poem/example.py) |
| [Compact evaluation](patterns/compact_evaluation/example.py) — Evaluate a saved execution and inspect its compact trace. | base | [Guide](patterns/compact_evaluation/README.md) · [Saved execution eval](patterns/saved_execution_eval/example.py) · [Results lineage](results_lineage/example.py) |
| [Claim review](patterns/claim_review/example.py) — Apply explicit checks to structured claims. | base | [Guide](patterns/claim_review/README.md) · [Research synthesis](applications/research_synthesis/example.py) · [Typed claim review](patterns/typed_claim_review/example.py) |
| [Typed claim review](patterns/typed_claim_review/example.py) — Reject supplied claims that violate the declared input schema. | base | [Guide](patterns/typed_claim_review/README.md) · [Research synthesis](applications/research_synthesis/example.py) · [Claim review](patterns/claim_review/example.py) |
| [Judge calibration](patterns/judge_calibration/example.py) — Combine exact expectations with a deterministic fixture judge. | base | [Guide](patterns/judge_calibration/README.md) · [Fixed judge pilot](patterns/fixed_judge_pilot/example.py) · [Evaluation checks](evaluation_checks/example.py) |
| [Long environment](patterns/long_environment/example.py) — Accumulate bounded episode memory without contaminating the next execution. | base | [Guide](patterns/long_environment/README.md) · [08_context_memory](../tutorials/core/08_context_memory.ipynb) · [Episode memory](episode_memory/example.py) · [Lineage memory](lineage_memory/01_lineage_memory_decisions.ipynb) |
| [Saved execution eval](patterns/saved_execution_eval/example.py) — Restore RunResult and evaluate the saved execution evidence. | base | [Guide](patterns/saved_execution_eval/README.md) · [Compact evaluation](patterns/compact_evaluation/example.py) |
| [Fixed judge pilot](patterns/fixed_judge_pilot/example.py) — Ensure an optimistic fixture judge cannot approve an incorrect exact result. | base | [Guide](patterns/fixed_judge_pilot/README.md) · [Judge calibration](patterns/judge_calibration/example.py) · [Unambiguous lm gate](patterns/unambiguous_lm_gate/example.py) |
| [Unambiguous lm gate](patterns/unambiguous_lm_gate/example.py) — Distinguish exact matching from loose textual resemblance. | base | [Guide](patterns/unambiguous_lm_gate/README.md) · [Fixed judge pilot](patterns/fixed_judge_pilot/example.py) |
| [Core notebook sequence](../tutorials/core/00_start.ipynb) — Follow the active notebook lessons for core concepts, providers and actors. | notebook | [Invoice walkthrough](api_walkthrough/example.py) |
| [Tool contracts](tool_contracts/example.py) — Check typed Tool inputs/outputs, async execution and an invalid input. | base | [Guide](tool_contracts/README.md) · [01_tools_skills](../tutorials/core/01_tools_skills.ipynb) · [Portable skills](portable_skills/example.py) |
| [Portable skills](portable_skills/example.py) — Load a local Skill with sibling imports and a versioned capability. | base | [Guide](portable_skills/README.md) · [01_tools_skills](../tutorials/core/01_tools_skills.ipynb) · [Tool contracts](tool_contracts/example.py) |
| [Flow semantics](flow_semantics/example.py) — Run sequence, disjoint branches and conditional decisions with LangGraph. | base | [Guide](flow_semantics/README.md) · [01_common_graph](common_graph/01_common_graph.ipynb) |
| [Execution lifecycle](execution_lifecycle/example.py) — Compare direct, compiled and async execution with controlled exhaustion. | base | [Guide](execution_lifecycle/README.md) · [06_results](../tutorials/core/06_results.ipynb) · [Controlled failure](patterns/controlled_failure/example.py) · [API contract lab](validation/api_contract_lab/example.py) · [Execution controls](execution_controls/example.py) |
| [Results lineage](results_lineage/example.py) — Check result serialization, invariants, execution hierarchy and lineage. | base | [Guide](results_lineage/README.md) · [06_results](../tutorials/core/06_results.ipynb) · [Compact evaluation](patterns/compact_evaluation/example.py) · [Lineage memory](lineage_memory/01_lineage_memory_decisions.ipynb) |
| [Episode memory](episode_memory/example.py) — Observe, update and stop episodes while retaining execution identity. | base | [Guide](episode_memory/README.md) · [04_environment](../tutorials/core/04_environment.ipynb) · [Long environment](patterns/long_environment/example.py) · [Lineage memory](lineage_memory/01_lineage_memory_decisions.ipynb) |
| [Evaluation checks](evaluation_checks/example.py) — Combine exact expectations, checks and a business metric with a negative control. | base | [Guide](evaluation_checks/README.md) · [05_eval](../tutorials/core/05_eval.ipynb) · [Judge calibration](patterns/judge_calibration/example.py) |
| [Model serving](model_serving/example.py) — Inspect artifact and server configuration without GPU startup or model inference. | base | [Guide](model_serving/README.md) · [04_vllm_serving](../tutorials/providers/04_vllm_serving.ipynb) · [vLLM colab](validation/vllm_colab/example.py) |
| [Package install](package_install/example.py) — Inspect the installed SDK version and public API identity. | base | [Guide](package_install/README.md) · [Agentic systems creator](applications/agentic_systems_creator/example.py) |
| [Agent contracts](agent_contracts/example.py) — Check required/allowed Tools, actor budgets and output schemas with three Python actors. | actors | [Guide](agent_contracts/README.md) · [02_contracts_judges](../tutorials/api/02_contracts_judges.ipynb) · [Provider framework conformance](validation/provider_framework_conformance/example.py) · [Execution controls](execution_controls/example.py) |
| [Execution controls](execution_controls/example.py) — Check actor limits, shared deadlines and invalid runtime configuration. | base | [Guide](execution_controls/README.md) · [03_execution_controls](../tutorials/api/03_execution_controls.ipynb) · [Execution lifecycle](execution_lifecycle/example.py) · [Agent contracts](agent_contracts/example.py) |
| [Lineage memory](lineage_memory/01_lineage_memory_decisions.ipynb) — Use earlier Agent evidence and prior episodes to change a payment decision. | base | [example](lineage_memory/example.py) · [Long environment](patterns/long_environment/example.py) · [Results lineage](results_lineage/example.py) · [Episode memory](episode_memory/example.py) |

## Validation and configuration

| Task and primary source | Profile | Variants and related examples |
|---|---|---|
| [API contract lab](validation/api_contract_lab/example.py) — Check that compiling a declared unit preserves its execution result. | base | [Guide](validation/api_contract_lab/README.md) · [Execution lifecycle](execution_lifecycle/example.py) |
| [Provider framework conformance](validation/provider_framework_conformance/example.py) — Exercise native, OpenAI Agents and Strands with deterministic Python. | actors | [Guide](validation/provider_framework_conformance/README.md) · [01_runtime_framework](../tutorials/api/01_runtime_framework.ipynb) · [Agent contracts](agent_contracts/example.py) · [Framework interop](framework_interop/example.py) |
| [vLLM colab](validation/vllm_colab/example.py) — Inspect a vLLM runtime declaration without starting a GPU server. | base | [Guide](validation/vllm_colab/README.md) · [04_vllm_serving](../tutorials/providers/04_vllm_serving.ipynb) · [Model serving](model_serving/example.py) |
| [AWS iam](validation/aws_iam/example.py) — Declare a Bedrock runtime without embedding an API key. | base | [Guide](validation/aws_iam/README.md) · [ADA iam](validation/ada_iam/example.py) · [AWS session](aws_session/example.py) |
| [ADA iam](validation/ada_iam/example.py) — Inspect a Bedrock configuration for an enterprise workload. | base | [Guide](validation/ada_iam/README.md) · [AWS iam](validation/aws_iam/example.py) · [AWS session](aws_session/example.py) |
| [AWS session](aws_session/example.py) — Borrow a platform AWS session for configuration-only inspection and optional ADA diagnostics. | ada | [Guide](aws_session/README.md) · [01_aws_session](aws_session/01_aws_session.ipynb) · [AWS iam](validation/aws_iam/example.py) · [ADA iam](validation/ada_iam/example.py) |

## Evidence

[catalog.json](catalog.json) preserves stable IDs and historical validation records. The current profile and command describe how to repeat the example. The recorded hash and status describe the older artifact. See [archive notes](../docs/ARCHIVE.md).
