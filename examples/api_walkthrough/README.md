# The complete API: from Tool to Eval · 2.3.0rc1

Walk through the complete grammar and observable order approval. Composition and assertions are visible in [code](example.py), the [notebook](01_api_user_guide.ipynb) and its [English reading view](01_api_user_guide.md). Read Tool, Agent and Graph declarations before executing.

Input → process → output: Tools and Skills → six Agent/System patterns → two orders, decisions, Memory and Eval → results and lineage.

Historical dev8 evidence (historical artifact path, not distributed in this checkout: `../../revisions/2.1.4/grammar-dev8/closure/examples/examples--api_walkthrough--example.py.json`). Validation distinguishes configuration, Python execution, local services and language-model calls. Historical 2.1.3 and dev5 evidence does not certify changed source or a new wheel.

## Run from a repository checkout

Follow the [shared execution guide](../../docs/EXAMPLES_GUIDE.md). From the repository root:

```bash
python scripts/run_example.py examples/api_walkthrough/example.py
```

This command runs the offline profile only. Its validation scope is separate from live provider campaigns.
