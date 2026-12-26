# Portable Skill packages · 2.3.0rc1

Keep one public import. A package is declarative content, while a runtime Skill
groups application-authorized Tools and instructions. Both construction paths
produce the same runtime object consumed by existing Agent, Graph and System.

```python
import agentic_systems as toolkit

@toolkit.tool
def quote(count: int) -> dict:
    """Quote synthetic Tokyo units."""
    return {"total": count * 3}

package = toolkit.SkillPackage("./review/agentic-systems")
metadata = package.metadata
instructions = package.read_instructions()
pricing = package.bind(tools=(quote,))
actor = toolkit.Agent(
    "tokyo", skills=(pricing,),
    runtime=toolkit.runtime(provider="python-runtime"),
)
result = actor.run({"count": 2})
assert result.ok and result.data == {"total": 6}
```

The directory above is a reviewed package containing SKILL.md, not an importable
Python module. `SkillPackage.discover(parent)` returns metadata handles for
immediate candidates. Inspect each candidate; discovery does not activate bodies
or execute assets. `read_reference("references/conceptual-model.md")` reads only
that explicit file and does not append it to a prompt. Python runtime executes
the Tool deterministically; it does not interpret or reason about this prose.

`package.export("new-package.zip")` writes a new standard skill-name/ ZIP plus
an integrity manifest. Reopen it with `toolkit.SkillPackage("new-package.zip")`
and call `verify()` explicitly. Directory input need not contain a manifest;
verify is available for packages that contain one. Neither a hash match nor
the experimental allowed-tools field grants trust, permissions, or activation.
Review instructions and authorize Tools in the caller. Bind never auto-resolves
tools from package text. `toolkit.skill(package=...)` is not implemented;
the returned runtime Skill's `.tools` is a tuple, not a name-indexed mapping.

Safe YAML, confined portable paths and Windows reparse checks apply. The profile
allows 1 MiB per file, 16 MiB aggregate, 32 MiB ZIP, 1000 entries and 16 KiB YAML
frontmatter. Links, traversal, duplicate/colliding names and unsafe ZIP members
fail explicitly. Export preserves file bytes and paths, not empty directories;
it refuses implicit overwrite. Own directory contents during reads: this is not
a sandbox against a concurrent malicious writer. No package script, skill.py or
__init__.py is executed by discover/read/bind/export/verify. The older Python
`load_skill()` retains its original execution semantics and is a separate API.

The included authoring PNG is 1023×1023 RGBA, 377932 bytes, resized by one pixel
per side from the original with authorized Lanczos resampling. The separate
Wallet companion keeps its 1254×1254 PNG, 435542 bytes. Those authoring packages
do not imply compatibility with the Wallet Python SDK: Wallet 1.5.0 pins Systems
<=2.2.0. Keep that Python dependency pair separate.

Provider, framework and authentication are independent configuration dimensions.
Package binding uses the same instructions/Tools across supported actor paths.
The prior 18-profile live sample and mocked contracts are bounded evidence,
not certification of arbitrary endpoints, models, SDK versions or applications.
No new provider calls are needed to validate a copied package or its manifest.
