# Publishing Agentic Systems 2.3.0rc1

## Review before integration

Review the [release notes](RELEASE_NOTES_230.md) and [validation scope](VALIDATION_230.md). Compare the proposed wheel with the published 2.2.0 distribution and review each executable and bundled-resource change. Keep the [2.2.0 policy](../release/policy-2.2.0.json), older policies and their evidence immutable. Preserve Tokyo's lesson code and recorded outputs; Wallet is a separate authoring companion and its Python dependency restriction remains in force.

Use a separate `release/policy-2.3.0rc1.json` for this feature candidate. Its reference identity must identify the reviewed source; re-review if the payload changes. Record the policy SHA-256 and exact source/artifact identities before sealing. A policy records the intended scope, not an execution result. Do not reuse the prior release's mutation catalog, equivalents, or PASS as certification of new bytes. A successful branch check alone grants no publishing authority.

## Seal without publishing

1. After review and authorization, merge the release PR. Require successful quality and mutation runs for the **same commit on main**. Check Linux on Python 3.10–3.14, Windows on 3.10 and 3.14, and the separate release integrity job.
2. Dispatch `release-candidate.yml` on that commit with `quality_run_id` and `acceptance_policy_sha256`. The workflow verifies the policy and mutation evidence and seals the quality artifacts without rebuilding the SDK.
3. Review the candidate manifest, acceptance record, distributions, Studio, learning bundle and Skill assets. Check their versions and hashes. Keep historical live results attributed to their original artifacts.

## Promote only after separate approval

Dispatch `release.yml` for TestPyPI first and PyPI second. Use the same `candidate_run_id` and `manifest_sha256` with `confirm_publish=true` for both. Require the complete identical distributions on TestPyPI before production. Verify installed packages and GitHub assets against those same bytes. Never overwrite an existing version, move a tag or replace a published asset.
