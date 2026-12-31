# Changelog

## 2.4.0 (candidate)

- Expose selected Tools and JSON resources through a loopback MCP server. Bind discovered Tools with explicit input and output schemas using the optional MCP client.
- Select bounded Streamable HTTP explicitly. Keep stateless JSON as the default. Preserve request receipts, deadlines and local cancellation throughout Graph execution.
- Select native Skill Tools by name or position while preserving tuple behavior.

## 2.2.1

- Preserve independent Memory snapshots and separate the SDK version from historical applications and lessons. See the [release notes](docs/RELEASE_NOTES_221.md).

## 2.2.0

- Model-backed Agents receive authored nonblank Skill instructions; explicit Agent instructions, contracts and policies have precedence. Graph and Python-runtime execution are unchanged.
- Introduce the Tokyo bakery end-to-end walkthrough, with runnable notebook, evaluations and human-readable results.

- Run a Tool directly with a keyword-only Context in sync and async code. Follow the bakery workflow from the first Tool to a composed System and test the result offline. Use the [notebook guide](docs/NOTEBOOKS.md) for runnable lessons.

- Evaluate a Tool directly with Eval. Evaluate a Skill through an explicit Agent.
- Improve CLI dependency diagnostics, Skill delivery and offline notebook execution.
- Preserve nested execution evidence and share high-resolution deadlines across actors and retries.
- Keep all existing public exports and signatures. Wallet 1.4.1 requires an earlier SDK.

## 2.1.11

- Preserve target and judge evidence when Eval acceptance callbacks or judge parsers fail.
- Retain the raw actor response and original parser error without repairing invalid JSON.
- Update the bundled authoring skill and add sync/async, compiled and persistence regressions.


## 2.1.10

- Apply Graph node/default retry policies and preserve failed and recovered attempts.
- Retain nested usage and continuation evidence across retries and pause/resume.
- Reject unsupported default cache/error-handler policies explicitly.
- Fix portable UTF-8, LF hash fixtures and symlink-capability release tests.
- Align bundled skill, current learning targets and optional apps with 2.1.10.

## 2.1.9

- Teach the core grammar through five progressive README interactions with code, Mermaid and interpreted outputs.
- Align current docs, tutorial/example targets, optional package metadata and the bundled authoring Skill to 2.1.9.
- Separate immutable 2.1.8 real-data evidence from unexecuted 2.1.9 application source.
- Keep explicit Agent contracts/policies as advanced references; expanded validation is planned for 2.1.10.
- Preserve SDK execution behavior; use the version-specific offline maintenance acceptance policy and immutable artifact promotion gates.

## 2.1.8

- Make RunResult.evidence() the primary evidence export; preserve to_dict() as a compatibility alias with the same schema and redaction.
- Consolidate concepts, execution, results, evaluation and integration guides; distinguish current usage from historical acceptance.
- Align active examples, notebooks and bundled authoring skill; provide an independently exportable skill ZIP.
- No change to providers, actor behavior, memory persistence or existing AWS acceptance scope.


## 2.1.7

- Bundle the authoring skill in wheel/sdist; add offline skill info/install/export.
- Remove `new`, the project scaffolder, templates and the skill's scaffolding script (breaking CLI change).
- Start applications from examples/notebooks or bundled skill assets instead.
- Align active SDK, optional packages, skill and learning targets with 2.1.7.
- Preserve existing files, historical evidence and published 2.1.6 artifacts.
- Agent execution behavior is unchanged. Record targeted, operator-reported Bedrock acceptance in SageMaker Studio and Processing against the frozen 2.1.7 candidate; EMR and distributed Spark remain unverified.

## 2.1.6

- Improve Tool-first onboarding, API/CLI guidance, actor contracts and example execution instructions.
- Generate English notebook narrative in scaffolded projects; retain the public API and runtime behavior.
- Include reviewed 2.1.5 Bedrock/vLLM campaign evidence and 33 fresh-kernel notebook checks with real local MCP/A2A fixtures.
- Preserve historical artifact identity: no live inference is claimed on the new 2.1.6 packages.
- Retain the complete quality and mutation gates and immutable TestPyPI-to-PyPI promotion.

## 2.1.5

