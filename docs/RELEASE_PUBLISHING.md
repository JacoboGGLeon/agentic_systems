# Publishing Agentic Systems 2.2.1

## Review before integration

Review the [release notes](RELEASE_NOTES_221.md) and [validation scope](VALIDATION_221.md). Compare the proposed wheel with the published 2.2.0 distribution and review each executable and bundled-resource change. Keep the [2.2.0 policy](../release/policy-2.2.0.json) and its evidence immutable.

Use a separate `release/policy-2.2.1.json` for the offline maintenance release. Its `reference_commit_sha` identifies the reviewed source before the policy commit. Revisit the review if the payload changes. Record the SHA-256 of the policy file from the exact main revision before sealing. A successful branch check alone grants no publishing authority.

## Seal without publishing

1. After review and authorization, merge the release PR. Require successful quality and mutation runs for the **same commit on main**. Check Linux on Python 3.10–3.14, Windows on 3.10 and 3.14, and the separate release integrity job.
2. Dispatch `release-candidate.yml` on that commit with `quality_run_id` and `acceptance_policy_sha256`. The workflow verifies the policy and mutation evidence and seals the quality artifacts without rebuilding the SDK.
3. Review the candidate manifest, acceptance record, SDK distributions and Skill assets. Studio, ADA and the teaching bundle retain their independent versions and stay outside the SDK release. Check their versions and hashes. Keep historical live results attributed to their original artifacts.

## Promote only after separate approval

Dispatch `release.yml` for TestPyPI first and PyPI second. Use the same `candidate_run_id` and `manifest_sha256` with `confirm_publish=true` for both. Require the complete identical distributions on TestPyPI before production. Verify installed packages and GitHub assets against those same bytes. Never overwrite an existing version, move a tag or replace a published asset.
