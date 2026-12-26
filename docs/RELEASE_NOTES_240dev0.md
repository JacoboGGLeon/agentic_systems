# Native MCP candidate · 2.4.0.dev0

Adds optional local MCP server/client factories, explicit JSON resource sharing
and tuple-compatible Tool lookup by name in Native Skills. Existing native
constructors and execution contracts remain compatible with 2.2. Agent Skills
2.3 stays frozen and is not incorporated.

This is an unpublished development candidate. The protocol profile is MCP
2025-11-25 with SDK1.30.0, stateless JSON by default and an explicitly selected
bounded session/POST-SSE profile over literal loopback. No claim of external
network endpoints, credentials, OAuth, replay/resumption or complete MCP coverage.
See [the guide](MCP_240.md) and [learning profiles](LEARNING_PROFILES_240.md).