- Add behavioral contract coverage and simplify redundant result/configuration normalization.
- Execute every selected mutation and reject every unresolved outcome; retain six individually reviewed JSON-encoding equivalents separately.
- Translate all 33 active notebooks and their guides into English; add validated Markdown reading views and complete Python metadata.
- Fix PyPI description links and expose documentation/tutorial URLs.
- Refresh the versioned skill and optional application packages.
- Verify exact release bytes on Python 3.10â€“3.14 and require the mutation gate before sealing. New live inference and IAM/GPU certification are not claimed.

## 2.1.4

- One Pydantic-based public grammar; LangGraph orchestration for Agents, Systems and Environments.
- Context, bounded Memory, explanatory lineage, human_results and isolated Eval cases.
- Preserve Bedrock Tool selection, reject empty outputs and retain failed synthesis evidence.
- Fix per-actor native Ollama connections for local/cloud coexistence, sync and async.
- Restore explicit financial notebooks, English README, Studio and versioned skill.
- Known limitation: Bedrock/Qwen can omit required nullable Tool fields; local validation rejects them without defaults. This scenario is excluded from passing acceptance.
- Acceptance: offline CI on the stable artifact plus user-approved executable-payload equivalence to the dev8 wheel tested online; no new inference is claimed.


## 2.1.4.dev8 Â· Graph y compilaciÃ³n (sin publicar)

- Runtime Bedrock acepta una sesiÃ³n prestada, conserva IAM sin cambiar IMDS
  globalmente y serializa sus invocaciones. El complemento ADA independiente
  ofrece diagnÃ³stico read-only; no acredita acceso real a AWS/ADA.
- compile reconoce propietarios callable y mÃ©todos ligados para validar hijos
  y rechazar ciclos antes de ejecutar.
- Se unifican suite canÃ³nica y CI; una construcciÃ³n se prueba en las cinco
  versiones Python. La ejecuciÃ³n remota continÃºa pendiente.
- CLI tiene ayuda y errores explÃ­citos; el scaffolder genera tests, ejemplo
  mÃ­nimo y notebook completo. Lineage/Memory cambian decisiones y el notebook
  muestra progreso por Environment y aislamiento por caso de Eval.
- Las capacidades siguientes se incorporaron en dev7 y se conservan en dev8:
- Graph es el Ãºnico nombre pÃºblico del StateGraph original de LangGraph; se
  retira check pÃºblico y se conserva compile para preparaciÃ³n estructural.
- Tools Pydantic validan el binding de su parÃ¡metro modelo y funcionan como
  nodos; el adaptador OpenAI evita envolturas y coerciÃ³n previa de argumentos.
- Eval usa vistas de Memory aisladas por caso, incluidos accesos desde Tools,
  nodos y checks; no altera Memory de producciÃ³n ni clona servicios externos.
- human_results muestra operaciones y estados reales, con un ID raÃ­z; las
  entradas anidadas se conservan. La evidencia detallada permanece disponible.
- Ejemplo explÃ­cito con funciones nombradas, Graph en tres niveles y mÃ©trica
  de recompensa en Environment.update; sin reward= ni entrenamiento implÃ­cito.

## 2.1.4.dev6 Â· gramÃ¡tica y comprobaciÃ³n local (sin publicar)

- check valida construcciÃ³n de Tools, Skills, Agents, Systems, Environments
  y Evals; el decorador acepta Tools declaradas o fÃ¡bricas sync/async.
- Se retiran Limits, Action y Runtime pÃºblicos. Context se inyecta directamente
  en Tools y nodos; proyecciones de input explÃ­citas conservan evidencia hija.
- Plazo raÃ­z opcional en run/arun, compartido con scheduler y reintentos;
  el nÃºmero de nodos solo se observa y no constituye una cuota.
- Agent organiza una capacidad y System coordina la aplicaciÃ³n, cada uno
  con su grafo original LangGraph. Pausa/reanudaciÃ³n conserva trabajo y linaje.
- Scaffolder, skill, tutorials/examples y Studio usan la misma API; nueva
  aceptaciÃ³n offline vinculada al wheel, sin transferir resultados live previos.

## 2.1.4.dev5 Â· correcciÃ³n local de Bedrock, build 03 (sin publicar)

