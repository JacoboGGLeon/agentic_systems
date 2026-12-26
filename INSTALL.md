# Install Agentic Systems 2.3.0rc1

Choose one SDK installation in a clean Python 3.10–3.14 environment. Activate it before running the commands. In Jupyter use `%pip` in the active kernel, then restart it.

```bash
python -m venv .venv
```

Activate with `.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` in a POSIX shell.

## Published SDK

For a version listed on [PyPI](https://pypi.org/project/agentic-systems/), install the matching distribution with `python -m pip install "agentic-systems==2.3.0rc1"`. Otherwise [run this checkout](#run-this-checkout) or install the verified wheel from a local directory. Check `agentic-systems version` before following the [first lesson](docs/ONBOARDING_FIRST_RUN.md).

## Optional Wallet candidate

Wallet 1.5.0 requires Systems >=2.1.10,<=2.2.0. Keep its Python package in a
separate environment; do not install it alongside this 2.3.0rc1 candidate or
bypass its constraints. The [historical paired instructions](docs/history/WALLET_150_SYSTEMS_220.md)
remain available. The separate [Wallet authoring companion](examples/skill_packages_interop/README.md)
is package-format interoperability data, not a compatible Wallet SDK release.

## Run this checkout

From the repository root in a fresh environment, install the base SDK for the [first Tool and two Agent modes](docs/ONBOARDING_FIRST_RUN.md).

```bash
python -m pip install .
python -m agentic_systems.cli version
python -m pip check
```

For the complete notebook suite use the editable installation and optional packages below. A command with a 2.3.0rc1 index pin requires a matching distribution. During preparation install the checkout or use the locally built wheels.

```bash
python -m pip install -e ".[bedrock,openai,openai-agents,strands]"
python -m pip install jupyterlab ipykernel nbformat nbclient "nbconvert==7.17.2" "matplotlib>=3.8"
python -m pip install ./integrations/ada "./examples/agentic_systems_studio[ui,notebook]"
python -m pip check
python -m agentic_systems.cli doctor
```

The last two packages are separate projects. Install ADA for the borrowed-session lesson and Studio for its UI and protocol labs. The base examples only need the SDK. For development checks install the `dev` extra as well. Always use a kernel from the chosen environment.

```python
import sys
import agentic_systems as toolkit
assert toolkit.__version__ == "2.3.0rc1"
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
