# CLI · Agentic Systems 2.1.11

The SDK installs `agentic-systems`. Run it in the environment containing the SDK.

| Command | Result | Boundary |
| --- | --- | --- |
| `version` | Version of the loaded SDK | Works before runtime dependencies are available |
| `api` | JSON with `version` and the 21 names in `public_api` | Lists declared exports without loading each implementation |
| `doctor` | JSON with interpreter, SDK path, dependency versions and imports | No credentials, service calls or inference |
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
package path when comparing two installations with the same version.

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
even when it finds conflicts. It checks direct dependencies and imports only.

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