- ActivaciÃ³n de strict tool use para Qwen3 32B cuando el esquema original
  pertenece al subconjunto soportado; una proyecciÃ³n comÃºn para native,
  OpenAI Agents y Strands. Se preservan required, null, restricciones y datos.
- Esquemas no representables y modelos no verificados conservan su esquema
  original y validaciÃ³n local. No se reparan omisiones ni se imputan valores.
- Transporte Bedrock con lectura de al menos 120 segundos para compilar el
  esquema; el plazo del scheduler sigue siendo independiente. Dependencias
  Bedrock elevadas a la versiÃ³n de Botocore/Boto3 verificada (1.43.38).
- Strands omite instrucciones ausentes en lugar de enviar texto vacÃ­o.
- Regresiones offline con SDKs y serializador reales; piloto y aceptaciÃ³n
  online pendientes. Los PASS de build 02 no certifican este build.

## DespuÃ©s de 2.1.3 Â· documentaciÃ³n y aprendizaje

- Tutorials vuelve a organizarse por core, providers, frameworks y API.
- README e instalaciÃ³n distinguen el SDK publicado, Studio y el material del repositorio.
- Nueva campaÃ±a de tutorials/examples con presupuesto independiente y evidencia por fuente.
- Se conservan los artefactos y la evidencia sellada del release sin modificarlos.

## 2.1.3 - 2026-10-23: single API revision

- The root SDK implements one API. Agent and System share Sequence, Parallel
  and Graph with direct decision functions, run/arun, optional compile and
  native or LangGraph flow execution. Retired public modules and constructors
  have been removed; 2.1.2 source compatibility is deliberately not provided.
- Typed Tools, portable Skills, replayable Environment memory and strict Eval
  checks/judges use the same serializable RunResult and lineage contract.
  Contracts reject ignored options, preserve failed attempts and validate
  JSON Schema output. Serving configuration has an explicit lifecycle.
- Eleven tutorials teach one import and execution interface. All 34 historical
  experiments have current executable adaptations with explicit fixture,
  deterministic, configuration or protocol scope. Their previous evidence is
  preserved separately. A seven-Agent order application and six Agent/System
  flow examples connect Tools, Skills, Environment and Eval.
- The installed CLI generates an independently runnable project with source,
  notebook, tests, configuration and evidence. Validation uses a clean,
  non-editable wheel; private provider adapters are exercised deterministically.
- The separately authorized live campaign exercises Python, Ollama, Bedrock
  API key and OpenAI across four frameworks, real handoffs and guardrails,
  local MCP/A2A services, checkpoint/resume and mixed-framework composition.
  Studio uses the same declarations and preserves all model attempts.
- Agent/System now propagate textual presentation from their final child.
  OpenAI Agents records native handoff events in normalized results.
- Published to TestPyPI, PyPI and GitHub with matching SDK hashes after
  successful Python 3.10â€“3.14 CI. The final campaign passed 75 scenarios using
  238 transport attempts and USD 9.673028 in conservative reservations.
  vLLM/Colab, AWS IAM, ADA IAM and real GPU serving remain pending.
  Exact release evidence: revisions/2.1.3/closeout-evidence/REPORT.md.

## 2.1.2 - 2026-10-22

The 2.1 grammar and execution contracts remain stable. This delivery hardens
publication and aligns versioned notebooks, Studio and validation bundles.

### Changed

- The semantic evaluator exposes identical, flat criterion arguments through
  its public Tool schema and OpenAI Agents callable, preserving the strict
  evidence-backed rubric across Frameworks.
- Public release acceptance is scoped to OpenAI, Bedrock API key and Ollama
  across four Frameworks, with deterministic Python controls. vLLM/Colab,
  AWS IAM and ADA IAM require subsequent exact-wheel validation. ADA bundles
  are separate from the mandatory public release assets.
- Release inference uses a persistent allocation capped at USD 10 and 1000
  transport attempts, including pilots, evaluators and retries. Reservations
  are conservative bounds, not billed costs.

- OpenAI Agents preserves completed function-tool evidence when a subsequent
  SDK operation fails, in both synchronous and asynchronous execution. Recording
  is execution-local and snapshots outputs without changing the public API.

