# Declarative Agent Skills — local 2.3.0rc1 candidate

```python
import agentic_systems as toolkit

package = toolkit.SkillPackage("./tokyo-quote")  # validated metadata only
print(package.metadata)
instructions = package.read_instructions()      # explicit body read
reference = package.read_reference("references/prices.md")
pricing = package.bind(tools=(quote,))            # existing caller-authorized Tool
package.export("./new-tokyo.zip")               # refuses existing destination
assert toolkit.SkillPackage("./new-tokyo.zip").verify()
```

`quote` is a Tool declared by the caller with `@toolkit.tool`. Binding returns
the same runtime Skill as `toolkit.skill(...)`; use it in the existing Agent
declaration, with the existing runtime and framework. Discovery never registers
anything with an actor. `SkillPackage.discover(root)` lists immediate child
packages, not recursively nested catalogs. It fails on invalid candidates.
References are not automatically appended to prompts, even after explicit reads.
The caller decides how to use returned reference text. No automatic activation,
tool lookup, dependency installation, code imports, or resource execution occurs.

`allowed-tools` is preserved as experimental metadata. It neither grants nor
restricts the Tools a caller explicitly authorizes. Passing an arbitrary callable
fails under the same existing Tool type contract; there is no name resolver.
The Python runtime remains deterministic and does not interpret prose. Model
runtimes use unchanged 2.2 instruction composition. See the independent runnable
example at `examples/skill_packages_tokyo/application.py` and the evidence matrix.

The portable profile and numeric limits are defined in
`decisions/0003-skill-package.md`. ZIPs require a single matching named directory;
this API never extracts ZIPs. Names use portable ASCII lowercase/digits/hyphens.
This is a deliberately narrower profile than the reference validator's Unicode
name support. Files with non-portable Windows names/paths, links/reparse points,
special files, oversized content and ambiguous ZIP inventories fail explicitly.
Empty directories are omitted from export. File bytes and references are retained.

`agentic-manifest.json` is a toolkit extension inside the standard package folder,
not an Agent Skills specification requirement. Verification checks its exact
inventory, sizes and SHA256 hashes, excluding the manifest itself. An attacker
can rewrite both content and manifest: verification establishes no author trust,
signature, instruction safety, execution sandbox or permission. Before binding
an attested package, callers should explicitly verify it and control its source
directory against concurrent modification. A handle is not an immutable snapshot.

The Python `load_skill()` entry point retains its 2.2 behavior, which can execute
Python modules. It is distinct from this declarative API. No MCP/A2A support is
introduced. The approved README and released artifacts are unchanged.

The consolidated local wheel includes the canonical Systems 2.3 authoring guide
and the 1023×1023 PNG (377932 bytes). All 15 prior resources remain, plus the
package reference. The Wallet authoring fixture at
`examples/skill_packages_interop/agentic-wallet` is a separate companion with its
1254×1254 PNG (435542 bytes), not a wheel dependency. Its original older guidance
is preserved. Wallet Python SDK 1.5.0 still requires Systems <=2.2.0.

For a fresh core installation, install the reviewed local RC wheel with its
normal dependencies, then run `scripts/check_skill_package_consolidated.py` to
verify both companions and produce separate standard ZIPs. The historical
`scripts/build_skill_package_preview.py` creates the earlier dev0 preview and
must not be used for this RC; use `scripts/build_candidate.py NEW_DIRECTORY`.
See [changes from 2.2](RELEASE_NOTES_230.md) and the current section of
[validation](VALIDATION_SKILL_PACKAGES_230.md). This local RC is not a sealed
publication artifact.
