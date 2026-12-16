# Agentic Systems 2.1.10

Prepared release, not yet published. Graph nodes now honor explicit and default
retry policies while retaining every attempt as evidence. Recovered failures
remain visible without failing a later successful result. Exhaustion, deadlines,
pause/resume and nested Tool usage retain their original evidence boundaries.
Default cache/error-handler policies are rejected explicitly rather than ignored.

Release tests use UTF-8 explicitly and portable LF fixture bytes. Real symlink
tests run on Linux; Windows without symlink privilege reports an explicit skip.
The standalone time-series notebook writes frozen UTF-8 snapshot bytes without
platform newline translation and rejects changed existing snapshots.
The bundled authoring skill, current examples and optional applications target 2.1.10.

The retry candidate was exercised with Wallet using local Ollama, local OpenAI
API key, local Bedrock API key and personal SageMaker Bedrock IAM. That evidence
belongs to the candidate wheel hashes; the final artifacts require their own CI.
ADA corporate IAM and the expanded full live grammar matrix remain unverified.

[Validation scope](VALIDATION_2110.md) · [Publishing](RELEASE_PUBLISHING.md)