- Pydantic is constrained to the supported v2 major (`>=2.7.0,<3`).
- Publication uses typed, hash-addressed manifests and sealed candidate assets;
  a matching index is a no-upload repeat, while partial or conflicting files
  fail closed. No published version, tag or asset is overwritten.
- GitHub finalization verifies uploaded bytes before closing a draft and supports
  an exact no-op repeat. OIDC jobs and environments have scoped permissions.
- Quality CI tests both Python 3.10 and 3.14; Studio notebook tests isolate
  configuration instead of depending on a developer's private `.env`.
- Live CI records disabled routes as not-run, never as successful live evidence.

Registration of a Trusted Publisher is not proof of an OIDC upload. Release
acceptance still requires the actual workflow runs and new exact-wheel evidence.

## 2.1.1 - 2026-08-30

Patch release that keeps the 2.1 grammar stable while aligning the published
wheel, Studio application, skill and enterprise bundles after the public 2.1.0
tag.

### Fixed

- Bedrock now preserves an Agent's explicit empty Tool boundary instead of
  interpreting it as access to every Tool registered on the System.
- Studio returns human language, removes private reasoning markers, retains a
  bounded public conversation window and reports normalized processing and
  usage evidence across Providers and Frameworks.
- Graph inspection exposes the selected orchestration boundary and available
  topology without leaking native SDK objects.
- Lineage Memory retains compact, masked business evidence from Tools, including
  scalar values nested in the normalized Tool envelope.

### Distribution

- Studio remains a separate portable reference application: the PyPI wheel
  provides the computational grammar, while the GitHub release provides Studio,
  notebook, skill and offline enterprise ZIPs pinned to the same wheel hash.
- The Agentic Systems skill now documents immutable release identity, portable
  `.env` configuration and the distinction between PyPI and application assets.
- Release certification is generated from validated live artifacts and records
  certified/assembly commit equivalence instead of relying on a hand-edited
  summary.

## 2.1.0 - 2026-08-30

Compatible hardening release. The 2.0 public facade remains stable while three
blocking gates now certify production readiness, Pydantic contracts and
provider/framework substitutability.

### Added

- A canonical registry for five Providers, four Frameworks, capabilities,
  dependencies, environment inputs, six scenarios and all 20 declared pairs.
- Strict versioned Pydantic schemas for execution limits, runtime discriminators,
  public specs, normalized outputs, errors and live attestations.
- Hypothesis boundary/round-trip coverage, Protocol conformance tests, Import
  Linter layer contracts, architecture branch checks, complexity and benchmark
  ratchets, dependency/license/secret audits and weekly mutation testing.
- Protected OpenAI, Bedrock and Ollama live workflows plus an exact-wheel vLLM
  Colab attestation contract with 24-hour freshness validation.
- Reproducible skill, Studio and release asset builds with secret auditing,
  hashes, SBOM generation and PyPI Trusted Publishing.
- Versioned `ModelArtifact`, `VLLMServerSpec`, `EndpointInfo` and `ServerHealth`
  schemas plus the `ModelServer` Protocol and explicit `model_server(...)` facade.
- One Colab tutorial that installs a CUDA-compatible vLLM stack, serves an
  Unsloth/Qwen artifact and certifies native, LangGraph, OpenAI Agents and Strands.

### Changed

- `SchedulerConfig`, `RuntimeConfig` and `RunPolicy` share `ExecutionLimits`;
  `max_tool_calls=0` now consistently means that tools are prohibited.
- `RunResult` uses one public projection across API, CLI, notebooks, Studio and
  evals. A balanced leading native reasoning block is removed from public text
  while raw evidence remains available explicitly.
- Retries are limited to classified transient failures; SDK and tool failures
  carry structured category, runtime identity, code and retryability.
- Provider/Framework lists in compatibility, CLI and Studio derive from the
  canonical registry instead of parallel hardcoded inventories.
- API checksums ignore methods injected by Pydantic, unwrap declared decorated
  methods and fingerprint only the public contract.
- Strands callbacks with typed event parameters are normalized into HookProvider
  objects, preserving compatibility across Strands 1.29 through the current 1.x.
