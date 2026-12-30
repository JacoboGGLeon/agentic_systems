# Validation scope for SDK 2.2.1

The Windows candidate checks compare the installed wheel with the source and RECORD, run the SDK suite from both locations and exercise the Tokyo example offline. The SDK coverage target excludes the engine, which has its own boundary checks.

Run `python scripts/check_learning_docs.py` to verify the reviewed teaching baseline against [its file hashes](../quality/learning-220.json), then run `python scripts/check_readme_examples.py` against the installed candidate. The first-run guide targets this SDK. The original notebooks run in the separate 2.2.0 environment. Source-level integration tests provide no evidence of joint package resolution.

The focused review of 222 variants covered Tools, Skills, Doctor, Context and Memory. Its 211 detections and 11 bounded equivalence decisions apply to that inventory.

The separate general inventory tracked 2,493 unique mutations across isolated runs. Tests detected 2,486 and seven matched previously reviewed equivalences. The [last nine checks](https://github.com/JacoboGGLeon/agentic_systems/actions/runs/52857620355) completed that inventory. The permanent regression cases under `tests/current/focal221` now run with the regular offline suite. The cumulative results cover the same SDK source and do not certify a new release commit.

Release still requires the platform matrix, the mutation workflow on the exact main commit and review of the delivery artifacts. No new live inference is claimed.
