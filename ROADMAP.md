# Roadmap · Agentic Systems 2.2.1

## Available today

[2.2.0 on PyPI](https://pypi.org/project/agentic-systems/2.2.0/) supports Agents backed by a graph or runtime. Systems compose units. Eval accepts Agent, System and Environment. [Install](INSTALL.md) and [trace a first result](docs/ONBOARDING_FIRST_RUN.md).

## In preparation for 2.2.1

Preserve nested Memory snapshots when a caller edits a result. Version the SDK independently of Studio, ADA and the lessons.

## Available in 2.2.0

Use [Eval with a Tool](docs/EVALUATION.md) to check one operation directly. Use an explicit Agent to evaluate a Skill in action. Completed checks remain visible if a later callback raises.

The diagnostic command checks dependency versions and imports. The offline validator isolates notebook outputs. See the [release notes](docs/RELEASE_NOTES_220.md) and [validation scope](docs/VALIDATION_220.md). [CLI behavior](docs/CLI.md) · [Notebook index](docs/NOTEBOOKS.md).

## Planned work

- Verify Wallet compatibility once the companion package permits 2.2.1.
- Extend checks for actor contracts, policies and completion limits across provider and framework combinations.

## Evidence boundaries

[Validation records](docs/VALIDATION_2111.md) apply to the artifacts and routes they identify. The [2.1.8 viewer](examples/time_series_discovery_219/Recorded_Outputs.ipynb) preserves earlier runs. Memory and continuations remain process-local. Durable recovery, EMR and distributed Spark require separate verification.