- Strands model policy configuration now follows each SDK model's declared
  shape: OpenAI-compatible request parameters remain nested under `params`,
  while native models such as Bedrock receive `temperature` and `max_tokens`
  directly, preventing ignored settings and invalid-parameter warnings.
- Stateful Strands Agents retain their native SDK conversation while each
  public `RunResult` projects only the current invocation, preventing historical
  Tool events from being counted again against `RunPolicy.max_tool_calls`.
- The OpenAI Agents tutorial bootstraps its optional SDK dependency idempotently
  in a fresh Jupyter kernel instead of failing with a raw ModuleNotFoundError.
- Public local-model defaults and examples now use the exact certified Qwen3 4B
  Instruct 2507 artifacts for Ollama and vLLM; `.env` remains authoritative.

### Compatibility

- No top-level 2.0 export is removed.
- Existing `text`, `final`, `engine`, `model`, `usage` and `meta` result views
  remain available; typed projections are additive.

### Certification

- The primary five-Provider by four-Framework matrix passed all 20 routes and
  all 76 semantic episodes, including the deterministic Python control.
- Bedrock AWS credential-chain execution passed four Framework routes and 16
  semantic episodes in SageMaker, then repeated the same 4/4 and 16/16 result
  in the ADA enterprise sandbox.
- Across the primary matrix and both IAM environments, 108/108 semantic
  episodes were manually reviewed for public answer, hierarchical lineage,
  deterministic evidence, judge verdict, runtime identity and absence of
  fallback. `final-certification-summary.json` pins the exact wheel and evidence
  hashes used by the release gate.

All notable changes to Agentic Systems are documented here.
## 2.0.0 - 2026-08-19

Stable release of the unified computation model. The stable API contains 78
top-level exports, 370 traced export/member IDs, and 10 shared contract scenarios.

### Added

- `Executable`, `ExecutionPlan`, `SequentialPlan`, and `ParallelPlan` as the
  common contract for tools, agents, pipelines, and systems.
- Hierarchical `RunResult` values with execution and parent identity, child
  results, and tree traversal.
- `ToolSet` as the public name for a namespaced collection of tools.
- Pure `toolkit.skill(path=...)` loading without a hidden `AgenticSystem`.
- `ModelProviderConfig` and `toolkit.provider(...)`, separating provider
  configuration from runtime execution.
- `Agent.pipeline(...)`, `AgenticSystem.add(...)`, `compile(...)`, and direct
  system `run`/`arun` execution.
- Generic `Evaluator.evaluate(...)` support for any executable agent or system.
- A public 5 Provider x 4 Framework compatibility report and matrix notebook
  covering all 20 combinations.
- Portable `vllm`/`vllm-client` extras and a separate `vllm-server` extra.
- Real Native, LangGraph, OpenAI Agents, and Strands adapter dispatch.
- FrameworkConfig, exact native kwargs forwarding, Agent.prepare,
  Agent.native_agent, and RunResult.native_result.
- Offline 5 Provider x 4 Framework certification with fake transports and real
  Framework SDK loops.
- Layered 21-notebook Python curriculum mirrored by 21 preserved-output CLI notebooks.
- Deterministic Framework and matrix tutorials executed from clean kernels.
- OpenAI Agents offline certification for mixed Tools, typed output, sessions, guardrails and handoffs.
- Strands offline certification for mixed Tools, hooks, structured output and sync/async execution.
- Native Strands MCP certification over local stdio and Streamable HTTP
  transports, executed through the deterministic Python Provider.
- Non-secret Provider environment snapshots now load the nearest `.env`
  consistently with runtime factories and the CLI; OpenAI gains the symmetric
  `openai_environment_snapshot()` public helper.
- OpenAI Agents tracing is disabled per run by default for non-OpenAI Providers,
  preventing cross-provider trace export when several credentials coexist.
- Native Bedrock API-key recognition across auto resolution, diagnostics, and
  notebook readiness. `AWS_BEARER_TOKEN_BEDROCK` and the standard AWS credential
  chain are two authentication modes of the same boto3 `bedrock-runtime`
  Provider; boto3/botocore >=1.39 is required for the Bearer mode.
