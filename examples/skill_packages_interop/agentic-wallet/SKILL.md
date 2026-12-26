---
name: agentic-wallet
description: Configure and validate portable Agentic Wallet capture, history, S3 or local persistence and inference budgets for Agentic Systems using Bedrock IAM/API key, OpenAI or Ollama in ADA, SageMaker Studio or local environments.
metadata:
  short-description: Capture and inspect Agentic Systems executions
---

# Agentic Wallet

Use the public `agentic_wallet` module and one Wallet handle. Distribution name:
`agentic-wallet`. This skill targets the Wallet 1.4.0rc1 portable candidate with Agentic Systems 2.1.9,
Python 3.11+. Verify installed versions and signatures before executing examples;
check current PyPI metadata when asked for the latest version. Do not confuse
the original bundle folder version 1.4.2 with the Python package version.
The portable candidate is published as 1.4.0rc1. Pin this prerelease explicitly
with `agentic-wallet==1.4.0rc1`, or install its hash-verified supplied wheel.
Wallet 1.3.0 lacks path= and protect().

This is a Codex/ChatGPT instruction skill, separate from a runtime
`agentic_systems.skill`. It does not install the library or change credentials.

## Configure and capture

Install into the intended kernel or isolated environment:

```python
%pip install "/path/to/agentic_wallet-1.4.0rc1-py3-none-any.whl[monitor]"
```

Restart an existing kernel after upgrading. Omit optional extras when unnecessary.
Use the user's authorized S3 destination; do not invent a bucket or silently
reuse a production prefix. Pass `s3=` to the handle for task-local configuration;
use `configure(s3=..., timezone=...)` when persistent configuration is wanted.
For local files without AWS, use path= instead of s3=. These are mutually
exclusive. session= on activate/open/capture configures S3, not inference.

```python
import agentic_wallet

wallet = agentic_wallet.activate(s3=S3_URI)
try:
    result = system.run(input_data)
    assert result.ok
    history = wallet.history()
    usage = wallet.usage()
finally:
    wallet.deactivate()
```

`activate` enables process capture for Agent/System/Environment sync and async
runs. `capture(...)` bounds capture to a context manager. `open(...)` is read-only
and does not activate capture. Run the graph through its owning Agent, System or
Environment. Check result errors, invariants and persisted evidence; successful
computation alone does not establish successful recording.

S3 uses a consistent AWS storage principal and, in Studio, its metadata.
Historical ADA employees keep their prior paths. Personal Studio owners need
no employee pattern. Shared Spaces without an attributable person use an
explicitly labeled role/principal namespace; do not describe that as personal
isolation. Outside Studio, S3 uses a stable AWS principal. Local files use an
OS-user/machine namespace and filesystem permissions, without calling AWS.
Identity labels do not replace IAM/ACL authorization. Metadata that is present
but invalid fails rather than silently changing scope. Treat IdentityError or
ScopeChangedError as blockers; do not fabricate a person. Credentials and boto3
sessions stay outside business state, Context and exported evidence.

## Query evidence

Use `wallet.history()`, `wallet.execution(id)`, `wallet.usage()` and
`wallet.status()`. Inspect `execution.evidence()` for the actual work. History
and usage count roots without counting nested participants twice. Reports are
snapshots: export with `to_dict()`/`to_json()` or display with `show()`.
Use a separate process/kernel to verify persisted readback. A fresh read-only
handle should neither activate capture nor write new execution records.

`wallet.monitor()` requires the monitor extra. Start it only when requested or
needed for UI validation; verify its returned proxy URL in the intended Studio
environment, then stop test monitors. Simulated proxy tests do not certify live
Studio browser access. Consult [API notes](references/api-notes.md) for budgets
and error boundaries.

## Validate and deliver

Start with deterministic Agent/System/Environment graphs, sync/async capture,
nested lineage, unique roots, usage, serialization and negative controls.
Simulate AWS and model responses for offline tests and label them explicitly.
For real AWS, verify STS, Studio identity and the authorized S3 prefix before
writing. Preserve failures and distinguish installation, simulated integration,
live S3 and live inference in the report.

Real inference requires a specified model, region/endpoint and an authorized
request or money cap. Create a persistent budget from wallet.budget and wrap
model work in budget.protect(provider=..., endpoint=...). The guard supports
openai-runtime, ollama-runtime and bedrock-runtime (IAM or API key), across SDK
worker threads in the current process. Declare custom endpoints exactly as on
the runtime. Keep the context open until workers/streams finish; caller timeouts
do not necessarily kill workers. SDK retries and failures consume reservations.
The 1.3 session= binding remains compatible; bind it before constructing clients.
Do not silently switch models or use a simulated success as
proof of real inference. Keep wheel hashes, dependency versions, test results
and runnable source with the delivery. The wheel does not materialize notebooks
or this skill. Permission to test does not imply publishing or deploying.

Sources: [Wallet PyPI](https://pypi.org/project/agentic-wallet/),
[Wallet repository](https://github.com/JacoboGGLeon/agentic_wallet),
[Systems PyPI](https://pypi.org/project/agentic-systems/).
