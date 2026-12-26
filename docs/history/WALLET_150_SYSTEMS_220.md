# Separate Wallet 1.5.0 / Systems 2.2.0 environment

Historical dependency pair; not the 2.3 candidate.

## Optional Wallet candidate

Follow the [invoice investigation](../INVOICE_AUDIT.md) to check the Environment stop rule and inspect Tool lineage offline.

Use Python 3.11–3.14 for Systems 2.2.0 with Wallet 1.5.0. For a pair available on your index, install `"agentic-systems==2.2.0" "agentic-wallet[monitor]==1.5.0"` together with pip. Omit `[monitor]` for the Python API alone. If using local distributions, place both verified wheels in the current directory.

```bash
python -m pip install ./agentic_systems-2.2.0-py3-none-any.whl "./agentic_wallet-1.5.0-py3-none-any.whl[monitor]"
python -m pip check
agentic-systems doctor --text
```

The following check uses a local directory, requires no credentials and makes
no model calls. Start in a fresh working directory. Run the second block in
another process with the same working directory to verify persistence.

```python
import agentic_systems as toolkit
import agentic_wallet as walletkit

@toolkit.tool
def increment(value: int) -> dict:
    """Increment a counter."""
    return {"value": value + 1}

actor = toolkit.Agent(
    "counter", runtime=toolkit.runtime(provider="python-runtime"),
    skills=(toolkit.skill(name="math", tools=(increment,)),),
)
wallet = walletkit.activate(path="./my-wallet")
try:
    result = actor.run({"value": 2})
    assert result.ok and result.data["value"] == 3
    assert wallet.execution(result.execution_id).evidence() == result.evidence()
finally:
    wallet.deactivate()
```

```python
import agentic_wallet as walletkit

reader = walletkit.open(path="./my-wallet")
history = reader.history()
assert history.total == 1
assert reader.execution(history[0].id).evidence()["data"]["value"] == 3
```

With an existing destination, `walletkit.activate()` captures subsequent supported runs in this process. For a temporary destination use `with walletkit.capture(path="./research") as research:`. A boto3 session supplied to Wallet storage selects S3 access. A session supplied to a Systems Bedrock runtime selects IAM for inference. Neither operation starts a notebook kernel.

For CLI checks see [Wallet and SDK diagnostics](../CLI.md#wallet-and-sdk-diagnostics).
For authoring, install the SDK skill with `agentic-systems skill install`
and add the paired Wallet skill directory alongside it. Keep existing
destinations intact. Both skills are optional for Python applications.
