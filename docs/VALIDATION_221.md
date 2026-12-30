# Validation scope for SDK 2.2.1

The Windows candidate checks compare the installed wheel with the source and RECORD, run the SDK suite from both locations and exercise the Tokyo example offline. The SDK coverage target excludes the engine, which has its own boundary checks.

Run `python scripts/check_learning_docs.py` to verify the reviewed teaching baseline against [its file hashes](../quality/learning-220.json), then run `python scripts/check_readme_examples.py` against the installed candidate. The first-run guide targets this SDK. The original notebooks run in the separate 2.2.0 environment. Source-level integration tests provide no evidence of joint package resolution.

The focused review of 222 variants covered Tools, Skills, Doctor, Context and Memory. Its 211 detections and 11 bounded equivalence decisions apply to that inventory. The general mutation gate, the platform matrix and review of the exact release artifacts remain separate requirements. No new live inference is claimed.
