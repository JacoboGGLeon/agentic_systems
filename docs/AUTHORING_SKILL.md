# Choose the authoring Skill · 2.3.0rc1

The authoring Skill is a directory of guidance and examples for a coding assistant. A runtime Skill is a Python object made with `toolkit.skill(...)` or a reviewed `toolkit.SkillPackage(path).bind(tools=...)`. Copying the directory does not configure your Agent. The local 2.3.0rc1 wheel retains the canonical resources, adds a [package reference](../skills/agentic-systems/references/skill-packages.md), and includes the smaller PNG. Wallet remains a separate companion ZIP and is not a dependency or bundle inside this wheel.

## Identify the copy

Run `python -m agentic_systems.cli skill info` to inspect the installed SDK bundle. Open the **actual assistant folder** as well. Its SKILL.md heading and front matter identify the target. A heading of `Agentic Systems 2.1.4` identifies older guidance even when Python reports 2.3.0rc1. Compare file contents before treating a version label as proof of identity. Wallet 1.5.0 pins Systems <=2.2.0; a valid Wallet authoring package does not remove that resolver constraint.

| Source | Files | What the comparison established |
|---|---:|---|
| [PyPI wheel](https://pypi.org/project/agentic-systems/2.1.11/) and [original release ZIP](https://github.com/JacoboGGLeon/agentic_systems/releases/download/v2.1.11/agentic-systems-skill-2.1.11.zip) | 14 | The relative paths and SHA-256 values match. |
| [ADA documentation ZIP](https://github.com/JacoboGGLeon/agentic_systems/releases/download/docs-ada-2026-12-17/agentic-systems-skill-2.1.11-ada-20261217.zip) | 15 | This revision updates SKILL.md and adds [ADA validation notes](../skills/agentic-systems/references/ada-validation.md). |
| [Repository](../skills/agentic-systems/SKILL.md) and local 2.3.0rc1 wheel | 16 | Retains all 15 resources, including direct Tool evaluation and [execution results](../skills/agentic-systems/references/execution-results.md); adds the [package contract](../skills/agentic-systems/references/skill-packages.md) and uses the smaller PNG. Export the Skill from the reviewed local wheel. |

The identity of the ZIP container can differ even when all files match. The CLI exports the copy available to that installation. The additional `source` field in this checkout distinguishes bundled files from the source tree.

## Update without losing local edits

1. Locate the folder your assistant actually uses. A personal copy may be in `~/.codex/skills/agentic-systems`. The CLI default is project-local under `.agents/skills/`.
2. Back up the entire existing directory outside the active skills folder, including custom references and assets. Keep it until the replacement has passed review.
3. Install into a **new** review folder with `python -m agentic_systems.cli skill install review/agentic-systems`. For the ADA revision of the published package, extract its separate ZIP into a fresh review directory instead.
4. Compare the trees, for example with `git diff --no-index -- old-copy review/agentic-systems`. Exit 1 indicates differences. Reapply intentional customizations to the reviewed copy. Check the version guards in Python files before running them.
5. Test the review folder with the target SDK. Only then move the original outside the active location and put the reviewed folder in its place. Reload the assistant and check the selected SKILL.md. Restore the backup if the new guidance loses a local capability.

```bash
python review/agentic-systems/assets/first_tool.py
python review/agentic-systems/assets/minimal.py
python review/agentic-systems/assets/eval_recipes.py
```

Expect a value of 4, a successful composition and five evaluation recipes with their negative controls. [CLI reference](CLI.md) · [Runtime Skill lesson](../tutorials/core/01_tools_skills.md).
