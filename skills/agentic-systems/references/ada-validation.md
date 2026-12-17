# Published-wheel ADA validation · 2.1.11 target · ada-20261217

The user-run enterprise ADA notebook validated published Systems 2.1.11 and Wallet
1.4.1 with Bedrock IAM, qwen.qwen3-32b-v1:0, us-east-1, Python 3.12.9. Public wheel
hashes and package files matched; required Tool and strict positive/negative judges
passed. A new kernel verified 22 new roots and 26 historical anchors. The parent
budget moved 20 to 24 of 40; the release sublimit used 4/4. Readback used zero
inference and zero S3 writes; old diagnostic counters remained 2/2.

Retain the candidate Markdown-wrapped JSON failure, the diagnostic parser-error
masking, first-harness failures, expired-token failures and same-kernel Run All
failure. A later successful run does not rewrite those executions. Summaries use
the latest outcome per check while retaining every attempt; a real failed live
case still blocks acceptance. One old anchor lacked payload before these tests;
preserve that limitation and never fabricate missing evidence.

For this one-Tool fixture allow two turns/HTTP requests. Its two judge controls
add two requests. The four-attempt sublimit counts failures and retries too;
reaching it blocks further calls rather than granting an automatic retry.
Compare full expected Eval data snapshots; use a custom check for intentional
subset comparisons. Bedrock ToolEnvelope.v1 stores business output in data:
validate the declared envelope before reading it, without inventing fields.
Strict JSON parsing must preserve JSONDecodeError; never replace it with an
assertion in except or strip fences to make a verdict pass.

Verify the changed kernel nonce and PID explicitly. Package-identity PASS is not
proof of a new kernel. Restart after installation, run generation, restart again,
and run only readback. Do not repeat model calls to troubleshoot read-only recovery.
For same-version candidates, reinstall exact public wheels with --force-reinstall
--no-deps after dependency resolution. Bind existing parent/child budgets before
clients and keep their immutable names/specs; workspace deletion grants no new cap.

Local Ollama, local OpenAI API key and personal Space IAM passed the focused matrix.
Refreshed Bedrock API key passed authentication/capture/readback only; its full
Tool/judge matrix remains untested with that refreshed credential. The complete
historical API/provider/framework matrix and live enterprise monitor browser/proxy
access were not certified by this closeout. Do not generalize to all models or roles.

This is an authoring-skill documentation revision. Original PyPI wheel bytes,
bundled skill snapshots and sealed release assets stay unchanged. The updated ZIP
is separately versioned and retains the original logo. No new inference grant.

[Validation record](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/VALIDATION_ADA_2026-12-17.md) · [Sanitized summary](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/validation/ada-2026-12-17.summary.json).
