# Install Agentic Systems 2.1.11

Choose one SDK installation in a clean Python 3.10–3.14 environment. Activate it before running the commands. In Jupyter use `%pip` in the active kernel, then restart it.

```bash
python -m venv .venv
```

Activate with `.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` in a POSIX shell.

## Published SDK

For the [first Tool and two Agent modes](docs/ONBOARDING_FIRST_RUN.md), install the [PyPI release](https://pypi.org/project/agentic-systems/2.1.11/).

```bash
python -m pip install "agentic-systems==2.1.11"
python -m agentic_systems.cli version
python -m pip check
```

The SDK includes the CLI and an authoring Skill. Get notebook sources and their local resources from the [matching release](https://github.com/JacoboGGLeon/agentic_systems/releases/tag/v2.1.11) or clone the repository for the current lessons.

## Run this checkout

For the diagnostics and teaching revisions described in this branch, start at the repository root in a fresh environment. The local code and published package share a version number. Check `agentic_systems.__file__` when comparing them.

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
assert toolkit.__version__ == "2.1.11"
print(sys.executable, toolkit.__file__)
```

Follow the [notebook index](docs/NOTEBOOKS.md) or [run one example](docs/EXAMPLES_GUIDE.md). Keep the original directory layout. Local validation skips `live` and `local-service` cells. Jupyter’s Run All does not skip them. Leave optional model switches off until you have credentials, an endpoint and an authorized budget.

## Optional integrations

| Task | Installation or guide |
|---|---|
| Add providers to the PyPI installation | `python -m pip install "agentic-systems[openai,bedrock,openai-agents,strands]==2.1.11"` |
| Configure an actor or Ollama endpoint | [Integrations](docs/INTEGRATIONS.md) |
| Prepare a vLLM server | [GPU environment](docs/VLLM_GPU_214.md) |
| Launch Studio | [Studio instructions](examples/agentic_systems_studio/README.md) |
| Diagnose AWS settings without authentication | [ADA guide](integrations/ada/README.md) |
| Install or export the authoring Skill | [CLI](docs/CLI.md) |

Keep secrets outside code and notebooks. Installing in Studio does not change a remote driver. Use the release manifest to verify downloaded artifacts and [review the scope of validation](docs/VALIDATION_2111.md). Earlier reports retain their own hashes.
