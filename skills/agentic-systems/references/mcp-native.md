# Native MCP · 2.4.0.dev0

Use one import, `import agentic_systems as toolkit`. The optional `[mcp]` extra
pins official SDK 1.30.0 and protocol 2025-11-25. Initial transport is JSON,
stateless, literal loopback `http://127.0.0.1:PORT/mcp`; no remote host, SSE,
credentials, redirects, automatic retries, scripts or model requirement.

Expose only selected native Tools with explicit Pydantic input/output models.
Server construction is inert; `server.run()` starts explicitly. In a separate
process, use the client context manager, call `discover()`, then explicitly
`client.tool('quote', input_schema=..., output_schema=...)`. Bind that operation
alongside local Tools in an ordinary Skill and Graph. Existing run/arun,
RunResult and lineage remain the execution/evidence contracts.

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
