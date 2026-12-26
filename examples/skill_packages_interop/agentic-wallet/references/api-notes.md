# Wallet 1.4.0rc1 portable candidate API notes

Use activate/open/capture with s3= for AWS storage or path= for local files.
Their session= argument is the storage session. Inference uses separate runtime
credentials. Local capture and budgets work without AWS access.

```python
wallet = agentic_wallet.activate(path="./wallet")
budget = wallet.budget(name="experiment-v1", limit=10)
with budget.protect(provider="ollama-runtime", endpoint=OLLAMA_ENDPOINT):
    result = actor.run(input_data)
```

protect accepts openai-runtime, ollama-runtime and bedrock-runtime. It uses
HTTPX for OpenAI/Ollama and botocore for Bedrock, independent of IAM/API key.
OpenAI defaults to https://api.openai.com/v1; Ollama defaults to
http://127.0.0.1:11434. Declare cloud/proxy endpoints explicitly. Matching traffic
in the whole process shares the active budget. Other processes need their own
guard, but can share one persisted budget. A guard is opt-in transport accounting,
not a network sandbox; custom transports that bypass these hooks are not covered.
Keep it active until workers and streams end. Do not replace explicit routes or
credentials with fallbacks to make a test pass.

When the user means local Ollama, inspect installed models and select downloaded
weights, not a :cloud tag. Set the runtime and guard endpoint to
http://127.0.0.1:11434/v1 explicitly; do not inherit a cloud URL from .env.
api_key="ollama" is a nonsecret local placeholder when the compatible client
requires a value; it also avoids inheriting an unrelated cloud key.

The following session-bound API is retained for 1.3 compatibility.

The normal entry point is a Wallet object; no submodule imports are needed.

```python
import boto3
import agentic_wallet

session = boto3.Session(region_name=REGION)
wallet = agentic_wallet.activate(s3=S3_URI, session=session)
budget = wallet.budget(
    name=BUDGET_NAME, limit=MAX_REQUESTS, session=session,
    spec={"model": MODEL_ID, "region": REGION, "max_tokens": MAX_TOKENS},
)
budget.check_available()
# Construct the Bedrock runtime/clients with this session after binding budget.
# Configure MODEL_ID, REGION and MAX_TOKENS on the actual runtime too.
```

`name` is explicit and `limit` is a positive integer. Same configuration reuses
persisted reservations; limits are not silently replaced or reset. `spec` is
immutable JSON metadata, not enforcement of model, region, tokens or monetary
cost. Configure those separately on the runtime.

Bind `session` before creating clients/actors. The library installs its transport
hook and counts attempted Bedrock requests, including failures and retries.
A session has one budget; several sessions can share a budget. Avoid adding a
second manual callback or reserving manually on each automatically counted call.

`budget.used()`, `remaining()`, `status()` and `check_available(minimum=1)` read
persisted state. `check_available` does not reserve capacity. `reserve()` writes
a conditional S3 reservation or a locked atomic local record and is an advanced manual operation. Concurrent
reservations, rather than a preceding availability check, enforce the cap.

`wallet.detach_budget(session=session)` removes the binding and invalidates the
callback in existing clients; an already started reservation may finish.
`wallet.deactivate()` stops execution capture but does not detach the budget.
Detach explicitly when ending a temporary test binding. Detaching does not erase
reservations. Construct new clients after explicitly changing a binding.

BudgetStatus exports `id`, `name`, `limit`, `used`, `remaining`, `exhausted`.
Rendering/exporting an existing snapshot does not repeat queries.

Handle errors by their meaning:

- `BudgetExceeded`: capacity is exhausted; stop requests.
- `ReadOnlyError`: the requested operation requires a writable handle.
- `ScopeChangedError`: identity/Space changed; stop and establish correct scope.
- `ConfigurationError`: incompatible configuration or binding.
- `RecordingError`: capture/persistence failed; retain its explicit stage.
- `ValueError`/`TypeError`: invalid inputs; correct them before persistence.

Use installed signatures for optional query/monitor arguments. Do not assume
historical `RequestBudget` imports are needed; new examples use `wallet.budget`.
