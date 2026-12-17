# Validation scope Â· Agentic Systems 2.1.11

Preparation uses offline actor fixtures, regression tests, local Wallet persistence
and fresh-process recovery. Previous 2.1.10 ADA results remain historical evidence;
they do not certify these new bytes. No real inference is performed for release preparation.

Run scripts/test_offline_214.py --source for the source suite. Exact-commit installed
wheel quality, configured 100% coverage, offline notebooks and mutation gates remain
required by the existing release workflow. This release is prepared, not published.

Local preparation: 927 SDK tests passed, 2 Windows symlink tests skipped, 100% configured coverage; 77 learning pages and 35 notebook views checked. Companion Wallet 1.4.1 passed 105 unit tests against the SDK candidate. The targeted notebook passed both judge cases and fresh-process recovery with simulated HTTP only. Exact-main CI and real ADA acceptance remain pending.

[Targeted ADA notebook](../release/notebooks/ADA_T047_2111.ipynb) requires the two hash-matched candidate wheels supplied with preparation; it does not fetch a moving branch or reset the parent budget.
