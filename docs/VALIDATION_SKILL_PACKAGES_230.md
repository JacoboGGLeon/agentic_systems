# Agent Skills 2.3 — implementation and local preview evidence

## Gate closure in progress: cycle 16, 2.3.0rc1

Detailed campaign logs and ledgers are retained locally and are not distributed
with the source checkout. Their inline paths below identify local evidence;
they are not downloadable repository hyperlinks. CI logs/artifacts and the
scoped summaries/hashes provide the portable validation record.

The owner authorized closing documentation, Markdown rendering, CI and mutation
while preserving Tokyo and keeping Wallet separate. Active version pins,
optional app metadata and learning targets now use RC1. All 36 notebooks retain
their recorded outputs; both Tokyo notebooks retain their original code cells
and captured outputs. The frozen Wallet authoring fixture is checked by its
four exact hashes, not relabelled as current SDK guidance.

Documentation coherence passes for 189 pages and 36 notebooks. Packaged Markdown
rendering passes with isolated readme-renderer 46.0/comrak 0.0.16, preserving ten
existing diagram PNGs and validating wheel/sdist plus the learning ZIP. The
intermediate documentation wheel is SHA256
`c802fcf787c7197d8fece37af18d0ba5f19b44b6a69db71afd3c22874d0422b3`;
it is not a sealed release. Source and installed suites passed 1227/5 before
the additional four CI-boundary cases, which also pass separately. SDK coverage
remains 2717/2717 statements; engine boundaries remain 123/123.

The fresh mutation scope includes all four modules with mutmut 3.10.0 and a
verified inherited offline boundary. Full emitted function mutations are
selected, including continuation-line cases excluded by the earlier covered-line
filter. Initial diagnostic attempts with guard violations are INVALID, not
mutation PASS. The new policy stays unreviewed until the full catalog is
complete and every survivor has an explicit reviewed outcome. No old mutation
count, equivalent approval or result certifies this run.

CI definitions check the exact PR head/dispatch SHA, use read-only permissions,
avoid persisting checkout credentials, and verify source/RECORD and the full
16-resource canonical bundle. Real GitHub run receipts remain separate from
local checks and require the authorized remote branch/CI operation. No
publication, merge, tag/release change, new provider inference or new resources
are authorized by this record.

Current work/evidence is `evidence/skills-230/closure16/`; its final report will
record actual results and commit/artifact identities. Historical campaigns and
the 47 provider requests remain unchanged. This closure creates zero new
provider requests.

## Prior local consolidation: cycle 15 (preserved record)

The source version and installed metadata now both declare **2.3.0rc1**. The
wheel SHA256 is **a6e93e5688c8e4e9ed4ee80398d1a2ab4df28d07509b7786136d64eb9ece5bcc**.
Its canonical authoring bundle retains all 15 previous resources, adds a package
reference and contains the authorized 1023×1023 PNG, 377932 bytes. The separate
Wallet companion keeps its 1254×1254 PNG, 435542 bytes, and old authoring version;
Wallet is not bundled or installed as a Python dependency. Wallet 1.5.0's
Systems <=2.2.0 resolver constraint remains unchanged and incompatible with RC1.

