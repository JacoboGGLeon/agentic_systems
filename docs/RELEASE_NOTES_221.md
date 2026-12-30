# Agentic Systems 2.2.1 candidate

Memory now snapshots nested context values when it records a run. Later changes to the result or to a copy returned by Memory leave the stored history intact. A failed conversion leaves the revision and history unchanged. The native Tool, Skill and Agent interfaces are unchanged.

Use the [SDK installation guide](../INSTALL.md#run-this-checkout) and [first run](ONBOARDING_FIRST_RUN.md) in a fresh environment. Studio and ADA 2.2.0 require SDK 2.2.0. Wallet 1.5.0 has the same upper bound. Use a separate environment for those applications and the original Tokyo lessons.

See [validation scope](VALIDATION_221.md) for the checks required before release.
