# Agentic Systems 2.1.11

Eval now registers target/judge child results before acceptance
callbacks or verdict validation can raise. A successful model response followed by a
JSON parser failure remains available in the failed Eval evidence, together with the
original parser error. Existing child deduplication prevents duplicate IDs or usage.

The bundled authoring skill documents this behavior. No parser repair, model substitution
or new inference permission is introduced. Wallet 1.4.0's strict SDK pin requires the
separate Wallet 1.4.1 compatibility update. Historical ADA evidence and budgets remain
unchanged.

Candidate validation in ADA recovered historical S3 evidence and persistent budgets,
then verified the two new executions from another kernel. The negative judge returned
a valid rejecting verdict. The positive judge returned JSON inside Markdown fences,
so strict parsing still failed. Its exact response is now retained and readable;
that case is not a semantic acceptance pass. Read-only inspection made no model
calls or S3 writes and left all budget counters unchanged. The diagnostic notebook's
assertion masked the original JSONDecodeError; offline regression tests separately
verify preservation of that parser error.

Publication requires exact-main-commit quality, mutation, immutable candidate
sealing and TestPyPI/PyPI promotion. The versioned release assets identify the
published artifacts; candidate ADA evidence is not relabeled as a published-wheel run.
