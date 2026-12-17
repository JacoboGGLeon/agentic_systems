# Validation scope Â· Agentic Systems 2.1.11

Preparation uses offline actor fixtures, regression tests, local Wallet persistence
and fresh-process recovery. Previous 2.1.10 ADA results remain historical evidence;
they do not certify these new bytes. No real inference is performed for release preparation.

Run scripts/test_offline_214.py --source for the source suite. Exact-commit installed
wheel quality, configured 100% coverage, offline notebooks and mutation gates remain
required by the existing release workflow. Published artifacts and their commit
identity are listed in the versioned GitHub release manifest.

Local preparation: 927 SDK tests passed, 2 Windows symlink tests skipped, 100% configured coverage; 77 learning pages and 35 notebook views checked. Companion Wallet 1.4.1 passed 110 unit tests against the SDK candidate. The targeted notebook passed both judge cases and fresh-process recovery with simulated HTTP only.

Candidate validation in ADA subsequently recovered historical S3 evidence and
persistent budgets. Both new executions were retrieved from another kernel.
The negative judge produced a valid rejecting verdict. The positive judge returned
148 characters of Markdown-wrapped JSON (end_turn, 49 output tokens), which failed
strict parsing at position zero. Read-only inspection found 17 matching copies
of the saved response, with the expected hash. That establishes response retention,
not a successful positive verdict. The diagnostic notebook masked JSONDecodeError
with an assertion; offline SDK regression tests verify the original parser error
separately. Inspection made zero model calls or S3 writes, left historical
checkpoints unchanged, and preserved the request counters at 20, 2 and 2.

These are candidate validation results. They do not replace exact-main quality,
mutation, sealing or index smoke tests, and are not relabeled as runs of the
subsequently published wheel. No further inference is needed for publication.

[Targeted ADA notebook](../release/notebooks/ADA_T047_2111.ipynb) requires the two hash-matched candidate wheels supplied with preparation; it does not fetch a moving branch or reset the parent budget.

## Post-release addendum · 2026-12-17

The preparation and candidate results above are retained as historical evidence.
The later **published-wheel** enterprise ADA run passed the focused live checks
and readback after a kernel restart. See the [dated validation record](VALIDATION_ADA_2026-12-17.md)
for exact scope, hashes, budget accounting, retained failures and remaining work.
The candidate formatting failure remains failed; it was not replaced by the newer run.
