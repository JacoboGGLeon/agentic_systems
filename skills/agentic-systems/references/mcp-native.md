# Native MCP · 2.4.0.dev0

Use one import, `import agentic_systems as toolkit`. The optional `[mcp]` extra
pins official SDK 1.30.0 and protocol 2025-11-25. Default `transport="json"`
is stateless JSON at literal loopback `http://127.0.0.1:PORT/mcp`. Explicit
`transport="streamable-http"` enables bounded POST-SSE and one owned session
at that same endpoint. There is no external host, credential handling, redirect,
reconnect, Tool replay, script execution or model requirement. Session close is
attempted once with a finite deadline; inspect session_controls for its result.

Expose only selected native Tools with explicit Pydantic input/output models.
Server construction is inert; `server.run()` starts explicitly. In a separate
process, use the client context manager, call `discover()`, then explicitly
`client.tool('quote', input_schema=..., output_schema=...)`. Bind that operation
alongside local Tools in an ordinary Skill and Graph. Existing run/arun,
RunResult and lineage remain the execution/evidence contracts.

The explicit streamable profile discovers mixed Tool metadata without granting
execution. Tools without outputSchema cannot be bound. Advertised structured
contracts must match caller-supplied Pydantic models; actual inputs/outputs are
validated in their declared Draft7 or2020-12 dialect. Never guess JSON from text,
invent a schema, inject server instructions or interpret metadata as permission.

Select a public JSON object explicitly with `resources={'mcp://tokyo/menu':
public_context.data}`. No Context is discovered or exported automatically.
`discover_resources()` reads metadata; `read_resource(uri)` reads only the
selected listed identifier. Construct a new Context explicitly if desired.
No URI templates, file/http URIs, percent encoding, credentials or automatic
prompt injection. Resource reads are bounded and recorded without contents.

Use positive and negative schema, allowlist, size, error, timeout/cancellation
and closed-client cases. A cancellation request does not prove remote effects
stopped. A simulated reasoner tests instruction composition, not real reasoning.
Provider inference needs separate authorization; local MCP calls alone need no
provider credentials or model budget.
