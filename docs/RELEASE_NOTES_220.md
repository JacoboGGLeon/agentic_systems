# Agentic Systems 2.2.0

## What changes for applications

Model-backed Agents now receive authored, nonblank Skill instructions together with their own instructions. Agent instructions, contracts and policies take precedence. Graphs and Python-runtime Agents follow Python code rather than model prompts. The Tokyo bakery walkthrough demonstrates the grammar with offline evidence.

For Bedrock, an explicit `runtime(api_key=...)` now selects the actor's own bearer token even when `AWS_BEARER_TOKEN_BEDROCK` is set. The SDK uses a dedicated session and ignores endpoint overrides from AWS profiles and the environment for this key. Without an explicit key or session, the environment token and the usual AWS credential chain remain available. Supply `session=...` alone to select IAM. The SDK rejects a session combined with an explicit key.

An Eval can now run a decorated Tool directly. Existing Agent, System and Environment targets keep their call signatures. Skill evaluation still uses an explicit Agent so that its runtime, instructions and Tool selection are part of the test. See [evaluation examples](EVALUATION.md).

```python
import agentic_systems as sdk

@sdk.tool
def increment(value: int) -> dict:
    return {"value": value + 1}

case = {"input": {"value": 3}, "expected": {"ok": True, "data": {"value": 4}}}
report = sdk.Eval("increment", unit=increment, cases=(case,)).run()
assert report.ok and report.usage["tool_calls"] == 1
```

An Agent can have a graph or a runtime. A System can compose either kind. All 21 public exports remain available. The [API reference](API_214_SURFACE.md) lists the signatures.

- The [CLI](CLI.md#provider-diagnostics) checks dependencies and configuration presence locally. Use `agentic-systems doctor --text` for a readable summary. Connection checks and live requests require explicit flags.
- The [notebook guide](NOTEBOOKS.md) separates offline lessons, loopback services and model calls. Recorded results keep their original SDK identity.
- Composition retains child IDs, usage and failure evidence. A shared high-resolution deadline prevents an already expired run from starting work on Windows. A late result retains its data and usage. A timeout does not forcibly terminate running code.

## Upgrading from 2.1.11

Install the [matching SDK and optional applications](../INSTALL.md#run-this-checkout) together. Export the authoring Skill from that installation to a fresh destination. Keep any existing Skill folder until you have reviewed local changes. Existing code that wraps a Tool in an Agent may keep doing so.

Wallet 1.4.1 requires Systems 2.1.10 or 2.1.11. Keep those applications in a separate environment. The [Wallet 1.5.0 integration](../INSTALL.md#optional-wallet-candidate) targets Systems 2.2.0 on Python 3.11–3.14. Preserve existing stores, budget identifiers and checkpoints.

See [validation scope](VALIDATION_220.md) for the distinction between offline checks and provider acceptance.
