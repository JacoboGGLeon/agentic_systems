# Validation scope · Agentic Systems 2.1.10

Release acceptance requires exact-main-commit CI, mutation and immutable artifact
sealing. The versioned GitHub release manifest records the delivered bytes and
commit. Required gates include 921 source and 921 installed-wheel tests on Python
3.10–3.14, 100% configured coverage, 35 offline notebooks per version, and the
reviewed mutation gate. No historic run or candidate inference is relabeled as
validation of final release bytes.

Candidate 2.1.10rc1 passed 607 selected core tests and four real retry routes with
Wallet 1.4.0rc3; fresh kernels recovered identical evidence from local files/S3.
This is targeted retry/authentication acceptance, not complete live grammar or
corporate ADA certification. The current release adds the full offline gates.
