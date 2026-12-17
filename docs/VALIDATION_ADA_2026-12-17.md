# ADA validation · published Systems 2.1.11 and Wallet 1.4.1 · 2026-12-17

The focused validation is complete for the **published wheel bytes**. A notebook
executed by the user in enterprise ADA exercised Bedrock IAM, real S3 capture,
persistent request budgets and readback from another kernel. The returned execution
report was reviewed locally; that review made no new AWS or inference calls.

## What passed in ADA

- Exact public wheels: Systems `5f5b8e349ddb94b4c3b6fa3a40981d0e7a6d4af5efa9cd380bebcf58c6d8bdb7`
  and Wallet `df6069b9ee597f01c15024269bf32def8d2287f027f8b18a9cbc61b35e7330b8`.
  The notebook verified all 117 SDK and 16 Wallet package files on Python 3.12.9.
- Public deterministic core: Tool, Skill, runtime/graph Agent, Graph, System,
  Environment, Context, Memory and Eval; compiled/async runs, retries and negative controls.
- Four simulated malformed-judge variants retained their completed response and
  original `JSONDecodeError`. These fixtures made no model calls.
- Live `bedrock-runtime` with `qwen.qwen3-32b-v1:0` in `us-east-1`: four HTTP attempts,
  all observed as **SigV4**. The required Tool used the verified operands and output.
  The positive judge returned valid strict JSON and accepted; the negative judge
  returned valid strict JSON and correctly rejected. Both model replies were retained.
- Another kernel/process verified **22 new roots and 26 historical failed/incomplete
  anchors**, with the historical history rows and budget counters unchanged.
  Readback used zero inference and zero S3 writes (11 lists and 698 object reads).
- The original parent budget advanced **20 → 24 of 40**, leaving **16**. The release
  sublimit consumed **4/4**. Other pre-existing counters, including both earlier 2/2
  diagnostic caps, were unchanged. No counter or campaign was reset.

The 26 historical anchors include one pre-existing record without an execution
payload: 25 had payloads at baseline. Its unchanged empty evidence is preserved;
no missing historical response or local-only assertion was fabricated.

## Failures that remain in the history

Systems 2.1.10 could omit a completed target or judge from an Eval's execution
tree when a later callback or verdict parser failed. Wallet persisted the tree
it received. Systems 2.1.11 records completed children before those failure
points; the new malformed-response fixtures verify that preservation without
turning a failed evaluation into a pass. The earlier incomplete records remain
historical evidence and are not retroactively repaired.

1. Before publication, a candidate positive judge returned Markdown-wrapped JSON.
   Strict parsing failed and the response was preserved. That execution remains failed;
   the later published-wheel acceptance run does not replace or relabel it.
2. An earlier diagnostic notebook masked `JSONDecodeError` with `AssertionError`.
   SDK error preservation was checked separately. The corrected parser path lets the
   original error propagate and never strips fences or invents a verdict.
3. The first local/personal release harness allowed too few turns, compared a partial
   expected state as if it were a subset, and read Bedrock's declared ToolEnvelope as
   flat business data. Those six real attempts remain recorded. The corrected harness
   allows two Tool turns, compares the full expected snapshot and validates/reads
   the envelope's `data` field. Those were harness corrections, not runtime patches.
4. The first published ADA readback ran in the writer kernel through **Run All** and
   failed at `2026-12-17T07:46:27.974241+00:00`. After restarting and running only B0/B1,
   readback passed at `2026-12-17T08:05:17.376513+00:00` without more inference.
5. The original summary treated any historical FAIL as the current verdict, so its
   two overall flags stayed false after the successful readback. The reviewed closeout
   computes the **latest outcome per check**, retains every earlier row, and still
   requires the live cases to pass. The original returned JSON is unchanged.
6. Local Bedrock API-key tests received three expired-token rejections. After the user
   refreshed the key, one remaining authorized attempt passed Bearer authentication,
   a real response, capture and fresh-kernel readback. The old failures are retained.

## Provider coverage and remaining work

| Route | Verified scope |
|---|---|
| Ollama local · downloaded Qwen3 4B | Focused Tool/judge, capture, budget and fresh-kernel matrix passed |
| OpenAI API key local · gpt-4.1-mini | Same focused matrix passed |
| Bedrock IAM · personal Space · us-east-2 | Same focused matrix passed with real S3 |
| Bedrock IAM · enterprise ADA · us-east-1 | Published-wheel matrix, S3 history and parent/subbudget readback passed |
| Bedrock API key local · refreshed credential | Authentication, response, capture and readback passed; full Tool/judge matrix was not repeated |

This is not a repeat of the complete historical public API/provider/framework matrix.
Broader framework combinations, models and the full matrix with the refreshed
Bedrock API key remain outside this closeout. Live browser authentication/proxy access
for the monitor in enterprise ADA is also not certified; earlier real Chromium tests
used a loopback proxy and simulated AWS. The monitor and original logos are retained.

Same-version candidates must be replaced by the exact published wheel files with
`--force-reinstall --no-deps` after dependency resolution, followed by a kernel restart.
For readback, restart again and execute only the read-only phase. A package-identity
PASS by itself does not prove a new kernel: verify both nonce and PID.

The machine-readable summary contains hashes, counts and provenance. It omits the
S3 URI, STS identifiers, unrelated budget names, credentials and raw model replies.
Published wheels, their bundled skill snapshots and original release manifests remain
immutable. Updated authoring guidance is a separate documentation/skill revision;
future runtime releases can bundle that revision and its README on PyPI.

[Machine-readable validation summary](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/validation/ada-2026-12-17.summary.json).
