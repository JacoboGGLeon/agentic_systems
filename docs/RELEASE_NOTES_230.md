# Agentic Systems 2.3.0rc1 release notes

This is an unpublished package release candidate, reviewed through a draft PR. It adds portable declarative
Skill packages while retaining the existing construction and execution grammar.

| Area | 2.2.0 | 2.3.0rc1 |
|---|---|---|
| Public entry point | `import agentic_systems as toolkit` | Same import |
| Runtime Skill | `toolkit.skill(...)` and Python loader | Same signatures and behavior |
| Standard SKILL.md content | No SkillPackage public API | `toolkit.SkillPackage(path)` for directory/ZIP |
| Activation | Application-defined runtime Skill | Explicit `package.bind(tools=...)` returns the same runtime Skill |
| Reads | Application responsibility | Metadata-only discovery; explicit instructions/reference reads |
| Tool authority | Application supplies Tools | Same; allowed-tools metadata grants no permission |
| Portability/integrity | Authoring CLI copies/exports its bundle | Additional bounded ZIP export, manifest and explicit verify |
| Safety profile | Existing APIs retain their behavior | Safe YAML, confined portable paths, links/ZIP/size/collision rejection; no package code execution |
| Authoring bundle | Systems 2.2 guide, PNG over 1 MiB | Systems 2.3 guide, all original resources retained, package reference and PNG under 1 MiB |
| Optional providers/frameworks | Existing adapters | Unchanged adapter code; more offline and bounded live evidence |
| Core dependencies | Existing core requirements | Adds PyYAML >=6.0.2,<7; no LLM SDK required |
| Wallet 1.5.0 | Resolver permits 2.2.0 | Resolver rejects 2.3; companion authoring ZIP remains separate |

No `toolkit.skill(package=...)`, name-indexed Tool collection, MCP/A2A integration,
new runtime abstraction or provider adapter behavior is introduced. Graph/Python
execution remains deterministic without LLMs. Bind does not automatically read
references. Integrity is not trust, permission or a signature.

The provider campaign's latest results cover 18 concrete profiles across six
routes and three frameworks. They retain 47 historical requests and failures;
no new inference is authorized by this candidate's build or validation. A new
wheel hash identifies new packaging bytes; prior live results are historical
evidence for unchanged runtime modules, not a rerun on these new bytes.

Tokyo lesson code and captured outputs remain intact. The active documentation
and installation pins migrate to RC1 under the gate-closure authorization;
published 2.2 release artifacts remain intact.
Full release publication requires its own coherent documentation, versioned
acceptance policy, exact-artifact CI certification and approval. See
[package usage](SKILL_PACKAGES_230.md) and [validation](VALIDATION_SKILL_PACKAGES_230.md).
