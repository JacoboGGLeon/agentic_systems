# Quality gates · Agentic Systems 2.3.0rc1

Publication uses exact-commit quality checks, mutation testing, a reviewed version-specific acceptance policy, sealed artifact hashes, TestPyPI promotion and post-publication verification. See [Publishing](RELEASE_PUBLISHING.md).

Local source checks, installed-wheel checks, simulated transport and live model runs establish different things. Preserve failed attempts and original artifact identities. Use [current validation](VALIDATION_230.md) for RC1 status; [2.2.0 validation](VALIDATION_220.md) and earlier campaigns remain historical.

The RC1 closure checks documentation/rendering, source and installed suites,
core-only installation and explicit mutation of the three existing gate modules
plus the new SkillPackage module. Tool versions and mutation scope belong to
the new policy; an old mutation count or equivalent is not carried forward.
CI evidence must identify the exact candidate commit and artifact hashes.
Neither local success nor a branch CI run authorizes publication or merging.
