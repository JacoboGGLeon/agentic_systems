# S1 — Declarative Agent Skills, candidate 2.3.0rc1

Status: accepted implementation contract for local 2.3.0rc1 validation; no publication authorized.
Baseline: public 2.2.0 commit `84c8ad9211e12d13234f8476ac7b0ee2592927a4`.
Certified baseline wheel SHA256: `e5182f4338e949ab84b311dd628b3ed383d552a333158ec4303036edd91b1c10`.

## Decision and public contract

Keep one entry point: `import agentic_systems as toolkit`.
Add only `toolkit.SkillPackage`; preserve skill, load_skill, Agent, Graph and System.
`SkillPackage(path)` discovers one directory or ZIP; `SkillPackage.discover(root)`
discovers immediate child directories. Both return package handles exposing only
validated `metadata`; no actor registration or body/resource reads occur.
`package.read_instructions()` returns Markdown body explicitly.
`package.read_reference("references/prices.md")` reads one confined UTF-8 file.
`package.bind(tools=(quote,))` explicitly activates instructions and returns the
existing runtime Skill via toolkit.skill. Passing Tools is the caller's authority;
raw callables and duplicate Tool names fail under the existing factory contract.
No global registry, automatic resolution, catalog attachment or dependencies.
`allowed-tools` remains uninterpreted experimental metadata, never permission.
`package.export(new_zip)` produces a standard skill-name/ directory in a ZIP,
preserves file bytes, adds `agentic-manifest.json`; refuses existing destinations.
`package.verify()` requires this manifest and checks exact file inventory/hashes.
Integrity proves byte agreement with a supplied manifest, not author trust.

## Format and security profile

Format snapshot: https://agentskills.io/specification (read 2026-12-25), no
version identifier published. Reference guide:
https://resources.anthropic.com/hubfs/The-Complete-Guide-to-Building-Skill-for-Claude.pdf.
Use the standard fields; the guide's product-specific restrictions are not
universal format requirements. Strict safe YAML, string fields, duplicate/alias
rejection and bounded frontmatter. PyYAML is a small core parsing dependency,
loaded only when accessing packages, independent of providers/MCP/A2A.
Reject path traversal, absolute/drive/UNC paths, backslashes, Windows alternate
streams/reserved names, case/Unicode-normalization collisions, symlinks/reparse
points (including ancestors), special files, encrypted ZIPs and duplicate members.
No ZIP extraction. Bound member count, per-file, aggregate and archive size.
Metadata discovery inspects inventory and frontmatter only; binding never reads
references. Scripts, skill.py and __init__.py remain inert bytes in every operation.
Callers must own stable directories: protection against a concurrently malicious
filesystem writer is not a sandbox guarantee. Export snapshots bounded bytes before
creating its output exclusively; no implicit overwrite or partial validation writes.

## Tickets and acceptance

| Ticket | Deliverable | Acceptance |
| --- | --- | --- |
| S1 | This ADR and minimal toolkit contract | Additive API; original checkout preserved |
| S2 | Metadata discovery | A/B metadata only, malformed YAML and naming negatives |
| S3 | Explicit instructions/references | Confined paths; no eager resource reads |
| S4 | Explicit bind to existing Tools | Fake actor records A only and caller inventory; tripwires inert |
| S5 | Standard ZIP and manifest | Roundtrip, tamper detection, hostile ZIP negatives, pinned external validator |
| S6 | Independent Tokyo example and documentation | Offline regressions, clean core wheel, Wallet 1.5.0 constraints/results |

No changes to approved README, public releases, 2.2 runtime behavior, MCP or A2A.
No provider calls. Missing external validators/dependencies remain explicit gaps.
This candidate does not certify model behavior, malicious instruction safety or
the trustworthiness of executable resources. Execution is outside this API.

## S1 review precisions (JACA)

Limits: 1 MiB per file, 16 MiB aggregate uncompressed, 32 MiB ZIP on disk,
1000 inventory entries including directories, 16 KiB YAML frontmatter.
Portable paths: at most 1024 characters and 32 segments including the ZIP root.
Export validates generated manifest bytes, final prefixed names and ZIP byte
size against these same limits before creating a destination. Discovery reads
at most 1001 immediate directory entries before accepting or rejecting its limit.
Discovery ignores directories without SKILL.md and ordinary unrelated files;
invalid candidate packages or links fail the whole call, never disappear silently.
Validation errors use ValueError; filesystem/ZIP/UTF-8 failures retain their
explicit standard exceptions; destination collisions use FileExistsError.
The manifest is a UTF-8 JSON object with exactly `format` and `files`:
`format = agentic-systems-skill-package/1`; files maps each relative file path
to `{sha256: lowercase-hex, size: byte-count}`. The manifest itself is excluded.
All remaining files, including inert scripts, must match exactly; extra/missing
files fail. A preexisting manifest must verify before re-export, never silently
regenerated to bless changed bytes. Empty directories are not preserved.
Discovery does not freeze source bytes. Metadata changes require rediscovery;
explicit reads return current bounded contents. Existing manifests verify only
when requested or before export. Mutable unsigned directories are not attested.
Replacing source identity also fails verify/reference reads until rediscovery.

## Provider/framework independence

Packages contain no runtime/provider/framework setting. Binding calls the same
2.2 factory for every consumer. Existing shared actor instruction composition
remains authoritative. Test through Agent.run, plus deterministic Python/Graph.
Independently record native, OpenAI Agents and AWS Strands boundaries against
supported provider/configuration/authentication paths. A fake actor is evidence
of instruction/tool projection only, not an SDK or provider interoperability pass.
Use credential-free transport mocks for supported routes and preserve explicit
unsupported/unverified entries; never infer a Cartesian product. Real OpenAI,
Bedrock API key/IAM, Ollama local/cloud and vLLM smoke calls are NOT RUN without
separate authorization. No .env reads are required.
