<p align="center">
  <img src="https://raw.githubusercontent.com/JacoboGGLeon/agentic_systems/main/docs/assets/logo_agentic_systems.png" alt="Agentic Systems" width="360">
</p>

# Agentic Systems

**Build an Agent with Python, a language model or a combination of both.** A graph can route work using ordinary Python decisions. A runtime can execute a single deterministic operation or let a model choose among Tools. A System coordinates capabilities. Each run produces a result you can inspect.

[PyPI 2.1.11](https://pypi.org/project/agentic-systems/2.1.11/) · [Installation](https://github.com/JacoboGGLeon/agentic_systems/blob/main/INSTALL.md) · [Documentation](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/README.md) · [Notebook index](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/NOTEBOOKS.md)

This checkout targets **2.2.0**. [Release notes](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/RELEASE_NOTES_220.md) · [Validation scope](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/VALIDATION_220.md).

## Run a Tool

From the repository root, use Python 3.10–3.14 in an activated virtual environment. This example needs no model or credentials.

```bash
python -m pip install .
```

```python
import agentic_systems as toolkit

@toolkit.tool
def increment(value: int) -> dict:
    return {"value": value + 1}

result = increment.run({"value": 3})
assert result.ok and result.data == {"value": 4}
print(result.data)
```

The Tool returns 4. Inspect `result.errors` on failure or `result.evidence()` to retain the execution record.

With the [2.2.0 checkout](https://github.com/JacoboGGLeon/agentic_systems/blob/main/INSTALL.md#run-this-checkout), you can [evaluate this Tool directly](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/EVALUATION.md). The original PyPI 2.1.11 wheel accepts Agent, System and Environment targets. Both versions can evaluate a Skill through an explicit Agent.

## Choose the next step

| Goal | Start here |
|---|---|
| Reuse this Tool in both kinds of Agent and a System | [Short walkthrough](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/ONBOARDING_FIRST_RUN.md) |
| Compare time windows, choose an action, retain history and evaluate the outcome | [Worked example](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/WINDOW_COMPARISON.md) |
| Run a project from the repository | [Examples by task](https://github.com/JacoboGGLeon/agentic_systems/blob/main/examples/README.md) |
| Check the installed environment | [CLI guide](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/CLI.md) |
| Check a signature or find the right provider | [Public API](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/API_214_SURFACE.md) · [Integrations](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/INTEGRATIONS.md) |

The SDK bundles the CLI and an authoring Skill. Each version ships its own copy. Use the [installation guide](https://github.com/JacoboGGLeon/agentic_systems/blob/main/INSTALL.md) to choose the matching code and materials.

## Build with ChatGPT or Codex

The **authoring Skill** gives your coding assistant API guidance, examples and validation practices. The ADA documentation revision targets the published 2.1.11 runtime and keeps the original logo.

**[Historical Skill ZIP · 2.1.11 ADA revision](https://github.com/JacoboGGLeon/agentic_systems/releases/download/docs-ada-2026-12-17/agentic-systems-skill-2.1.11-ada-20261217.zip)**

For 2.2.0, inspect and install the Skill from the matching wheel. Choose a new folder if you already have a copy.

```bash
agentic-systems skill info
agentic-systems skill install
```

The default installation location is `.agents/skills/agentic-systems`. Export the bundled Skill for upload to a compatible assistant.

```bash
agentic-systems skill export agentic-systems-skill-2.2.0.zip
```

For example, ask your assistant: “Use the Agentic Systems skill to build a Tool, compose it in a System, and add a result and trajectory evaluation.”

The authoring Skill helps you write applications. Runtime `toolkit.skill(...)` groups the Tools available to an application's actors. Installing or exporting the authoring material does not automatically install it into your ChatGPT account.

## Wallet compatibility

For Systems 2.2.0, use the paired Wallet 1.5.0 candidate on Python 3.11–3.14. Follow the [two-wheel installation and readback check](https://github.com/JacoboGGLeon/agentic_systems/blob/main/INSTALL.md#optional-wallet-candidate) with verified local files. Wallet 1.4.1 requires Systems 2.1.10 or 2.1.11. Keep that pair in a separate environment.

Use [Agentic Wallet](https://github.com/JacoboGGLeon/agentic_wallet) to save execution evidence to local files or an authorized S3 prefix. A second kernel can read it without replaying the workflow. Wallet also provides persistent request budgets for supported transports.

In **2.1.11**, an Eval retains completed target and judge runs even when acceptance or verdict parsing raises an error. The failed evaluation stays failed, with the model response available for diagnosis. The [release notes](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/RELEASE_NOTES_2111.md) preserve the earlier strict-JSON failure. The later published-wheel ADA run below passed its positive and negative judges; malformed responses still fail strict parsing.

## Historical ADA validation for 2.1.11

The published **Systems 2.1.11 + Wallet 1.4.1** pair passed a focused user-run
validation in ADA with Bedrock IAM (`qwen.qwen3-32b-v1:0`, `us-east-1`). It verified
real Tool execution, positive/negative strict judges, S3 capture and recovery of
**22 new roots plus 26 historical anchors from another kernel**. Four requests used
the existing parent budget (**20 → 24/40**); readback made zero model calls or S3 writes.

Earlier failed responses and the initial same-kernel readback remain in history.
This closes the focused published-wheel check; it does not certify every API,
framework or model. See the [ADA validation record and remaining scope](https://github.com/JacoboGGLeon/agentic_systems/blob/main/docs/VALIDATION_ADA_2026-12-17.md).


## Releases and evidence

The [time-series application](https://github.com/JacoboGGLeon/agentic_systems/blob/main/examples/time_series_discovery_219/ADA_Time_Series_Discovery_219_Core.ipynb) targets 2.2.0. The [recorded-output viewer](https://github.com/JacoboGGLeon/agentic_systems/blob/main/examples/time_series_discovery_219/Recorded_Outputs.ipynb) reads historical 2.1.8 results. [Roadmap](https://github.com/JacoboGGLeon/agentic_systems/blob/main/ROADMAP.md) separates planned work from current behavior.
