# Native MCP forecast review

A weather lab asks which forecasting method won and how far its forecast was from the observation. Two local MCP servers publish twelve synthetic Tools. The [manifest](manifest.json) maps each public name to its functional role. All data and contracts are fictional. This exercise establishes no external service compatibility.

The library returns a selection rule with its source. The warehouse describes the readings table and accepts one fixed SQL string. The string is never executed. On each poll an in-memory job advances one tick. Two polls establish the terminal state. A cancellation request needs a separate confirmation. The graph binds only the operations it needs and reads rows only after success.

| Candidate | sMAPE | RMSE | Observed | Predicted |
| --- | ---: | ---: | ---: | ---: |
| fir | 7 | 3 | 105 | 100 |
| pine | 7 | 2 | 105 | 100 |
| oak | 9 | 1 | missing | 99 |

Minimize sMAPE first, then RMSE. Pine wins the tie on the first metric. The signed difference is 105 − 100 = +5, or +5% of the prediction. An exact tie retains both names. A zero prediction leaves the percentage undefined.

## Run locally

Use a clean environment with the candidate wheel, its `mcp` extra and the pinned test dependencies. Run from the repository root. Neither command requires model access.

```sh
python -B -m semantic_challenges.mcp_native.reference
python -B scripts/test_mcp_240.py -k test_reference
```

The first command prints a synthetic answer and receipt summary. The guarded test command checks both client profiles, explicit permissions, all twelve operations, negative responses and owned shutdown. Add `--source` to the test command to exercise the source tree separately. For release evidence keep the exact wheel digest, environment lock, JUnit result and guard exit together. A successful demonstration alone cannot certify a release.

The fixture holds two sockets from bind through teardown. It uses the same private ASGI test seam as the transport tests to run the toolkit servers on ephemeral ports. Both peers respond with stateless JSON, including when the explicitly selected client accepts Streamable HTTP. Stateful SSE requires a separate peer control. Neither credentials nor service URLs enter the fixture.

## Evidence and errors

The graph uses one native Skill with explicit Pydantic contracts and records each Tool invocation once. Match requests by peer and request ID. Each client owns a separate ID namespace. The graph execution ID and the simulated job ID have independent meanings. Only the technical receipts are inspected for protocol redaction. Business outputs contain synthetic data.

The checks include incompatible schemas, hostile source text, missing evidence, failed and cancelled jobs, nulls, truncation, malformed structured data and text-only replies. The synthetic peer can also return an HTTP failure after accepting a job. A dispatched submission without a valid acknowledgement has an indeterminate effect. No automatic replay is permitted.
