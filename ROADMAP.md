# Roadmap · Agentic Systems 2.1.11

## Available today

[2.1.11 on PyPI](https://pypi.org/project/agentic-systems/2.1.11/) supports Agents backed by a graph or runtime. Systems compose units. Eval accepts Agent, System and Environment. [Install](INSTALL.md) and [trace a first result](docs/ONBOARDING_FIRST_RUN.md).

## In this checkout

Use [Eval with a Tool](docs/EVALUATION.md) to check one operation directly. Use an explicit Agent to evaluate a Skill in action. Completed checks remain visible if a later callback raises.

The diagnostic command checks dependency versions and imports. The offline validator isolates notebook outputs. These changes share the SDK version until a new distribution is released. [CLI behavior](docs/CLI.md) · [Notebook index](docs/NOTEBOOKS.md).

## Planned work

- Simplify internal duplication while preserving public signatures and evidence.
- Extend checks for actor contracts, policies and completion limits across provider and framework combinations.

## Evidence boundaries

[Validation records](docs/VALIDATION_2111.md) apply to the artifacts and routes they identify. The [2.1.8 viewer](examples/time_series_discovery_219/Recorded_Outputs.ipynb) preserves earlier runs. Memory and continuations remain process-local. Durable recovery, EMR and distributed Spark require separate verification.
