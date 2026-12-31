# Quality gates · Agentic Systems 2.4.0

Run the SDK suite against its own wheel. Use `scripts/test_offline_214.py --companion-source` for source fixtures from Studio and ADA. Run the separate application wheels and the historical lesson suite in a second environment with SDK 2.2.0. Both environments must pass `python -m pip check`. Run notebooks with `--profile offline --no-write-source` to preserve their original outputs.

Publication uses exact-commit quality checks, mutation testing, a reviewed version-specific acceptance policy, sealed artifact hashes, TestPyPI promotion and post-publication verification. See [Publishing](RELEASE_PUBLISHING.md).

Local source checks, installed-wheel checks, simulated transport and live model runs establish different things. Preserve failed attempts and original artifact identities. Use [current validation](VALIDATION_240.md) for 2.4.0 status; earlier campaign reports remain historical.