| Check | Current result |
|---|---|
| Fresh core installs, normal dependency resolver, no model extras | PASS on Windows Python 3.10–3.14, pip check each |
| Installed offline regressions | **1220 PASS / 5 SKIP on each Python 3.10–3.14**, exit 0 |
| Source regressions Python 3.14 | **1220 PASS / 5 SKIP**, exit 0 |
| SDK coverage source / installed | **2717/2717 statements (100%)**; engine validation boundaries **123/123** |
| Full engine coverage | 5133/10591; not claimed as 100% |
| Clean core-only package execution | Four cases per Python: both packages × directory/ZIP; Graph/System, exact Tool/state/lineage, PASS |
| Installed bytes / source / RECORD | PASS, 127 RECORD hashes |
| Canonical CLI distribution | PASS, nine commands; separately authorized reviewed example scripts, no inference |
| External format validator | skills-ref 0.1.0 pinned at 83021e2be457a9b6679148719c1f6074f0ad975e; two directories + two roundtrips PASS |
| Lint, isolated engine lint, configured strict type checks, import contracts | PASS; five import contracts kept |
| Wheel/sdist metadata check | twine check --strict PASS, no upload |
| General release documentation coherence | FAIL: optional app manifests/current learning material still 2.2; frozen README remains untouched |
| README/onboarding execution gate | FAIL: onboarding asserts 2.2.0 |
| Packaged Markdown render gate | BLOCKED: local readme_renderer[md]/cmarkgfm unavailable; twine metadata check is a different check |
| Exact-main CI certification, Linux matrix, full mutation and new acceptance policy | NOT RUN; local RC is not sealed for publication |

Python 3.11–3.13 offline installs use a **test-environment-only** constraint
websockets==16.1.1, satisfying the dependency range. The cached index selected
17.4 but lacked its wheel bytes for those interpreters; initial failed attempts
are retained. Python 3.10 and 3.14 installs are unconstrained. SDK dependencies
were not edited to hide a resolver failure. Test libraries were borrowed into
the installed-suite process after the independent core-only checks; no source
SDK path replaced the installed wheel. The initial test-launch collection error
and its corrected script search path are retained as separate logs.

The SDK payload delta against the exact public 2.2.0 wheel is one new runtime
module, `_skill_package.py`, plus the init export/version change and authoring
resources. Existing provider/framework/Graph/runtime modules are byte-identical.
The 18 live profiles are **historical PASS on their specific original artifacts**;
the offline 18-profile mocked transports were rerun in the current regressions.
The cumulative live count stays **47**, with **zero new inference requests**.
Original failures and NOT RUN outcomes remain in their campaign reports.

Current evidence: `evidence/skills-230/consolidation15/`, including independent
`JACA-GATES.md`, artifact hashes, source/installed XML, logs and final report.
Both PNG companions were already reviewed in cycle 13; cycle 14 found the
canonical bundle gap, which this consolidation fixes. Extra historical static
release checks and their baseline control are reported separately; failures are
not waived and do not replace the configured release CI requirements.

## Historical preview record through cycle 6 (preserved below)

Date: 2026-12-25. Scope: S1–S6 only. Cycles 1–2 and 4 were offline; the separately
authorized cycle 3 live result is recorded below. No publication, push or changes
to Wallet, approved README files or other repositories. Authorized configuration
was read only inside the local live runner and never copied or displayed.

## Identity and isolation

The original checkout is dirty at `d75435c6bc3088e3a61dfb3c08352a0b0baf5786`.
Its initial/final tracked and untracked status matches; nothing was reset,
cleaned, stashed or overwritten. The local NQA wheel had the wrong hash and
was not used as the baseline. A separate clone at `.tmp/skills-230`, branch
`candidate/skills-230`, starts from fetched public commit
`84c8ad9211e12d13234f8476ac7b0ee2592927a4`. No AGENTS.md was present in that
clone; the caller's graph-first instructions were applied. The clone was indexed
using codebase-memory-mcp, with no persisted graph added to source.

The certified baseline wheel remains unchanged, SHA256
`e5182f4338e949ab84b311dd628b3ed383d552a333158ec4303036edd91b1c10`.

Two deliberately distinct local artifacts exist:

| Artifact | Purpose | SHA256 |
| --- | --- | --- |
| `evidence/skills-230/versioned-dist-reviewed/agentic_systems-2.3.0.dev0-py3-none-any.whl` | Honestly versioned development preview, installed and tested | `d00479124e1dac33361f9227b38c28a02367f271d46ac7ba43241203b9ee7a7e` |
| `evidence/skills-230/behavior-dist-reviewed/agentic_systems-2.2.0-py3-none-any.whl` | Modified internal behavior probe retaining 2.2 metadata; never a public 2.2 replacement or publishable 2.3 artifact | `1fabf0cd24ac89428b72e1126a483a103897958caae259a5eb9f9039402233aa` |

