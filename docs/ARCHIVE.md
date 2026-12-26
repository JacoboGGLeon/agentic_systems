# Reading the archive · 2.3.0rc1

Use the [current documentation](README.md) for installation and the [notebook guide](NOTEBOOKS.md) for executable lessons. A release note or a validation report records one point in time. Its package version, commands and results belong to that revision.

## Which records were checked?

- [Active notebooks](inventory/active-notebooks.csv) lists 35 lessons tested offline from both locations on the local 2.1.11 wheel. Cell indices start at zero. Counts of assertions describe the offline source. The results viewer is checked separately against both original 2.1.8 manifests.
- The initial run captured 109 results, including two in NB06. The revised [Eval lesson](../tutorials/core/05_eval.md) ran separately in both locations with the local Tool support. Its six code cells contain eleven assertions and produced six captured results. The inventory uses the latest validation for each lesson.
- [Archived notebooks](inventory/archived-notebooks.csv) records 167 historical files and three release procedures. This was a static review. Requirements come from imports, lesson names and metadata. Versions inferred from the archive path are estimates. Nine files retain recorded errors. Hashes identify the original bytes in this checkout.
- [Markdown inventory](inventory/markdown.csv) classifies the 496 files present at the initial audit. The 241 files under revisions and examples/history remain archival. New pages are checked separately.
- [Original missing links](inventory/missing-links.csv) lists every missing local reference reported in nine files outside those archival directories. Absence means that the target was unavailable in this checkout. A related lesson or summary cannot replace the missing evidence.

| Documents | How to interpret the original link |
|---|---|
| ADA_214_PROPOSAL and PRE_FREEZE_214 | The pre-freeze findings and collection list were not distributed here. |
| EXAMPLES_REVIEW_214 and USER_REVIEW_214 | The historical inventory, summary and visibility JSON are absent. |
| LEARNING_VALIDATION_213, NOTEBOOK_INVENTORY_213 and RUNRESULTS_LINEAGE_213 | The results lesson moved to [06_results](../tutorials/core/06_results.ipynb). An [older execution](../revisions/2.1.3/learning-evidence-elevated/executed-notebooks/10-06_results_limits.ipynb) retains the original lesson name. |
| RUNRESULTS_LINEAGE_214 | The per-run captures under grammar-dev8/closure/lineage are missing. Keep the recorded IDs as historical references. |
| [Tests guide](../tests/README.md) | The two unavailable machine reports are identified in the guide. The surviving summary is linked separately. |

The example catalog keeps historical validation paths and hashes, including the absent grammar-dev8/closure/examples-offline.json. Use each entry’s primary source and execution profile to repeat its current checks. Avoid attaching a fresh result to an older hash.


## Releases, migrations and recorded runs

| Looking for | Preserved material |
| --- | --- |
| Earlier installation | [Systems 2.1.11](https://pypi.org/project/agentic-systems/2.1.11/) and [matching assets](https://github.com/JacoboGGLeon/agentic_systems/releases/tag/v2.1.11) for Wallet 1.4.1 |
| Migration guides | [1.1 to 2.0](MIGRATION_1_1_TO_2_0.md) · [2.1.7 to 2.1.8](MIGRATION_217_TO_218.md) · [2.1.8 to 2.1.9](MIGRATION_218_TO_219.md) |
| Time series | [Recorded results](../examples/time_series_discovery_219/Recorded_Outputs.ipynb) and [2.1.8 validation](VALIDATION_218.md) |
| Original authoring bundle | [2.1.11 Skill](https://github.com/JacoboGGLeon/agentic_systems/releases/download/v2.1.11/agentic-systems-skill-2.1.11.zip) |
| Historical ADA run | [Systems 2.1.11 with Wallet 1.4.1](VALIDATION_ADA_2026-12-17.md) |

Earlier URLs under `examples/patterns` and `examples/applications` point to the maintained lesson. Start new work from the [example catalog](../examples/README.md).
