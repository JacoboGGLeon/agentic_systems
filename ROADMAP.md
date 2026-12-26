# Roadmap · Agentic Systems 2.3.0rc1

## Available today

Public 2.2.0 is the comparison baseline. Agents use a graph or runtime, Systems compose units, and Eval accepts Tools, Agents, Systems and Environments. [Install](INSTALL.md) and [trace a first result](docs/ONBOARDING_FIRST_RUN.md).

## Local candidate 2.3.0rc1

Use [Eval with a Tool](docs/EVALUATION.md) to check one operation directly. Use an explicit Agent to evaluate a Skill in action. Completed checks remain visible if a later callback raises.

SkillPackage adds explicit discovery, instruction/reference reads, binding to caller-authorized Tools and bounded ZIP/integrity operations. It returns the existing runtime Skill through the same toolkit import. See [release notes](docs/RELEASE_NOTES_230.md), [validation scope](docs/VALIDATION_230.md), [CLI behavior](docs/CLI.md) and [notebook index](docs/NOTEBOOKS.md). Publication remains separate from this local candidate and its CI review.

## Planned work

- Verify Wallet installation compatibility only when a separate Wallet release permits Systems 2.3; Wallet 1.5.0 stays in its compatible environment.
- Extend provider/framework evidence beyond the specific profiles tested, without extrapolating to arbitrary models or endpoints.

## Evidence boundaries

[Validation records](docs/VALIDATION_2111.md) apply to the artifacts and routes they identify. The [2.1.8 viewer](examples/time_series_discovery_219/Recorded_Outputs.ipynb) preserves earlier runs. Memory and continuations remain process-local. Durable recovery, EMR and distributed Spark require separate verification.