`scripts/build_skill_package_preview.py` builds the preview from a new staging
directory, changing only project version and `__version__` to `2.3.0.dev0`.
The source checkout keeps inherited versioned documentation and authoring skill
at 2.2. The preview therefore is **not a sealed/certified release candidate**.
Bundled authoring skill migration, release policies, release documentation
coherence, multi-Python CI, mutation and full release coverage gates remain
NOT RUN/outside this delivery. The approved README files are unchanged.
Both reviewed wheels contain exactly the new module bytes in source; the
installed preview's module bytes and version were also checked.

## Contract and tickets

See `decisions/0003-skill-package.md` and `SKILL_PACKAGES_230.md`.
The only added public name is `toolkit.SkillPackage`. The existing 15 public
construction signatures and original Graph reexports remain checked. Three
historical surface-count assertions now allow exactly that one additional name.
No existing runtime, Skill factory, Graph, Agent, System or Python loader changed.
PyYAML `>=6.0.2,<7` is a core parsing dependency, lazily imported by package access.

| Ticket | Result |
| --- | --- |
| S1 | PASS: ADR, minimum contract and numeric security profile; reviewed by JACA |
| S2 | PASS: metadata-only discovery, bounded enumeration, detached metadata, invalid candidates fail explicitly |
| S3 | PASS: explicit instructions/reference reads, confined paths and identity-change detection |
| S4 | PASS: bind reuses runtime Skill, caller Tools only, A/B actor and deterministic Python/Graph controls |
| S5 | PASS within declared profile: standard ZIP, deterministic bytes, manifest, hostile inputs, external reference validator |
| S6 | PASS for independent offline Tokyo, docs, core installation and behavior evidence; Wallet resolver compatibility and live routes remain blocked/unverified as below |

JACA independently ran the earlier complete package suite (88 PASS, 1 SKIP)
and five selected final controls (5 PASS). Final review found no remaining
S1–S5 blockers, limited to the code/contract reviewed, not release certification.

## Initial cycle — executed checks

All paths below are relative to the isolated clone.

| Check | Result | Evidence |
| --- | --- | --- |
| Configured official offline source regression suite | PASS, exit 0: **1210 passed, 5 skipped** | `evidence/skills-230/regressions-reviewed.log`, `.xml` |
| New package suite + statement coverage gate | PASS, exit 0: **91 passed, 1 skipped**, **286/286 statements (100%)** | `evidence/skills-230/package-coverage-reviewed.log`, `.json` |
| Installed actual 2.3.0.dev0 package/public/Graph contracts, without model SDKs | PASS, exit 0: **112 passed, 1 skipped, 13 deselected** | `evidence/skills-230/preview-reviewed-tests.log`, `.xml` |
| Clean core install, Python/Graph Tokyo, roundtrip, absent optional SDKs and pip check | PASS, exit 0 | `preview-install.log`, `preview-reviewed-install.log`, `preview-reviewed-smoke.log`, `preview-reviewed-pip-check.log` under evidence |
| Internal behavior wheel core smoke/pip check | PASS, exit 0; explicitly modified 2.2 metadata | `behavior-clean-smoke.log`, `behavior-clean-pip-check.log` |
| Wallet 1.5.0 local capture and fresh persisted readback | PASS, exit 0 against internal behavior wheel | `behavior-wallet-smoke.log`, `behavior-wallet-pip-check.log` |
| Actual reviewed 2.3 preview + Wallet dependency resolution | EXPECTED FAIL, exit 1: ResolutionImpossible | `wallet-preview-reviewed-resolver.log` |
| Real Windows junction rejection | PASS, exit 0; filesystem reparse attributes 1040 | `junction.log` |
| Ruff over SDK, configured tests and added scripts/example | PASS, exit 0 | `ruff-reviewed.log` |
| External reference validation before/after roundtrip, including final installed preview bytes | PASS, exit 0 | `reference-validation.log`, `reference-versions.txt`, `roundtrip-reviewed.log` |

