# Validation scope for SDK 2.2.1

The Windows candidate checks compare the installed wheel with the source and RECORD, run the SDK suite from both locations and exercise the Tokyo example offline. The SDK coverage target excludes the engine, which has its own boundary checks.

Run `python scripts/check_learning_docs.py` to verify the reviewed teaching baseline against [its file hashes](../quality/learning-220.json), then run `python scripts/check_readme_examples.py` against the installed candidate. The first-run guide targets this SDK. The original notebooks run in the separate 2.2.0 environment. Source-level integration tests provide no evidence of joint package resolution.

The focused review of 222 variants covered Tools, Skills, Doctor, Context and Memory. Its 211 detections and 11 bounded equivalence decisions apply to that inventory.

The separate general inventory tracked 2,493 unique mutations across isolated runs. Tests detected 2,486 and seven matched previously reviewed equivalences. The [last nine checks](https://github.com/JacoboGGLeon/agentic_systems/actions/runs/52857620355) completed that inventory. The permanent regression cases under `tests/current/focal221` now run with the regular offline suite. The cumulative results cover the same SDK source and do not certify a new release commit.

Release still requires the platform matrix, the mutation workflow on the exact main commit and review of the delivery artifacts. No new live inference is claimed.

## Isolation and release evidence

For 2.2.1 the mutation workflow verifies [37 pinned receipts](../quality/isolated-221/index.json) without loading the SDK or generating or running variants. The receipts are data. The verifier never extracts files or imports code from them. It uses the Python standard library and local Git objects. The workflow checks out the triggering commit with read-only permissions and no persisted credentials.

The seven initial partitions include three interrupted reservations and two collection errors. None counts as a detection. The first of 30 focused receipts resolves exactly those five IDs. Later receipts may replace only unresolved or surviving results. One lineage assertion was strengthened from a prefix check to full message equality. The verifier binds both revisions and maps the 29 files to their permanent test paths. A failing test must match the association for the function and, in focused reviews, the observed dispatch. The seven surviving file and diff pairs must match the reviewed policy exactly.

Run `python -I -B scripts/test_isolated_221.py` in a clean checkout to exercise verification and rejection cases. The verifier rejects drift in the SDK, tests, skills, policy or inputs. The trust anchor is the reviewed release policy digest, including the verifier and receipt index hashes. This is cumulative evidence from earlier runs. The commit in the verification result identifies the checkout that revalidated those results.

On main, sealing requires successful quality and mutation workflows at the same commit. The sealer independently rechecks the evidence and bundles it with the verification result. A legacy summary alone is insufficient. Any change to the frozen inputs requires a separate evidence review before integration. Keep the gate closed if verification fails. A new campaign requires separate authorization and isolation review.
