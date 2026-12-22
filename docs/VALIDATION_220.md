# Validation scope · Agentic Systems 2.2.0

This is the offline feature release track. A version string alone does not certify a build. Identify a run by its commit, artifact SHA-256 and environment. Consult the [publishing procedure](RELEASE_PUBLISHING.md) for the required candidate and index checks.

## Verification requirements

- Test source and the installed wheel on Linux with Python 3.10–3.14. On Windows, exercise the installed wheel with Python 3.10 and 3.14, including deadlines and Skill installation.
- Compare the [public surface](API_214_SURFACE.md), inspect failed runs as well as successful ones, and reconstruct evidence from saved records. Keep SDK coverage separate from engine coverage.
- Run the [example catalog](../examples/README.md) and all 35 [active notebooks](NOTEBOOKS.md) offline. Keep model calls and local services separate. Preserve the historical 2.1.8 manifests used by the recorded-output viewer.
- Require quality and mutation results for the same commit on main. The release manifest, acceptance record and raw mutation evidence identify the candidate. Branch checks alone cannot certify it.

## Limits of this scope

No new inference is authorized by this policy. The [2.1.11 validation](VALIDATION_2111.md), [dated ADA results](VALIDATION_ADA_2026-12-17.md), previous GPU campaigns and their failures belong to their original artifacts. They cannot certify 2.2.0. No live provider, cloud persistence, cross-kernel Wallet recovery or distributed Spark acceptance is claimed here.

Wallet 1.4.1 constrains Systems to 2.1.10–2.1.11. The [Wallet 1.5.0 candidate](../INSTALL.md#optional-wallet-candidate) is validated separately. Its offline checks do not certify live inference or storage. Keep live results attached to their original wheel hashes and budgets. Never reset earlier counters to rerun a campaign.