The one package skip is actual symlink creation denied by Windows privileges.
The reparse rejection branch is tested, and an actual Windows junction was
separately rejected. Other skips are inherited optional/live or platform cases;
they are recorded in the regression XML. The warning is deliberate creation of
a duplicate ZIP entry for the rejection test. No failure is hidden as a skip.
The official guard reports blocked attempts=0 and real inference requests=0.

Commands (PowerShell; source interpreter is the existing offline test environment):

```powershell
$env:AGENTIC_TEST_VERSION='2.2.0'
../phase6/314/Scripts/python.exe scripts/test_offline_214.py --source --tb=short --junitxml=evidence/skills-230/regressions-reviewed.xml
../phase6/314/Scripts/python.exe scripts/test_offline_214.py --source tests/current/test_skill_package.py -p pytest_cov --cov=agentic_systems._skill_package --cov-report=term-missing --cov-fail-under=100
evidence/skills-230/core-env/Scripts/python.exe scripts/build_skill_package_preview.py
evidence/skills-230/preview-env/Scripts/python.exe scripts/check_skill_package_installed.py
evidence/skills-230/preview-env/Scripts/python.exe -m pip check
$env:AGENTIC_TEST_VERSION='2.3.0.dev0'
evidence/skills-230/preview-env/Scripts/python.exe scripts/test_offline_214.py tests/current/test_skill_package.py tests/current/test_public_contract.py tests/v214_graph/test_graph_contracts.py -k 'not mock_transport and not bedrock' --tb=short
evidence/skills-230/wallet-env/Scripts/python.exe scripts/check_skill_package_installed.py --wallet
evidence/skills-230/ref-env/Scripts/python.exe -m skills_ref.cli validate examples/skill_packages_tokyo/tokyo-quote
evidence/skills-230/ref-env/Scripts/python.exe -m skills_ref.cli validate evidence/skills-230/reference-roundtrip/tokyo-quote
```

The builder refuses an existing staging directory. Existing runs/artifacts are
retained; do not blindly overwrite them when reproducing. Installed environments,
generated source staging and logs are local evidence, not distribution payload.

## Provider/framework matrix — 18 candidate cells

Each cell below is a route candidate declared by the existing adapters. It is
not a support promise for any model or endpoint. `mocked` means the actual
installed SDK/provider path ran with a synthetic response and no socket request.
Cycle 2 closes all eight previously untested SDK transport cells. All 18 cells
have **loopback: NOT RUN; live: NOT RUN** in this offline delivery. No route was
proven unsupported by these tests; model/server compatibility remains unverified.
Published compatibility/readiness reports describe configuration/dependencies,
not observed provider execution. They also group auth/endpoint variants that
this table deliberately separates.

| Declared route/configuration | Native model runtime | OpenAI Agents SDK | AWS Strands |
| --- | --- | --- | --- |
| OpenAI, explicit synthetic API key/endpoint | mocked: real OpenAI client + httpx.MockTransport | mocked: real SDK Responses + Tool/lineage PASS | mocked: real SDK streaming Chat Completions + Tool/lineage PASS |
| Bedrock bearer API key, explicit region | mocked: botocore Converse | mocked: actual SDK + botocore Converse | mocked: actual SDK + botocore Converse |
| Bedrock caller-borrowed IAM session | mocked: botocore Converse | mocked: actual SDK + botocore Converse | mocked: actual SDK + botocore Converse |
| Ollama local endpoint sentinel | mocked: OpenAI-compatible client, no loopback socket used | mocked: real SDK Chat Completions + Tool/lineage PASS | mocked: real SDK streaming Chat Completions + Tool/lineage PASS |
| Ollama cloud endpoint/key sentinels | mocked: OpenAI-compatible client | mocked: real SDK Chat Completions + Tool/lineage PASS | mocked: real SDK streaming Chat Completions + Tool/lineage PASS |
| vLLM endpoint/key sentinels | mocked: OpenAI-compatible client | mocked: real SDK Chat Completions + Tool/lineage PASS | mocked: real SDK streaming Chat Completions + Tool/lineage PASS |