- Agentic Systems Studio as a portable product bundle with ten independently
  reusable system bundles, a system creator, SQLite catalog, Mermaid topology,
  notebooks, CLI, tests and sandbox validation.
- A standalone, reproducible `agentic-systems-skill-2.0.0.zip` skill artifact.

### Removed

- providers.python_direct, engines.python_direct, PYTHON_DIRECT_ENGINE,
  and the tools.compat quarantine.
- Runtime engine coercion, include_aliases, and output_contains aliases.
- style-only and declarative-only Framework states.
- The Bedrock-specific OpenAI Agents bridge, its nine public helper methods and
  its `disable_openai_runtime_tracing` constructor option. OpenAI Agents over
  Bedrock now uses the general Framework adapter exclusively.
- All disable_framework_tracing parameters. 2.0 has no parallel public switch
  or shim; native SDK configuration remains available, with a safe no-egress
  default for OpenAI Agents runs backed by non-OpenAI Providers.
- The domain-specific `tutorials/skills/accountability_otc` legacy tutorial and
  its private-data-shaped tests. The neutral `tutorial_api_inspection` filesystem
  Skill now teaches the 2.0 runtime Skill contract; OTC assets are absent from
  release bundles.

The tutorial gate executes 17 deterministic notebooks, validates 4 Provider notebooks
offline, and verifies 21 preserved-output CLI notebooks mapped 1:1 to the Python curriculum.

Live OpenAI and local Ollama `qwen3:4b` evidence passed all four Frameworks
through the strict matrix gate with real tool calls and normalized `RunResult`
values; Ollama executed 100% on an NVIDIA GPU. Bedrock bearer authentication and
inference-profile discovery passed, but live agent execution is not certified
because the account returned its daily-token `ThrottlingException`. Bedrock IAM
and vLLM server evidence remain external until their environments execute the
same `--live --require-pass` route.
The Bedrock ratchet rises to 100% over all 620 remaining statements.
Branch ratchets are fixed at Core 98.1%, Providers 97.7%, and Frameworks 98.8%;
each threshold is the measured alpha result truncated to one decimal and may
only increase.


## 1.1.3 - 2026-08-11

Documentation-maintenance release preserving the 1.1 runtime behavior and
111-symbol public API while consolidating current product evidence.

### Changed

- Consolidated conceptual, semantic and contract documents into explicit current
  sources of truth.
- Removed repository-local ADRs, an unaccepted RFC, migration notes and
  release/checkpoint narratives after consolidating every still-current
  contract into the canonical product documentation.
- Corrected stale Graph backend, migration, CLI inventory and release narratives.
- Reduced `docs/` to current product guidance; Git, this changelog and GitHub
  Releases remain the historical evidence layers.
- Reorganized the 66-module pytest layout into 92 owner-based modules across
  API, unit, integration, Provider, and release layers; removed historical
  `extended`, `branches`, `residual`, and `remaining` naming from test files and
  test functions.
- Removed one redundant negative wrapper-absence test. The resulting 383 tests
  preserve the behavioral boundary through the frozen public-API and test-suite
  architecture gates.
- Made API/documentation coherence executable: the API index must equal the 111
  top-level symbols in order, every documented `toolkit.*` call is checked against
  source signatures, and each tutorial `api_coverage` inventory must equal its real
  AST usage.

## 1.1.2 - 2026-08-10

Maintenance release completing the controlled retirement of legacy tests and
the internal partition of the Bedrock runtime.

### Changed

- Migrated or retired all 52 routed legacy test modules into owner-based API,
  unit, Provider, release, and contract suites; removed the quarantine, dynamic
  loader, Ruff exclusion, and numeric inventory guard.
- Split the 2,961-line Bedrock implementation behind its unchanged public
  `providers.bedrock_runtime` facade into focused internal components; reduced
  `run_direct` to a 37-line orchestrator.
- Added frozen public-API and Bedrock-signature contracts plus Python 3.10/3.14
  CI gates for Ruff, tests, coverage, packaging, and isolated wheel smoke.
- Kept core coverage at 100% over 6,194 statements and introduced a separate
  Bedrock coverage ratchet with `fail_under = 53.1` (measured 53.17%).
