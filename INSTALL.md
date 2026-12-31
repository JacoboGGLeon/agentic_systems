# Install Agentic Systems 2.4.0

Choose one SDK installation in a clean Python 3.10–3.14 environment. Activate it before running the commands. In Jupyter use `%pip` in the active kernel, then restart it.

```bash
python -m venv .venv
```

Activate with `.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` in a POSIX shell.

## Published SDK

This checkout targets the 2.4.0 candidate. Use the checkout instructions below until the release has been published. For local Tools, install the optional `[mcp]` extra from the candidate wheel and follow the [MCP guide](docs/MCP_240.md).

For a version listed on [PyPI](https://pypi.org/project/agentic-systems/), install the matching distribution with `python -m pip install "agentic-systems==2.4.0"`. Otherwise [run this checkout](#run-this-checkout) or install the verified wheel from a local directory. Check `agentic-systems version` before following the [first lesson](docs/ONBOARDING_FIRST_RUN.md).

## Optional Wallet candidate

Use a separate virtual environment for Wallet 1.5.0. Its declared range ends at SDK 2.2.0.

Follow the [invoice investigation](docs/INVOICE_AUDIT.md) to check the Environment stop rule and inspect Tool lineage offline.

Use Python 3.11–3.14 for Systems 2.2.0 with Wallet 1.5.0. Use the paired wheels below. Omit `[monitor]` for the Python API alone. If using local distributions, place both verified wheels in the current directory.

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

For CLI checks see [Wallet and SDK diagnostics](docs/CLI.md#wallet-and-sdk-diagnostics).
For authoring, install the SDK skill with `agentic-systems skill install`
and add the paired Wallet skill directory alongside it. Keep existing
destinations intact. Both skills are optional for Python applications.

## Run this checkout

From the repository root in a fresh environment, install the base SDK for the [first Tool and two Agent modes](docs/ONBOARDING_FIRST_RUN.md).

```bash
python -m pip install .
python -m agentic_systems.cli version
python -m pip check
```

## Historical lessons and applications

Start a second clean environment for the frozen Tokyo lessons, Studio and ADA. Both applications require SDK 2.2.0. Keep the SDK candidate in its own environment.

```bash
python -m pip install "./agentic_systems-2.2.0-py3-none-any.whl[bedrock,openai,openai-agents,strands]"
python -m pip install jupyterlab ipykernel nbformat nbclient "nbconvert==7.17.2" "matplotlib>=3.8"
python -m pip install ./integrations/ada "./examples/agentic_systems_studio[ui,notebook]"
python -m pip check
python -m agentic_systems.cli doctor
```

The last two packages are separate projects. Install ADA for the borrowed-session lesson and Studio for its UI and protocol labs. The base examples only need the SDK. For development checks install the `dev` extra as well. Always use a kernel from the chosen environment.

```python
import sys
import agentic_systems as toolkit
assert toolkit.__version__ == "2.2.0"
print(sys.executable, toolkit.__file__)
```

Follow the [notebook index](docs/NOTEBOOKS.md) or [run one example](docs/EXAMPLES_GUIDE.md). Keep the original directory layout. Local validation skips `live` and `local-service` cells. Jupyter’s Run All does not skip them. Leave optional model switches off until you have credentials, an endpoint and an authorized budget.

## Optional integrations

| Task | Installation or guide |
|---|---|
| Add providers to the local installation | `python -m pip install ".[openai,bedrock,openai-agents,strands]"` |
| Configure an actor or Ollama endpoint | [Integrations](docs/INTEGRATIONS.md) |
| Prepare a vLLM server | [GPU environment](docs/VLLM_GPU_214.md) |
| Launch Studio | [Studio instructions](examples/agentic_systems_studio/README.md) |
| Diagnose AWS settings without authentication | [ADA guide](integrations/ada/README.md) |
| Install or export the authoring Skill | [CLI](docs/CLI.md) |

Keep secrets outside code and notebooks. Installing in Studio does not change a remote driver. Use the release manifest to verify downloaded artifacts and [review the scope of validation](docs/VALIDATION_220.md). Earlier reports retain their own hashes.
