# CLI · Agentic Systems 2.3.0rc1

The SDK installs `agentic-systems`. Run it in the environment containing the SDK.

## Wallet and SDK diagnostics

Follow the [invoice investigation](INVOICE_AUDIT.md) to check the Environment stop rule and inspect Tool lineage offline.

For SDK diagnostics use
`agentic-systems doctor` to inspect SDK dependencies and provider configuration
offline. Use `agentic-wallet doctor` to inspect the configured storage identity
in read-only mode. A configured S3 destination may contact AWS. Neither command
requests inference by default. Wallet budgets do not cover direct HTTP probes
from Systems Doctor. Keep `--live` for separately authorized tests.

Wallet commands belong to its [separate compatible environment](../INSTALL.md#optional-wallet-candidate);
Wallet 1.5.0 cannot be resolved alongside Systems 2.3.0rc1.

## SDK commands

| Command | Result | Boundary |
| --- | --- | --- |
| `version` | Version of the loaded SDK | Works before runtime dependencies are available |
| `api` | JSON with `version` and the 22 names in `public_api` | Lists declared exports without loading each implementation |
| `doctor` | JSON with interpreter, SDK path, dependencies and configuration presence | Offline by default, no secret values |
| `skill info` | SDK version, source and SHA-256 per authoring file | Reads local resources |
| `skill install [destination]` | New skill folder; defaults to `.agents/skills/agentic-systems` | Refuses existing files, directories and symlinks |
| `skill export skill.zip` | ZIP with `agentic-systems/SKILL.md` and resources | Refuses existing paths; manual import required |

```bash
agentic-systems version
agentic-systems api
agentic-systems doctor
agentic-systems skill info
agentic-systems skill install
agentic-systems skill export skill.zip
```

Use `python -m agentic_systems.cli doctor` to run the same command with a specific
Python interpreter. Replace `doctor` with any command above, or pass `--help`,
`doctor --help` or `skill --help`. Successful commands print to stdout and exit
with 0. Invalid arguments and refused skill operations print to stderr and exit
with 2. Quote paths containing spaces.

## Read the diagnostic before running a notebook

The detailed dependency report below describes this checkout and wheels built
from it. The original 2.1.11 release has a shorter report. Check the loaded
package path when comparing installations.

Compare `interpreter` to the notebook kernel's `sys.executable`. Check `sdk_path`,
`version` and `distribution_version` if a checkout shadows an installation.
`requirements_source` identifies wheel metadata (`Requires-Dist`) or a source
checkout (`pyproject.toml`). If this field is `unavailable`, the full check could
not run. Check the installation and any reported missing parser such as
`packaging`. You can still run `version` and `--help`.

Read `dependencies` by distribution name. Each entry identifies the Python module,
whether it is required, its integration extras, the required and installed versions,
and the import result. A missing optional integration only matters if you use it.
`broken` indicates an import error despite a compatible version. `unmanaged`
indicates a discoverable module without distribution metadata. The legacy
`optional_dependencies` flags still indicate module discovery alone.

For example, LangGraph 1.0.7 can be importable and still be `incompatible` with
`>=1.2.11,<2`. For a missing or incompatible package, `install_argv` gives the
arguments to run pip in the reported interpreter. Run the command yourself,
then restart the kernel and check again. A completed report exits with code 0
even when it finds conflicts. Inspect the individual results in automation.

### Provider diagnostics

```bash
agentic-systems doctor --text
agentic-systems doctor --json --env-file .env --provider openai
agentic-systems doctor --text --provider bedrock --env-file .env
```

Plain `doctor` keeps JSON and its original dependency `scope`. The additional
`configuration` fields are booleans. The process environment wins over file
values, including empty variables. Offline mode reads a local `.env` when
present. Use UTF-8, one KEY=value per line, optional export, single or double
quotes and whitespace before comments. No interpolation or shell execution.
Only recognized variables are read into the report logic. A provider filter
limits configuration and probes. The installation inventory stays complete.

| Provider | Local configuration | Model required for live |
|---|---|---|
| python | Built in | None |
| openai | OPENAI_API_KEY | OPENAI_MODEL |
| bedrock | AWS_REGION or AWS_DEFAULT_REGION plus AWS_BEARER_TOKEN_BEDROCK, AWS_PROFILE or a key pair | BEDROCK_MODEL_ID |
| ollama | OLLAMA_BASE_URL | OLLAMA_MODEL |
| vllm | VLLM_BASE_URL and optionally VLLM_API_KEY | VLLM_MODEL |

Network modes use process variables only unless you explicitly pass
`--env-file`. Review the file and destination before doing so. Keep a vLLM
token and its URL together. Remote token endpoints require HTTPS.

- `doctor --check-connections --provider openai` requests a model list.
  Omit the filter to check all configured services. A denied list request
  does not establish whether a model can be invoked.
- `doctor --live --provider openai` sends a short request to one configured
  model and may incur charges. Use only with authorization. There is no
  automatic live fallback. Bedrock IAM requires the bedrock extra.

Dependency status measures installation. Configured means the indicated
settings are present. An HTTP response proves reachability. A successful
OpenAI or Bedrock operation also confirms access. Ollama and vLLM can allow
anonymous access, so authentication stays unknown. Verified requires a
successful live response. Null means unconfirmed. Check `attempted`,
`inference_requested` and `error` on failures. A timed-out live request can
still incur charges even when `inference_executed` is false.

## Install or export the authoring skill

The authoring skill helps coding assistants build applications. Runtime skills
use `toolkit.skill(...)` and `load_skill(...)`. Inspect `skill info` first.
The `source` field is `bundled` for packaged resources or `checkout` for a
source installation without those resources. Bundled resources take precedence.
The `files` mapping uses relative paths and SHA-256 digests. See the [safe update guide](AUTHORING_SKILL.md) for differences between the original ZIP and the ADA revision.

Both operations print the destination path. Choose a fresh destination, even
for updates. Existing files, directories and dangling symbolic links are
refused. Export requires a `.zip` suffix. Copying and exporting work offline
and leave registration and activation to the user.

## Optional ADA diagnostic

The separate [ADA package](ADA_214.md) provides `agentic-systems-ada doctor`
and `agentic-systems-ada --help`. The report shows presence flags for AWS
configuration. It never prints credential values, resolves credentials, contacts
services or changes configuration. A key pair without a session token triggers
a hint because long-lived credentials may also be valid. Invalid commands exit
with 2.

## Migration from 2.1.6

The retired `agentic-systems new` command exits with 2. Start from
[your first Tool](ONBOARDING_FIRST_RUN.md), the skill's `assets/first_tool.py`,
or [repository examples](EXAMPLES_GUIDE.md). Existing generated
applications remain ordinary Python applications.
Studio and the separate ADA diagnostic command remain optional distributions.
