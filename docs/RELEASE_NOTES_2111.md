# Agentic Systems 2.1.11

Prepared, unpublished. Eval now registers target/judge child results before acceptance
callbacks or verdict validation can raise. A successful model response followed by a
JSON parser failure remains available in the failed Eval evidence, together with the
original parser error. Existing child deduplication prevents duplicate IDs or usage.

The bundled authoring skill documents this behavior. No parser repair, model substitution
or new inference permission is introduced. Wallet 1.4.0's strict SDK pin requires the
separate Wallet 1.4.1 compatibility update. Historical ADA evidence and budgets remain
unchanged. New real ADA acceptance is pending the targeted T047 notebook.

Publication still requires exact-main-commit quality, mutation, immutable candidate
sealing and TestPyPI/PyPI promotion. This PR does not publish packages.
