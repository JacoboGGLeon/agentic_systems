# ADR0004: explicit bounded local Streamable HTTP profile

Status: implementation approved in this thread; release gates pending.
Base: reviewed M6 source51c69843f7d456d57f744daaf6029e140fff8c48,
wheel76010d22b2752c84c380dea06aa02a331693d6aa97b016a791a0869abe3f8009.
The prior worktree/artifacts/manifests remain unchanged and recoverable.

Use the same native constructors and one import. Add only an optional keyword:
`toolkit.mcp_client(url=..., transport="streamable-http", timeout_s=5)`.
Default `transport="json"` retains the strict existing stateless JSON profile.
There is no content-driven fallback, public endpoint, auth, sampling, script execution,
or framework/model dependency. URL confinement remains exact127.0.0.1:PORT/mcp.

The official MCP1.30.0 ClientSession still handles RPC/contracts. An internal bounded
HTTP adapter owns one session: accepts its ID only on initialize, injects it only into
requests to the same exact endpoint, rejects rotation/spoof/redirect/cookies/encoding,
never exposes the ID in state/receipts/repr. It consumes JSON or POST SSE on that
explicit transport and delivers the original terminal JSON-RPC message to the SDK.
It does not open an optional GET stream, resume Last-Event-ID, reconnect, retry a Tool,
or replay a failed request. Server requests including sampling are rejected. Bounded
log/progress notifications are discarded without logging their data or injecting instructions.
The base physical guard still enforces RPC allowlists, caller Tool grants, IDs and schemas.

Limits: existing1MiB request/response and4096request ledger; SSE64KiB per event,
128events per response, strict UTF8/LF-or-CRLF framing, bounded owner deadline,
one finite printable ASCII sessionID<=128bytes. CR-only framing, reconnect hints,
compression and out-of-band server features remain unsupported. Close attempts exactly
one owned DELETE with<=1s timeout; never promises remote rollback. Failure is explicit
in inspection; local streams/thread/HTTP resources close regardless. No business retry.

Mixed Tool discovery is metadata only in the selected streamable profile. Missing output
schemas do not invalidate unrelated descriptors, but cannot be bound/executed. Only
structuredContent is eligible in this phase, with explicit caller input/output models
and exact advertised contract match. Draft7 (Everything/Zod) and2020-12 validation use
their actual jsonschema validators and confined local references; no heuristic text parsing,
schema invention, automatic callable resolution or conversion between dialects.
The existing JSON profile keeps its stricter dialect/inventory behavior.

Validate stock Everything2025.11.25 + TS SDK1.25.1 locked dependencies, protocol2025-11-25,
unchanged handlers/launcher, loopback-bound test guard and secret-free process environment.
Positive Native Skill/Graph/Agent/System/RunResult must correlate actual Tool response IDs
and lineage. Negative wire tests cover session identity, no replay/redirect, SSE body/event/
time limits, malformed/duplicate/foreign IDs, forbidden server requests and mixed metadata
without permission grants. load_skill legacy module ownership and named/positional Tool
identity must pass from the exact newly built wheel. SDK grammar2.2 and Agent Skills2.3
remain untouched. Final build/install/pipcheck/regression/mutation are new gates; old
coverage, old mutation receipts and remote unexecuted CI cannot certify changed code.

Sources: MCP2025-11-25 basic/transports and server/tools; fixed Everything source/lock
and real limitations recorded in the previous worktree's EVERYTHING-INTEROP-REPORT.md.