All eighteen mocked cells assert activated A instructions, absent references and only
the caller Tool in the actual request inventory, plus a successful RunResult.
Native endpoint tests assert effective URL and synthetic Authorization headers.
Distinct local/cloud sentinels beat a conflicting synthetic Ollama environment.
Bedrock checks actual signature selection (`bearer` versus `v4`), including a
conflicting ambient bearer sentinel. IAM checks that the caller session actually
created the runtime client. These tests do not authenticate against AWS or prove
live IAM rights. The Python actor executes quote deterministically; Graph/System
is a separate passing control without LLMs. The eight new SDK cells additionally
invoke the real deterministic Tool once, validate its returned payload/call ID in
the second model request, final text and System/Agent/Tool lineage. Model responses
are scripted fixtures; this does not establish model reasoning or live selection.

Test environment versions are pinned in `evidence/skills-230/test-versions.json`:
Python 3.14.8, OpenAI 2.54.0, OpenAI Agents 0.18.3, Strands 1.70.0,
boto3/botocore 1.45.5, httpx 0.29.0, PyYAML 6.0.5. The clean core resolved
LangGraph 1.3.6, while the reused test environment has 1.3.5. No claim covers
every allowed dependency version or Python 3.10–3.13. No .env was accessed.

Future live smoke remains NOT RUN: requires separately approved fixed models,
endpoints/auth, a persistent request/money budget including SDK retries and a
transport cap. No live authorization is inferred from available credentials.

## External format reference and integrity scope

