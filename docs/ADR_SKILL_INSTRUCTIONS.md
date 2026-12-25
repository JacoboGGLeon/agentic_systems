# ADR: Skill instructions in model-backed actors

Status: proposed, local candidate.

## Context
Skill instructions were retained in inspection and engine skill prompts but were not included in the model-backed actor instructions. A declarative capability could therefore silently lose its authored guidance.

## Decision
At the shared public Agent-to-engine boundary, append each non-empty, developer-authored Skill's name and instructions in declaration order as JSON records, only for model-backed runtimes. Explicit Agent instructions, contracts and policies take precedence over Skill guidance. The latter is a prompt convention, not an enforcement mechanism; contracts and policies remain checked by existing execution machinery. Context and user input are not promoted into Skill instructions. No change to Graph or Python execution, tool discovery, public signatures, or empty-skill prompts.

## Alternatives and implications
Copying text manually into Agent instructions duplicates ownership. Composing independently in each provider risks differences and repeated text. Central composition preserves one grammar. Existing model actors with non-empty Skill instructions now receive more prompt content; their outputs and token usage can change. A removal of this isolated change restores the previous behavior. Never place secrets or untrusted retrieved content in authored instructions.

## Acceptance
Reproduce the missing guidance, inspect the shared actor boundary across frameworks/providers, verify empty guidance and Python execution unchanged, then separately measure bounded live inference. Provider compliance with instructions is probabilistic; successful cases do not prove general policy enforcement.

## Local verification (2026-12-24)
The candidate passed 133 selected pytest cases. Three native actors (GPT-4.1 mini, Ollama Cloud Gemma 4 31B, local Qwen3 4B) each selected the Skill-specified Tool argument, received the Tool-issued synthetic receipt, and returned a matching structured RunResult with valid invariants. Six HTTP 200 responses; process exit 0. The earlier one-turn attempt selected all nine correct arguments but did not complete. The live check covered Native only; OpenAI Agents and Strands were exercised at the shared prompt boundary offline. No release was published.