- The tutorial gate executes 13 deterministic notebooks.
- It checks 5 Provider notebooks statically; live OpenAI, Bedrock and vLLM
  execution remains outside the release claim.
- Removed four genuinely unused imports from active source.
## 1.1.1 - Unpublished checkpoint (2026-08-10)

Unpublished maintenance checkpoint focused on coherence and surface reduction; superseded by 1.1.2.

### Changed

- Removed accidental top-level `build_single_agent_step_graph` and `PUBLIC_API`
  attributes; the canonical routes are `toolkit.graph(...)` and `toolkit.__all__`.
- Removed the undocumented `vll` extra and the misleading `tutorials` extra.
  Notebooks remain repository content and their dependencies now live in `dev`.
- Scoped the 100% coverage claim to core modules because the Bedrock runtime is
  explicitly omitted from the coverage configuration.
- Separated deterministic notebook execution evidence from static Provider
  notebook checks.
- Updated stable installation and onboarding instructions.

## 1.1.0 - 2026-07-19

Stable 1.1 release. The release candidate was promoted after the complete
manual notebook matrix and updated automated gates passed.

### Closure evidence

- 18 of 18 canonical notebooks executed from fresh kernels; no failures.
- 393 tests passed with 100.00% coverage over 6,193 statements.
- Canonical construction remains under `import agentic_systems as toolkit`.
- Added ergonomic `toolkit.skill(...)`, `toolkit.environment(...)`, and
  `toolkit.eval()` factories over existing public types.
- Preserved `toolkit.system(...)` to avoid shadowing the supported
  `agentic_systems.system` module import.
- vLLM installation, server startup, SDK smoke and Agentic Systems smoke are
  opt-in and report explicit skips when disabled.
- Live OpenAI, Bedrock and vLLM execution remains outside the release claim.

## 1.1.0rc1 - 2026-07-18

Release candidate. Full notebook execution remains a manual release gate.

### Added

- Normative computational grammar and semantics.
- RunResult invariants for success, validation, partial failure, errors, usage,
  tool events, lineage, evidence, and serialization.
- Explicit Tool and Skill identity, conflict, precedence, and composition laws.
- Provider capability profiles and a shared conformance suite.
- Framework and Graph boundary profiles.
- Environment/Eval ownership and reproducibility classifications.
- Public `InspectReport` with structured and stable human projections.
- Static System diagnostics for relationships, contracts, capabilities,
  conflicts, limits, and degradation risks.
- Migration guide from 1.0 to 1.1.

### Changed

- The canonical deterministic Provider name taught by docs is
  `python-runtime`; `python-direct` remains a compatibility alias.
- Tool and Skill collisions require an explicit decision.
- Provider and Framework concepts are documented independently.
- Auto Provider resolution requires both AWS authentication and region signals
  before selecting Bedrock; a region alone no longer masks configured OpenAI or
  vLLM backends.
- Tutorial LM reviewers degrade explicitly when optional Provider execution
  fails, while required deterministic results preserve their own status.
- Arithmetic integration tutorials validate expected tool outputs, preventing a
  final answer from contradicting its execution evidence.
- Tutorials 11-14 were consolidated into three end-to-end paths: single
  AgenticSystem, multi-agent System, and the same multi-agent System as Graph.
- Eval reports record deterministic, seeded, or non-deterministic replay
  conditions.
- The public API grows additively from 105 to 106 symbols with
  `InspectReport`.

### Compatibility

- `import agentic_systems as toolkit` is unchanged.
- Tool and Agent execution continues to return `RunResult`.
- `AgenticSystem.inspect()` remains dictionary-compatible.
- No public `ExecutionContext` object was added.
- No new optional runtime dependency is required by the core package.

### Verified Evidence

- Unit, contract, composition, and integration-boundary tests.
- Static compilation and source-clean checks for all 18 canonical notebooks.
- Package API inventory and documentation checksum.
- Wheel and source distribution content inspection.

Live OpenAI, Bedrock, vLLM, Strands SDK, and OpenAI Agents SDK execution are not
claimed. Strands and OpenAI Agents SDK adapters are not part of 1.1.

## 1.0.7

Baseline stable release used by the 1.1 grammar audit. Historical details remain
in the repository history and checkpoint 1.1.0 audit.