Read the official [Agent Skills specification](https://agentskills.io/specification)
and [Anthropic guide](https://resources.anthropic.com/hubfs/The-Complete-Guide-to-Building-Skill-for-Claude.pdf).
External validator: `skills-ref` **0.1.0**, independent repository
`https://github.com/agentskills/agentskills`, exact commit
`83021e2be457a9b6679148719c1f6074f0ad975e`, installed in its own environment.
Its validation accepts the original Tokyo folder and the standard folder obtained
from our exported ZIP. It validates frontmatter, not our security profile or
manifest, and accepts some Unicode names outside this portable ASCII profile.
No claim of official certification is made.

ZIP export is checked for deterministic bytes, reopen/verify, and exact content
preservation. Negative tests cover generated manifest and archive limits before
destination creation, reserved manifest file/directory collisions, deep paths,
duplicate/case/Unicode collisions, traversal, symlinks/reparse, unsafe YAML,
size/count limits and substitution of a ZIP after metadata discovery.
File bytes are preserved; empty directories are not. Verification is explicit;
hashes establish integrity relative to a manifest, not author trust, permission,
instruction safety or sandboxing against concurrent malicious writers.

## Wallet constraint and remaining release limitations

Verified actual Wallet 1.5.0 wheel SHA256:
`17a78d578c02bfec0d10efb459bbaf1112c9fa85c239fc1965f3dbd510da8e65`.
Its declared dependency is `agentic-systems>=2.1.10,<=2.2.0`.
Pip dry-run against the real versioned preview and Wallet fails as expected.
No dependency was changed, and no `--no-deps` installation is presented as
compatibility evidence. The successful local capture/readback uses the modified
internal wheel that still declares 2.2.0; it proves behavior only. No out-of-range
Wallet installation, AWS/S3 access, billed-usage claim or Wallet 2.3 certification
was performed. A future compatible Wallet release is a separate task.

Other limits: cycle 3 adds partial live evidence below, not a complete real-route
certification; symlink privilege coverage has the stated gap; release documentation,
mutation, complete release coverage/CI and multi-platform matrix are not certified.
This delivery is a validated implementation and local development preview.

## Cycle 2 — eight real-SDK transport gaps closed

Scope was tests and evidence only. No SDK source, public API, dependency, Wallet
pin, approved README, wheel, release or other repository was changed. Preview
SHA256 remains `d00479124e1dac33361f9227b38c28a02367f271d46ac7ba43241203b9ee7a7e`.

`test_package_real_sdk_mock_transport` parametrizes the same package A, Tool quote,
Agent and Graph/System over four routes and two frameworks. Package B is discovered
and remains inactive. Every request checks its exact URL and synthetic bearer
sentinel, against conflicting synthetic environment endpoints/keys. Only the HTTP
transport is replaced with `httpx.MockTransport`; real SDK clients, request/response
models, HTTP hooks, Runner/Strands execution and serializers remain in place.
Unexpected URLs or extra requests fail. The first request contains A instructions
and quote only; both requests exclude B instructions and all references.

The scripted service asks for quote(count=2). The actual caller Tool runs once
and returns total=6; the second request must carry this exact result and
`call_quote`. For these pinned SDK versions, OpenAI Agents serializes free-form
function output as Python dict text, Strands as JSON. Both are asserted explicitly,
without executing text or changing production normalization. Responses uses
`function_call_output`; Chat Completions uses a `role=tool` message. Strands SSE
chunks are parsed by the real streaming client. There are exactly two mock HTTP
requests, no retries/fallback, a successful RunResult, expected final text on the
System and Agent, preserved business state and one successful Tool event with
lineage invariants passing. Synthetic token counters are not billed usage.

| Cycle 2 check | Result | Evidence under `evidence/skills-230/` |
| --- | --- | --- |
| Eight new SDK/provider cells, strengthened final assertions | PASS, exit 0: 8 passed, 92 deselected | `sdk-eight-final.log`, `.xml` |
| Same eight against the unchanged installed 2.3.0.dev0 preview | PASS, exit 0: 8 passed, 92 deselected | `sdk-eight-installed-preview.log`, `.xml` |
| First regression snapshot before assertion refinement | PASS, exit 0: 1218 passed, 5 skipped | `cycle2-regressions.log`, `.xml` |
| Final full official offline regression suite after assertion refinement | PASS, exit 0: **1218 passed, 5 skipped** | `cycle2-regressions-final.log`, `.xml` |
| Ruff on the modified tests | PASS, exit 0 | `cycle2-ruff.log` |

`cycle2-matrix.json` records observed per-cell JUnit properties for both source
and installed preview: effective wire route, SDK framework/provider, two HTTP
requests, one Tool invocation, exact tool output/call ID and lineage invariants.
The original warning/skip reasons remain unchanged; no cell failed or was skipped.

The installed-preview run asserts its version, site-packages location and module
bytes first. Optional SDK dependencies are borrowed read-only on the process
import path from the existing offline test environment; this is not a new clean
installation/dependency-resolution certification for extras. No wheel rebuild
was necessary. Earlier clean-core installation evidence remains separate.

JACA independently observed the first 8-pass run and approved the subsequent
payload/call-ID/final-output assertion refinement. Earlier over-strict test
assumptions failed (8 cases): they assumed JSON text for both SDKs and expected
model text to populate a final_output graph channel. The probe and failure logs remain retained as
`sdk-eight-reviewed.log` and `sdk-eight-representation-probe.log`. SDK behavior
was correct; only the test assertions were corrected.

Reproduce the eight-cell run with the existing offline environment:

```powershell
$env:AGENTIC_TEST_VERSION='2.2.0'
../phase6/314/Scripts/python.exe scripts/test_offline_214.py --source tests/current/test_skill_package.py -k test_package_real_sdk_mock_transport --tb=short -o junit_family=legacy --junitxml=evidence/skills-230/sdk-eight-final.xml
```

All 18 route/framework candidate cells now have offline transport evidence.
Loopback services, real authentication, real model behavior and live inference
remain NOT RUN in this cycle. Any separately authorized live campaign is a later
cycle with its own evidence and budget; no live call was made here.
Authorization for that later campaign was communicated during this cycle:
18 combinations, at most 36 real requests total and 2 per cell, 128 output tokens
per request, no retries, synthetic Tokyo data and already enabled economical
models. JACA will start it separately with the authorized configuration location;
this offline cycle neither opens that .env nor uses the request allocation.

## Cycle 3 — authorized live campaign, partial result

Final evidence: live campaign report (`evidence/skills-230/live3/REPORT-FINAL.md`, retained locally)
and `evidence/skills-230/live3/ledger-final.json`. The initial automatic launch
rejection was resolved by Jacobo's direct confirmation in this chat. No process
started or budget was consumed by the rejected launch. The existing ledger was
not reset. The reviewed preview and its SHA remain unchanged.

**4 PASS / 11 FAIL / 3 NOT RUN; 19/36 reserved transport attempts; max 2/cell.**
All 19 requests had an inspected output cap of 128. Bedrock bearer passed with
all three frameworks, and Ollama Cloud passed with native. IAM did not run because
an offline-resolved frozen session was unavailable. Local Ollama did not record
the required Tool under the fixed cap; vLLM attempts hit ConnectError. OpenAI and
both cloud SDK cells were limited by guard validation/Blocked failures, not
established model/provider incompatibilities. No failed cell was retested.

The ledger records 12 HTTP 200 responses and seven attempts without HTTP status.
Usage is known for 11/19: **3368 input + 483 output = 3851 observed tokens**.
Eight usages and cost remain unknown. Reservations include failures that may not
have reached a provider; 19 is not a billed-inference count. The 17 unused attempts
do not authorize retests.

The new guard passed 21 offline tests including all 18 real-SDK/stub paths before
launch. Live exposed compressed-wire observation and async ContextVar/executor
limitations, independently reproduced offline; exact attribution of the real
failures remains unproven because raw headers/stacks were not retained. The used
harness was preserved, not patched during/after the campaign. Its limitations
must be fixed offline before another explicitly authorized campaign. JACA verified
the SQLite integrity, counts, usage, claim and exact artifact/gate hashes.

## Cycle 4 — offline guard correction, no live retest

Isolated harness report (`evidence/skills-230/live4/REPORT.md`, retained locally) and
proposed later retest (`evidence/skills-230/live4/RETEST_PROPOSAL.md`, retained locally).
The revised harness is entirely in `evidence/skills-230/live4`; all 39 files of
the original `live3` tree remain byte-identical, including real ledger **19/36**,
claim, scripts, gate and report. The wheel remains `d0047912…`. No credentials
or `.env` were accessed by the offline driver, and no service was contacted.

Red reproductions fail for gzip JSON/SSE call-ID extraction and executor context
loss. Final pytest: **65 PASS, exit 0**. All 18 actual-SDK paths pass with gzip
and deflate responses and scoped synthetic DNS answers (72 simulated sends over
two independent test scenarios). Call IDs, result, observed usage and lineage
are checked. Compression bombs/malformed entities, forged/expired/revoked scopes,
wrong destinations, single-use reservation binding, request timeouts, retries
and quota boundaries fail closed. JACA independently ran the suite and approved
the offline correction within its reviewed scope.

The previous live failures are not reclassified: the corrected mechanisms are
plausible harness causes, not retrospectively confirmed causes of real responses.
The proposal covers exactly five harness-affected cells and a new explicitly
authorized budget of at most ten attempts, with per-cell historical-limit
implications stated. Ollama local, vLLM and IAM remain separate cases requiring
non-invasive preflight and separate scope. The 17 unused original reservations
were not spent and are not automatic permission for retests.

## Cycle 5 — directly authorized five-cell live retest

Final retest report (`evidence/skills-230/live5/REPORT-FINAL.md`, retained locally),
`results.json`, `campaign.sqlite3` and `ledger-audit.json` preserve the separate
campaign. After automatic review rejected the delegated approval before process
creation, Jacobo directly confirmed these five cases and limits in this chat.
The blocked launch consumed zero attempts; the approved driver started once.

**5 PASS / 0 FAIL / 0 NOT RUN, exactly 10 new attempts, 29 cumulative.**
OpenAI passed native, OpenAI Agents and Strands; Ollama Cloud passed OpenAI Agents
and Strands. Each used two requests, HTTP 200, cap 128, no retries, exactly one
real quote Tool, matching result/call ID, final Tokyo total 6, RunResult.ok,
preserved state and valid lineage. Usage was known for all ten requests:
**2066 input + 100 output = 2166 tokens**; maximum observed output was 14.
Cost remains unknown. Runner exit 0 is supported by per-cell checks and ledger,
not treated as evidence on its own.

The new driver passed ten offline pytest tests before inference, including
gzip/deflate actual-SDK stubs, scoped DNS, transport timeouts counted without
retry, profile/history mismatch and quota/claim protections. Read-only binding
retains the historical 19 attempts, exact ledger/claim/plan hashes and maximum
29. All 39 live3 and 37 live4 files remain byte-identical. Reviewed guard code,
installed preview, wheel SHA d0047912…, SDK, README and Wallet are unchanged.
The evidence secret-value scan passed. JACA independently verified ledger/JSON
agreement, scope, counts, usage, profiles, single-use wire activations, gate
hashes and immutable trees without network or configuration access.

Latest per-cell live evidence now totals **9 PASS / 6 FAIL / 3 NOT RUN**.
IAM, local Ollama and vLLM were not touched. Original cycle-3 failures remain
recorded; the successful revised-harness retest does not retrospectively prove
their exact causes. The new ten-attempt authorization is exhausted. No further
live action or publication occurred.

## Cycle 6 — offline diagnosis of IAM, local Ollama and vLLM

Diagnosis (`evidence/skills-230/offline6/REPORT.md`, retained locally) and
next-cycle preparation (`evidence/skills-230/offline6/NEXT-CYCLE.md`, retained locally) preserve
the distinction between live gaps and synthetic contract checks. Final targeted
suite: **113 PASS, exit 0**, actual requests zero. No .env/credentials, services
or IAM refresh were accessed. The 18-cell gzip/deflate actual-SDK/stub matrix
remains green in the new evidence folder. Existing borrowed-session tests pass
with synthetic configuration, including IAM/SigV4 precedence over ambient bearer.

Local Ollama's no-Tool length/128 response and vLLM's no-status ConnectError are
reproduced synthetically as failures, with no retry or false PASS. A separate
HTTP 400 fixture distinguishes protocol/server rejection from connectivity;
it is not asserted to be the historical vLLM cause. Required Tool choice reaches
all three local payloads. Positive required → quote → final paths now pass in
two simulated sends per framework; the continuation releases forced selection
(native/OpenAI Agents omit it, Strands uses auto). Thinking-related kwargs tested
are not accepted by the public portable runtime; no defaults or SDK code changed.

The live matrix remains **9 PASS / 6 FAIL / 3 NOT RUN**, cumulative reservations
29. All 39 live3, 37 live4 and 36 live5 files, claims, ledgers, gate hashes and
wheel d0047912… remain unchanged. IAM still needs a specifically selected usable
frozen session and prospective profile; local Ollama needs available existing
service/model plus later model compliance evidence; vLLM needs existing service/
model connectivity before inference. No current readiness is implied by fixtures.

The next proposal separates those preflights and user actions. If later directly
authorized and ready, nine cells could require at most 18 new / 47 cumulative
attempts, two per cell at 128, no retries. This planning ceiling is not permission
or a new reservation. Any IAM inference used to establish access counts inside
its explicit budget. No real driver or new live campaign was started.
